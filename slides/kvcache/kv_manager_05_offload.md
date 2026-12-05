title: KV Manager 05 · 把 KV Cache 搬到 CPU
+++++

# 从零实现 KV Cache Manager 05

## Pinned 内存、异步拷贝与真实带宽

>> 姚军

---

# 为什么不直接丢掉

----

## 上期的账

| 回收方式 | 代价 | 资源 |
|---------|------|------|
| recompute | 重算 prefill | GPU 算力 |
| swap | 拷贝 KV | PCIe 带宽 + CPU 内存 |

--

当 CPU 内存有 512 GB，而 GPU 只有 80 GB 时：

<red>把冷请求的 KV 搬到 CPU，比丢掉重算更划算——只要搬得够快。</red>

--

这期就算清楚：到底能搬多快。

---

# 数据要经过哪条路

----

## 物理路径

```text
GPU HBM
   │
   ▼
PCIe 4.0 x16（理论 32 GB/s，双向共享）
   │
   ▼
CPU DRAM
```

--

A100/H100 走 NVLink 的机器另算（600 GB/s 以上），但大多数推理服务是 PCIe。

<red>先按 PCIe 20 GB/s 的实测值做预算，别按理论值。</red>

----

## 两种内存，差距很大

| 内存类型 | 拷贝路径 | 实测带宽 |
|---------|---------|---------|
| Pageable（普通 malloc） | GPU → 临时 staging → 用户 buffer | 8 ~ 12 GB/s |
| Pinned（锁页） | GPU ↔ 用户 buffer 直接 DMA | 18 ~ 24 GB/s |

--

原因：

```text
普通内存可能被换出到磁盘，DMA 不能直接访问
→ 驱动先拷到一块固定的中转内存 → 再拷给用户
```

<red>用普通内存做 swap buffer，带宽直接砍半。</red>

---

# Pinned 内存怎么用

----

## PyTorch 版

```python
import torch

# 申请一块锁页内存（不会被换出）
cpu_buffer = torch.empty(
    num_blocks, block_bytes,
    dtype=torch.uint8,
    pin_memory=True,
)
```

--

注意：

- `pin_memory=True` 是锁页，不是「放在 GPU 上」
- 锁页内存由操作系统保证不被换出，代价是占用物理内存
- <red>不能无限申请：锁页太多会让系统内存紧张</red>

----

## 异步拷贝

```python
stream = torch.cuda.Stream()

def swap_out(gpu_tensor, cpu_slice):
    with torch.cuda.stream(stream):
        cpu_slice.copy_(gpu_tensor, non_blocking=True)

def swap_in(cpu_slice, gpu_tensor):
    with torch.cuda.stream(stream):
        gpu_tensor.copy_(cpu_slice, non_blocking=True)
```

--

`non_blocking=True` 只有在「源或目标是 pinned 内存」时才真正异步。

<red>没有 pinned，non_blocking 只是个参数，不会异步。</red>

----

## 同步点

```python
event = torch.cuda.Event()
event.record(stream)

# 计算流继续跑别的
do_other_work()

event.synchronize()     # 只在真正需要数据时等
```

--

原则：

- 拷贝流与计算流分开
- 用 event 精确同步，不要 `torch.cuda.synchronize()` 一把梭
- 一个请求的 swap 完成前，不要把它标记为「可调度」

---

# 按块搬，还是整段搬

----

## 小块拷贝的问题

KV 是按 block 组织的，一个 block 16 个 token。

如果逐块拷贝：

```text
block_bytes = 16 × 512 KB / 4096 token?  → 实际每块约 2 MB（7B）
```

等等，重算一下：

| 模型 | 每 token | 每块（16 token） |
|------|---------|-----------------|
| Llama-2-7B | 512 KB | 8 MB |
| Qwen2-7B | 56 KB | 0.9 MB |

--

8 MB 一块，已经不算小；0.9 MB 的块，拷贝启动开销就开始明显了。

----

## 合并拷贝

物理块在显存里是连续的（块池是一整块 tensor）。

如果一次要搬 16 个块：

```python
# 好：一次搬 128 MB
gpu_slice = kv_cache[block_ids[0]:block_ids[-1]+1]
cpu_slice.copy_(gpu_slice, non_blocking=True)

# 差：16 次各 8 MB
for b in block_ids:
    cpu_slice[b].copy_(kv_cache[b], non_blocking=True)
```

--

前提：块 id 连续。

如果块是散落的，可以先搬，再在 CPU 侧重排；或者维护一个「连续块」的分配策略。

<red>swap 的性能，一半取决于块分配的局部性。</red>

----

## 实测：块大小与带宽

| 拷贝大小 | D2H 实测带宽 | 说明 |
|---------|-------------|------|
| 1 MB | 8 GB/s | 启动开销占主导 |
| 8 MB | 16 GB/s | 基本可用 |
| 64 MB | 22 GB/s | 接近饱和 |
| 512 MB | 23 GB/s | 稳定 |

A100 PCIe，pinned 内存，单流。示例数据，配套代码可复现。

--

结论：

<red>单次拷贝别低于 8 MB，否则带宽损失一半。</red>

---

# 把 offload 接进 Manager

----

## 块的位置

```python
class BlockMeta:
    __slots__ = ("block_id", "location", "cpu_slot", "ref_cnt")
    # location: "gpu" | "cpu" | "free"
```

--

BlockManager 增加两个方法：

```python
def swap_out(self, block_ids):
    for b in block_ids:
        slot = self.cpu_pool.alloc()
        self.offloader.d2h(self.gpu_view(b), self.cpu_pool.view(slot))
        self.meta[b].location = "cpu"
        self.meta[b].cpu_slot = slot
        self.meta[b].gpu_block = b
        self.gpu_pool.release(b)

def swap_in(self, block_ids):
    for b in block_ids:
        slot = self.meta[b].cpu_slot
        new_b = self.gpu_pool.alloc()
        self.offloader.h2d(self.cpu_pool.view(slot), self.gpu_view(new_b))
        self.cpu_pool.free(slot)
        self.meta[b].location = "gpu"
        self.meta[b].gpu_block = new_b
```

--

注意 swap_in 时 GPU 块号可能变了。

<red>块表里存的是逻辑块，物理位置可以变。</red>

这正是分页带来的好处：**块的物理位置对上层透明**。

----

## 状态机

```text
        swap_out            swap_in
GPU ─────────────► CPU ─────────────► GPU
 │                                      │
 └──────── free（引用为 0 且缓存淘汰）◄─┘
```

--

关键约束：

| 状态 | 可执行操作 |
|------|-----------|
| GPU 使用中 | 不能 swap（ref_cnt > 0 且正在 decode） |
| CPU 待命 | 可以 swap_in，也可以被丢弃 |
| free | 可以重新分配 |

----

## 什么时候 swap 回来

两个时机：

1. 请求被重新调度（前缀命中或轮转到它）
2. 预取：调度器预判下一步会用到

```python
def prefetch(self, req):
    if req.block_ids and self.meta[req.block_ids[0]].location == "cpu":
        self.swap_in(req.block_ids)     # 异步
```

--

预取做得好，swap_in 的延迟可以完全隐藏在计算后面。

<red>offload 的关键不是搬得多快，是搬得够早。</red>

---

# 三个坑

----

## 坑一：pinned 内存申请过多

```python
cpu_buffer = torch.empty(512, 2**30, pin_memory=True)   # 512 GB
```

后果：

- 系统可用内存骤减
- 其他进程（包括 Python 自己）开始 OOM
- 有的机器直接卡死

--

建议：

- 先申请实际需要的量
- 监控 `MemAvailable`，留 20% 余量
- 容器环境下注意 cgroup 限制

----

## 坑二：多流并发拷贝，PCIe 抢带宽

多个请求同时 swap，带宽会被摊薄。

```text
单流 22 GB/s → 4 流并发，每个 6 GB/s
```

--

对策：

- 拷贝流限流（一个流串行搬）
- 按优先级排队（先搬马上要用的）
- 大块合并，减少并发数

<red>PCIe 是全局资源，单个请求的 swap 快，不代表总吞吐高。</red>

----

## 坑三：把 swap 当成了「免费扩容」

swap 只是把问题从「显存不够」变成「PCIe 带宽不够」。

如果 KV 流量本身就很大：

```text
每个 token 都要 swap → PCIe 带宽成为瓶颈 → 吞吐还不如 recompute
```

--

判断标准：

```text
swap 频率 × 每次拷贝量 / 带宽 < recompute 节省的时间
```

不满足，就别 swap。

---

# 本期小结

----

## 三个数字

| 项 | 值 |
|----|----|
| PCIe 4.0 实测带宽 | 20 GB/s 左右 |
| 单次拷贝下限 | 8 MB |
| pinned vs pageable | 约 2 倍差距 |

--

## 三个原则

1. 一定要 pinned 内存
2. 大块合并拷贝，别逐块搬
3. 预取比提速更重要

--

## 下期预告

GPU 显存 + CPU 内存，已经有了两级。

如果 KV 量再大一个数量级——比如多轮对话、长文档问答、离线批量推理——

CPU 内存也不够，那就该上 SSD 了。

下期设计 GPU / CPU / SSD 三级缓存，并把它接进调度器。

--

> 本期代码：`labs/kv_manager/05_offload/`
