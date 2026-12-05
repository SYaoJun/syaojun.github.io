title: KV Manager 06 · GPU、CPU、SSD 三级缓存
+++++

# 从零实现 KV Cache Manager 06

## 层级不是越多越好：算清每一层的延迟预算

>> 姚军

---

# 什么时候需要第三级

----

## 两个真实场景

**场景一：长文档问答**

```text
一份 3 万字的 PDF → 50K token 的 KV → 单请求 25 GB
GPU 放不下，CPU 也不一定放得下
但同一份文档会被反复提问
```

--

**场景二：多轮对话**

```text
一轮对话结束后，KV 要保留多久？
下一轮可能 5 分钟后才来，也可能再也不来
```

--

<red>这两类场景的共同点：KV 的「重算代价」远高于「存储代价」。</red>

----

## 三级结构

```text
        ┌──────────────┐
        │  GPU HBM     │  80 GB，带宽 TB/s，延迟 μs
        └──────┬───────┘
               │ PCIe 20 GB/s
        ┌──────┴───────┐
        │  CPU DRAM    │  512 GB，带宽百 GB/s，延迟百 ns
        └──────┬───────┘
               │ NVMe 6 GB/s
        ┌──────┴───────┐
        │  SSD         │  TB 级，延迟百 μs
        └──────────────┘
```

--

每往下一级：容量 ×10，带宽 ÷3~10，延迟 ×10。

---

# 先算延迟预算

----

## 一次 SSD 命中的完整路径

以 7B 模型、512 token 的 chunk 为例（KV 约 256 MB）：

| 步骤 | 耗时 |
|------|------|
| SSD → CPU（6 GB/s） | 43 ms |
| CPU → GPU（20 GB/s） | 13 ms |
| **合计** | **56 ms** |

--

对比重算：

```text
512 token prefill ≈ 10 ~ 15 ms
```

--

<red>对于小 chunk，从 SSD 读回来比重算还慢 4 倍。</red>

这是个反直觉但非常重要的结论。

----

## 什么情况下 SSD 级才划算

| 条件 | 说明 |
|------|------|
| chunk 很大 | 4096 token 的 KV 是 2 GB，重算要几百 ms |
| 前缀被大量共享 | 一次读入，多个请求命中 |
| GPU 算力紧张 | 重算会挤占 decode 的算力 |
| 跨实例共享 | 中心化 KVCache，别的机器算过 |

--

反过来，这些情况不该上 SSD：

```text
短前缀 + 低复用 → 重算永远更快
```

<red>三级缓存不是「更完整」，是「多一种选择」。</red>

---

# Chunk：三级缓存的单位

----

## 为什么不是按 block

block 是 16 个 token，太小：

- SSD 随机读 2 MB 效率低
- 元数据开销大

--

业界常用 **256 token 一个 chunk**（LMCache 默认值）：

| 单位 | token 数 | 7B 模型 KV 大小 |
|------|---------|----------------|
| block | 16 | 8 MB |
| chunk | 256 | 128 MB |

--

<red>chunk 是「IO 效率」和「复用粒度」的折中。</red>

----

## 内容寻址

chunk 按内容哈希索引：

```python
def chunk_hash(model_id, token_ids):
    return xxhash(model_id, token_ids)
```

--

命中条件：

```text
相同模型 + 相同 token 前缀 → 相同 chunk 哈希 → 直接复用
```

--

注意 model_id 必须参与哈希：

<red>不同模型、不同精度、不同并行度的 KV，绝对不能混用。</red>

---

# 存储层接口

----

## 统一成 put / get

```python
class KVCacheStore:
    def put(self, key: bytes, kv_chunk: torch.Tensor) -> None:
        """异步写入，不阻塞推理"""

    def get(self, key: bytes) -> torch.Tensor | None:
        """同步读取，命中返回，未命中返回 None"""

    def contains(self, key: bytes) -> bool:
        """只查索引，不读数据"""
```

--

三级只是这个接口的三个实现：

| 实现 | 介质 | 特点 |
|------|------|------|
| GpuStore | HBM | 最快，容量小 |
| CpuStore | DRAM | pinned，中等 |
| SsdStore | NVMe | 慢，容量大 |

----

## 分层查找

```python
def lookup(self, key):
    for tier in (self.gpu, self.cpu, self.ssd):
        if tier.contains(key):
            data = tier.get(key)
            self._promote(key, data, tier)   # 提升到上层
            return data
    return None

def _promote(self, key, data, tier):
    if tier is self.ssd:
        self.cpu.put(key, data)      # SSD → CPU
    if tier is self.cpu:
        self.gpu.put(key, data)      # CPU → GPU
```

--

提升策略要防「缓存污染」：

<red>只被访问一次的长前缀，不应该被提升到 GPU。</red>

加一个访问计数，第二次命中才提升。

---

# 写路径：prefill 之后异步落盘

----

## 关键：不能阻塞推理

```python
def on_prefill_done(self, req):
    for chunk in req.chunks():
        key = chunk_hash(self.model_id, chunk.token_ids)
        # 丢给后台队列，立即返回
        self.write_queue.put((key, chunk.kv))
```

```python
def writer_loop(self):
    while True:
        key, kv = self.write_queue.get()
        if not self.cpu.contains(key):
            self.cpu.put(key, kv)        # 先落 CPU
        self.ssd.put(key, kv)            # 再异步落盘
```

--

注意顺序：

<red>先 CPU 后 SSD：CPU 命中率高，SSD 只是兜底。</red>

----

## 写放大

一个 50K token 的文档：

| 项 | 量 |
|----|----|
| KV 大小 | 25 GB |
| 写 CPU | 25 GB（内存） |
| 写 SSD | 25 GB（磁盘） |

--

如果这类请求很多，SSD 写入会成为瓶颈，也影响寿命。

对策：

- 只缓存「预计会复用」的 chunk（按业务标记）
- SSD 设配额，超了就只留 CPU
- 用 TLC/QLC 的企业盘，别用消费级

---

# 工程对照

----

## 三个真实系统

| 系统 | 层级 | 特点 |
|------|------|------|
| LMCache | GPU / CPU / 本地盘 / 远端 | chunk 256 token，与 vLLM 集成 |
| DeepSpeed-Inference | GPU / CPU / NVMe | 面向大模型推理 offload |
| Mooncake | 中心化 KVCache 池 | 分离式架构，跨实例共享 |

--

共同点：

<red>都把 KV 当成「可寻址的对象」，而不是「某个请求的私有内存」。</red>

这是从「KV cache」到「KV store」的观念转变。

----

## 中心化 KVCache 的价值

单机三级缓存的天花板是这台机器的 CPU 和 SSD。

如果集群里有 100 台机器：

```text
A 机器算过的 50K 文档前缀
B 机器收到同样的问题 → 通过网络取 KV
```

--

网络带宽：

| 互联 | 带宽 |
|------|------|
| 25 GbE | 3 GB/s |
| 100 GbE | 12 GB/s |
| RDMA | 25 GB/s+ |

--

<red>当网络比 SSD 快时，「远端 KV」就变成了第四级缓存。</red>

代价是：一致性、鉴权、序列化，都要重新设计。

---

# 三个坑

----

## 坑一：序列化开销吃掉收益

把 KV tensor 写盘时，如果走 pickle / safetensors：

```text
序列化 25 GB → 几十秒
```

--

对策：

- 直接写原始字节（`tensor.view(torch.uint8)`）
- 固定 shape，按 offset 读写
- 元数据单独存（JSON / sqlite），别混在数据里

----

## 坑二：模型一变，缓存全废

```text
改了 tokenizer → token id 变 → 哈希变
换了精度（fp16 → fp8）→ KV 布局变 → 不能用
升级了模型权重 → 语义变 → 必须失效
```

--

对策：

- 哈希里带 model_id + 版本号
- 部署时清理旧版本缓存
- 给缓存加 TTL

<red>KV 缓存不像 CDN，它和模型版本强绑定。</red>

----

## 坑三：把 SSD 当无限仓库

SSD 写满之后：

```text
写入 → 触发 GC → 延迟毛刺 → 推理 P99 抖动
```

--

对策：

- 设容量水位（80%）
- 用独立盘，不和系统盘混用
- 监控写入量（TBW），提前换盘

---

# 系列总结

----

## 六期回顾

| 期数 | 主题 | 一句话 |
|------|------|--------|
| 01 | 为什么需要 KV Cache | 它是状态，不是缓存 |
| 02 | PagedAttention | 逻辑连续，物理离散 |
| 03 | Block Manager | 引用计数 + 前缀共享 |
| 04 | 分配与淘汰 | 用重算时间换显存 |
| 05 | GPU → CPU | pinned + 异步 + 大块 |
| 06 | 三级缓存 | 算清延迟预算再分层 |

--

## 三个核心结论

1. <red>KV Cache 的淘汰不是命中率问题，是重算代价问题</red>
2. <red>分页让「共享」和「迁移」成为可能</red>
3. <red>层级越多，越要先算延迟账</red>

--

## 下一步可以做什么

- 把 Manager 接到真实模型上（vLLM 的 block manager 可以替换）
- 用真实 trace 测命中率（多轮对话的复用率）
- 对比 LMCache 的端到端收益
- 把第一系列的淘汰策略，用到 chunk 级缓存上

--

> 全系列代码：`labs/kv_manager/`
