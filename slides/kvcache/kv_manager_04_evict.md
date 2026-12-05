title: KV Manager 04 · 分配、释放与淘汰
+++++

# 从零实现 KV Cache Manager 04

## 显存满了：换出去，还是算回来

>> 姚军

---

# 一个必须回答的问题

----

## 块用完了

```text
free_blocks = 0
新请求: 需要 4 个块做 prefill
```

此时只有三个选项：

| 选项 | 代价 |
|------|------|
| 拒绝新请求 | 吞吐归零 |
| 把别人的块换到 CPU | 拷贝时间 |
| 丢掉别人的块，需要时重算 | prefill 时间 |

--

<red>淘汰在 KV Cache 里不是「选一个 key 删掉」，是「挑一个请求让它付出代价」。</red>

---

# 两种回收方式

----

## Swap：搬到 CPU 内存

```text
GPU block ──cudaMemcpy──► CPU pinned buffer
                              │
                       需要时再搬回来
```

代价：

```text
swap_out_time = kv_bytes / pcie_bandwidth
```

--

## Recompute：丢掉，重新 prefill

```text
释放块 → 请求回到 waiting 队列
      → 下次调度时重新算前缀
```

代价：

```text
recompute_time ≈ prefill_time(prefix_len)
```

--

<red>两者的量级，往往非常接近。</red>

----

## 算一笔账

Llama-2-7B，每 token 512 KB，PCIe 4.0 x16 实测约 20 GB/s：

| 前缀长度 | KV 大小 | swap 耗时 | 重算耗时（A100 估算） |
|---------|---------|-----------|---------------------|
| 512 | 256 MB | ~13 ms | ~10 ms |
| 2048 | 1 GB | ~50 ms | ~40 ms |
| 4096 | 2 GB | ~100 ms | ~80 ms |

--

所以默认选重算，理由不是更快，而是：

<red>重算不占 CPU 内存，也不占 PCIe 带宽。</red>

swap 的资源是全局的，recompute 的资源只在 GPU 上。

---

# 请求级抢占

----

## 选谁当 victim

vLLM 的调度是 FCFS（先来先服务），抢占时选**最晚到达**的请求：

```python
def pick_victim(running):
    return max(running, key=lambda r: r.arrival_time)
```

--

为什么不是「最短的」或「最久没调度的」？

| 策略 | 问题 |
|------|------|
| 最短优先 | 长请求永远被饿死 |
| LRU 式 | 活跃请求被反复抢占，活锁 |
| 最晚到达 | 保护已投入大量算力的请求 |

<red>先到的请求已经算了很多，抢它最亏。</red>

----

## 抢占之后

被抢占的请求有两个去处：

```text
recompute: 释放全部块，回到 waiting 队列头部
swap:      块搬到 CPU，记录映射，等显存够了再搬回
```

--

注意 waiting 队列的位置：

- recompute 的请求放回**队头**（它已经等过一轮）
- 新请求排后面

否则被抢占的请求可能永远排不上。

----

## 预留水位

不要等到 0 个空闲块才动手：

```python
watermark = max(1, int(num_blocks * 0.01))   # 预留约 1%

def can_allocate(n):
    return num_free() - watermark >= n
```

--

原因：

- 分配和 kernel 执行是异步的
- 等到 0 再抢，可能触发连续的抢占风暴

<red>水位是给调度器留的缓冲，不是给应用的。</red>

---

# 实现调度器

----

## 骨架

```python
from collections import deque

class Scheduler:
    def __init__(self, mgr, num_blocks):
        self.mgr = mgr
        self.waiting = deque()
        self.running = []
        self.watermark = max(1, int(num_blocks * 0.01))
        self.preempted = 0
        self.swapped = 0

    def add(self, req):
        self.waiting.append(req)

    def schedule(self):
        # 1. 先把 running 里的 decode 步跑完
        for req in self.running:
            self._decode_step(req)

        # 2. 尝试接纳 waiting 里的请求
        while self.waiting:
            req = self.waiting[0]
            need = req.num_blocks_needed()
            if self._free() - self.watermark < need:
                if not self._preempt(need):
                    break            # 抢不动了，等下一轮
            self.waiting.popleft()
            self.mgr.allocate(req.block_hashes())
            self.running.append(req)
```

--

## 抢占

```python
    def _preempt(self, need):
        victims = []
        while self._free() - self.watermark < need:
            if not self.running:
                return False
            victim = max(self.running, key=lambda r: r.arrival)
            self.running.remove(victim)
            self.mgr.free(victim.block_ids)
            victims.append(victim)

        for v in victims:
            if v.can_recompute():
                self.waiting.appendleft(v)      # 重算，插队头
                self.preempted += 1
            else:
                self._swap_out(v)               # 换出
                self.swapped += 1
        return True
```

--

`can_recompute()` 的判断：请求只有一个序列（没有 beam / 并行采样）时，重算最划算。

----

## 主循环

```python
while True:
    scheduler.schedule()
    if not scheduler.running:
        break
    execute_model(scheduler.running)      # 跑一步 decode
```

--

注意：抢占可能在同一轮里发生多次。

要防止「刚抢完又要分配」的抖动，水位就是为此存在的。

---

# 块级淘汰 vs 请求级抢占

----

## 两个层次

| 层次 | 淘汰单位 | 触发条件 | 代价 |
|------|---------|---------|------|
| 块级 | 单个物理块 | 空闲队列不足 | 该块重算 |
| 请求级 | 整个请求 | 新请求无法接纳 | 整段前缀重算/搬迁 |

--

块级淘汰只发生在「引用计数为 0 的缓存块」上（上期的前缀缓存）。

请求级抢占发生在「正在运行的请求」上。

<red>能块级解决就不要请求级：块级只丢一段，请求级丢全部。</red>

----

## 前缀缓存的淘汰策略

回到第一系列的话题：缓存块怎么淘汰？

| 策略 | 适用 |
|------|------|
| LRU | 默认，简单 |
| 按块大小加权 | 块大小固定时退化为 LRU |
| 按前缀长度加权 | 长前缀块更值钱（重算更贵） |

--

生产上还有一个更划算的做法：

```text
优先淘汰「不会再被共享的块」
—— 比如 prompt 里的一次性内容
```

但这需要业务侧的信息，通用系统做不到。

---

# 实测：swap 还是 recompute

----

## 场景

| 项 | 值 |
|----|----|
| 模型 | 7B，GQA，80 GB |
| 并发 | 64 请求，长度 512~4096 |
| 对比 | 纯 recompute / 纯 swap / 混合 |

--

## 结果

| 策略 | 吞吐（req/s） | P99 TTFT | CPU 内存 |
|------|--------------|----------|---------|
| recompute | 3.1 | 1.8 s | 低 |
| swap | 2.4 | 2.6 s | 高（>40 GB） |
| 混合（短前缀 swap，长前缀 recompute） | **3.4** | **1.5 s** | 中 |

示例数据，趋势：短前缀 swap 更划算，长前缀 recompute 更划算。

--

## 交叉点在哪

```
swap_cost    = kv_bytes / bandwidth
recompute_cost = prefix_len / prefill_speed

当 prefix_len 小 → recompute 快（算得少）
当 prefix_len 大 → swap 可能更快（但要占带宽）
```

--

粗略判断：

| 前缀长度 | 建议 |
|---------|------|
| < 512 | recompute |
| 512 ~ 2048 | 看 PCIe 负载 |
| > 2048 | 若 CPU 内存充足，swap 更稳 |

<red>没有标准答案，取决于你的带宽和 CPU 内存。</red>

---

# 工程细节

----

## vLLM 的选择

| 模式 | 使用场景 |
|------|---------|
| recompute | 默认，单序列请求 |
| swap | 多序列（beam search、并行采样）无法重算时 |

--

原因：

beam search 的多个分支共享前缀，重算一个分支要重算整组。

swap 只搬 KV，不改变计算图。

----

## 三个坑

**坑一：抢占活锁**

```text
抢了 A → 新请求进来 → 又不够 → 抢 B → A 又要重新 prefill
```

对策：水位 + 抢占次数上限 + 同一请求短时间内不重复抢占。

--

**坑二：swap 空间没上限**

CPU 内存不是无限的。

```text
swap 出去的块总量 > CPU 可用内存 → OOM
```

对策：给 swap 区设上限，超了就退化成 recompute。

--

**坑三：P99 抖动**

抢占会让某些请求的 TTFT 突然变大。

对延迟敏感的业务，宁可降低并发，也不要把显存用到 100%。

---

# 本期小结

----

## 三个决策

1. 回收方式：recompute 默认，swap 用于多序列
2. victim：最晚到达的请求
3. 水位：预留约 1%，防抢占风暴

--

<red>KV 淘汰的本质，是用「重算时间」换「显存空间」。</red>

--

## 下期预告

到现在为止，所有块都在 GPU 上。

但 CPU 内存便宜得多，PCIe 也能搬数据。

如果显存不够时，不丢也不重算，而是**搬到 CPU 待命**呢？

下期实现 GPU → CPU 的迁移：pinned memory、异步拷贝、带宽实测。

--

> 本期代码：`labs/kv_manager/04_evict/`
