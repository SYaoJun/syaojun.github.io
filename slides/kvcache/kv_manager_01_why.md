title: KV Manager 01 · LLM 推理为什么需要 KV Cache
+++++

# 从零实现 KV Cache Manager 01

## 先算清这笔显存账，再谈优化

>> 姚军

---

# 一个必然发生的 OOM

----

## 现场

7B 模型，单卡 80 GB，batch 开到 32，上下文 4096：

```text
加载模型权重              14 GB
剩余显存                  66 GB
看起来还能再塞 4 个 batch
```

--

实际跑到第 20 个请求，OOM。

<red>权重是静态的，KV Cache 是随请求生长的。</red>

--

这一期只做一件事：把 KV Cache 的显存账算清楚。

---

# 推理的两个阶段

----

## Prefill：一次算完整个 prompt

```text
输入: [t1, t2, ..., tn]
一次前向，所有 token 并行计算
输出: 第一个新 token + 所有层的 K/V
```

特点：

- 计算密集（矩阵乘）
- 时间与 prompt 长度近似线性
- <red>KV Cache 在这一步被「生产」出来</red>

----

## Decode：一次只算一个 token

```text
输入: 上一个 token
需要: 之前所有 token 的 K/V
输出: 下一个 token
```

特点：

- 显存带宽密集
- 每步都要把整个 KV Cache 读一遍
- 时间与已生成长度近似线性

--

关键：

<red>decode 每一步都在复用历史 K/V。这就是 KV Cache 存在的理由。</red>

---

# 一行公式算清显存

----

## 每个 token 的 KV 大小

```text
bytes_per_token = 2 × layers × kv_heads × head_dim × dtype_bytes
                  │     │         │           │
                  │     │         │           └─ fp16 = 2
                  │     │         └─ 每个头的维度，通常 128
                  │     └─ KV 头数（GQA 后远小于 Q 头数）
                  └─ K 和 V 各一份
```

--

## 代入几个真实模型

| 模型 | layers | kv_heads | head_dim | 每 token |
|------|--------|----------|----------|---------|
| Llama-2-7B | 32 | 32 | 128 | **512 KB** |
| Llama-2-13B | 40 | 40 | 128 | **800 KB** |
| Llama-3-8B（GQA） | 32 | 8 | 128 | **128 KB** |
| Qwen2-7B（GQA） | 28 | 4 | 128 | **56 KB** |

--

<red>GQA 把 KV 头数从 32 降到 8，显存直接少 4 倍，这是它被广泛采用的原因。</red>

----

## 再乘上长度和 batch

Llama-2-7B，每 token 512 KB：

| 场景 | KV Cache |
|------|----------|
| 1 请求 × 4096 token | 2 GB |
| 8 请求 × 4096 token | 16 GB |
| 32 请求 × 4096 token | **64 GB** |

80 GB 的卡，光 KV Cache 就吃掉 64 GB，加上权重 14 GB——刚好 OOM。

--

写成计算器：

```python
def kv_bytes(layers, kv_heads, head_dim, seq_len, batch=1, dtype=2):
    per_token = 2 * layers * kv_heads * head_dim * dtype
    return per_token * seq_len * batch

print(kv_bytes(32, 32, 128, 4096, 32) / 2**30)   # ≈ 64.0 GB
```

----

## 一个反直觉的对比

同样是 7B：

| 模型 | 权重 | 每 token KV | 4096 上下文 KV |
|------|------|------------|---------------|
| Llama-2-7B | 14 GB | 512 KB | 2 GB |
| Qwen2-7B | 14 GB | 56 KB | 0.22 GB |

--

<red>权重一样大，KV Cache 差了 9 倍。</red>

所以讨论「7B 模型能跑多长上下文」时，必须先问是哪个 7B。

---

# 它不是缓存，是状态

----

## 缓存可以丢，状态不能

传统缓存的假设：

```text
丢了 → 回源重新算 → 结果一样 → 只是慢一点
```

KV Cache 也「可以重算」，但重算的代价是：

```text
重算 1 个 token 的 KV = 重新 prefill 整个前缀
```

--

<red>淘汰一个 token 的 KV，不是一次 cache miss，是一次前缀重算。</red>

这就是 KV Cache 和上一系列的根本区别。

----

## 量化重算代价

Prefill 一个 4096 token 的 prompt，7B 模型在 A100 上大约需要几十毫秒到上百毫秒。

被淘汰后再来一个请求，要再付一次。

| 操作 | 代价 |
|------|------|
| 命中 KV | 几步 decode（毫秒级） |
| 未命中 KV | 重新 prefill（几十到几百毫秒） |

--

结论：

<red>KV Cache 的淘汰策略，本质是「用显存换 prefill 时间」的调度问题。</red>

不是命中率问题。

---

# 朴素实现：一次预分配

----

## 最直接的做法

每个请求进来，按最大上下文预分配：

```python
class NaiveKVStore:
    def __init__(self, max_seq_len, per_token_bytes):
        self.max_seq_len = max_seq_len
        self.per_token = per_token_bytes
        self.slots = {}      # request_id -> 预分配的连续 buffer

    def allocate(self, req_id):
        # 按最大长度预留
        self.slots[req_id] = alloc_contiguous(
            self.max_seq_len * self.per_token
        )

    def free(self, req_id):
        release(self.slots.pop(req_id))
```

--

跑起来没问题。

----

## 浪费在哪

设置：最大长度 4096，实际平均输出 800 token。

| 项 | 数值 |
|----|------|
| 预分配 | 4096 token |
| 实际使用 | 800 token |
| 内部浪费 | **80%** |

--

再加上变长请求交错到达，连续内存分配还会产生外部碎片：

```text
[req A 预留 4096][req B 预留 4096][空闲碎片][req C 不够放]
```

--

<red>显存明明够，但因为不连续，新请求进不来。</red>

这就是 vLLM 论文里说的「内存浪费 60%~80%」。

----

## 一个更隐蔽的浪费：预留即占用

即使请求还没生成到 4096，那 4096 的地址空间已经被占住。

```text
并发请求数 = 显存 / (max_seq_len × per_token)
```

这个公式直接决定了你的吞吐上限。

--

举例（Llama-2-7B，80 GB，权重 14 GB）：

| max_seq_len | 理论最大并发 |
|-------------|-------------|
| 4096 | 约 32 |
| 8192 | 约 16 |
| 32768 | 约 4 |

--

<red>长上下文能力，是用并发度换来的。</red>

---

# 为什么需要一个 Manager

----

## 三个必须解决的问题

| 问题 | 朴素实现的后果 |
|------|--------------|
| 按需分配 | 预留 4096，实际用 800 |
| 碎片管理 | 变长请求造成外部碎片 |
| 共享与回收 | 相同前缀无法复用 |

--

这三点，正好对应后面几期的内容：

| 期数 | 解决什么 |
|------|---------|
| 02 | 分页：把连续分配变成块分配 |
| 03 | 块管理器：分配、释放、引用计数 |
| 04 | 淘汰与抢占：显存不够时怎么办 |

----

## 本期的接口约定

后面所有实现，都围绕这个接口：

```python
class KVCacheManager:
    def allocate(self, req_id, num_tokens) -> list[int]:
        """为请求分配能容纳 num_tokens 的物理块，返回块 id 列表"""

    def append(self, req_id, token_kv) -> int:
        """追加一个 token 的 KV，返回写入的物理槽位"""

    def free(self, req_id) -> None:
        """释放请求占用的全部块"""

    def fork(self, parent_id, child_id) -> None:
        """共享前缀：复制块表，引用计数 +1"""
```

--

先记住 `append` 返回的「物理槽位」这个概念。

下一期的分页，就是围绕它设计的。

---

# 本期小结

----

## 三个数字

1. 每 token KV：`2 × layers × kv_heads × head_dim × dtype`
2. Llama-2-7B：512 KB/token，4096 上下文 = 2 GB
3. 朴素预分配：内部浪费可达 80%

--

## 一个观念转变

<red>KV Cache 不是缓存，是推理状态。</red>

淘汰它不是 miss，是重算。

--

## 下期预告

既然「按最大长度预分配」浪费 80%，那就按需分配。

但按需分配会带来碎片。操作系统早就解决过这个问题：**分页**。

下期讲 PagedAttention 的数据结构：block、block table、slot mapping。

--

> 本期代码：`labs/kv_manager/01_why/`
