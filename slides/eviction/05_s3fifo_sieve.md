title: 淘汰策略 05 · S3-FIFO 与 SIEVE：更笨的算法赢在哪
+++++

# 淘汰策略 05

## 两个 FIFO，打赢了精心设计的 LRU

>> 姚军

---

# 先看结论

----

## 三个算法的定位

| 算法 | 出身 | 核心卖点 |
|------|------|---------|
| LRU | 操作系统 | 新近性，O(1) |
| S3-FIFO | SOSP'23 | 三个 FIFO 队列，抗扫描，高吞吐 |
| SIEVE | NSDI'24 | 单向链表 + 一个 bit，几乎不写 |

--

它们的共同点：

<red>都把「每次访问都改链表」这件事，从关键路径上拿掉了。</red>

--

为什么这很重要？先看 LRU 在并发下的真实成本。

---

# LRU 的隐藏账单

----

## 每次 get 都是一次写

```python
def get(self, key):
    if key not in self.data:
        return None
    self.data.move_to_end(key)   # ← 写操作
    return self.data[key]
```

看起来是 O(1)，但：

| 问题 | 后果 |
|------|------|
| 修改链表指针 | 至少 3 次写内存 |
| 热点 key 集中在队头 | 同一条 cache line 被多核争用 |
| 需要锁保护 | 高并发下锁竞争成为瓶颈 |

--

<red>缓存命中率再高，如果每次命中都要抢锁，吞吐上不去。</red>

----

## 论文里的吞吐对比

S3-FIFO 论文报告的对比（相同命中率下）：

```text
LRU        ────────────────  基线
S3-FIFO    ████████████████████  吞吐显著更高
SIEVE      ██████████████████    吞吐高于 LRU
```

具体倍数依赖 workload 与并发度，这里不给单一数字。

--

原因很简单：

- LRU 的 get 是写操作
- FIFO 的 get 是读操作（只改一个 bit）

<red>读不冲突，写才冲突。</red>

---

# SIEVE：把 LRU 拆到只剩一个 bit

----

## 结构

```text
head                                          tail
  │                                             │
  ▼                                             ▼
[新] ⇄ [ ] ⇄ [ ] ⇄ [ ] ⇄ [ ] ⇄ [ ] ⇄ [最旧]
                                      ▲
                                    hand 从这里开始
```

- 一条单向链表（或双向），新对象插队头
- 每个对象一个 `visited` 位
- 淘汰时 hand 从队尾向前扫

--

## 淘汰过程

```python
def evict(self):
    while True:
        key = self.tail          # 最旧的
        if self.visited[key]:
            self.visited[key] = 0        # 给第二次机会
            self.move_to_head(key)       # 挪到队头
        else:
            self.remove(key)             # 真淘汰
            return
```

--

两句话讲完：

<red>访问过的对象有一张「免死金牌」，用掉之后照样淘汰。</red>

----

## 完整实现，不到 40 行

```python
from collections import deque

class SIEVE:
    def __init__(self, capacity):
        self.capacity = capacity
        self.data = {}            # key -> [value, visited]
        self.order = deque()      # 左：新，右：旧

    def get(self, key):
        if key not in self.data:
            return None
        self.data[key][1] = 1     # 只改一个 bit，不动链表
        return self.data[key][0]

    def put(self, key, value):
        if key in self.data:
            self.data[key][0] = value
            self.data[key][1] = 1
            return
        while len(self.data) >= self.capacity:
            self._evict()
        self.data[key] = [value, 0]
        self.order.appendleft(key)

    def _evict(self):
        while True:
            key = self.order.pop()          # 队尾，最旧
            if self.data[key][1]:
                self.data[key][1] = 0
                self.order.appendleft(key)  # 免死一次，回队头
            else:
                del self.data[key]
                return
```

--

对比 LRU：少了 `move_to_end`，多了 `visited` 位。

<red>命中路径从「写链表」变成「写一个 bit」。</red>

---

# S3-FIFO：三个队列各司其职

----

## 结构

```text
          新对象
            │
            ▼
   ┌─────────────────┐  淘汰时看 visited
   │  small (10%)    │ ──────┬──────────────┐
   │   FIFO          │       │ visited=1    │ visited=0
   └─────────────────┘       ▼              ▼
                    ┌─────────────────┐  ┌────────┐
                    │  main (90%)     │  │ ghost  │
                    │  FIFO + visited │  │ 只存key│
                    └─────────────────┘  └────────┘
                                              │ 再次访问
                                              ▼
                                          进入 main
```

- **small**：新对象缓冲区，FIFO，10%
- **main**：主缓存，FIFO + visited 位，90%
- **ghost**：被 small 淘汰的 key，命中后直接进 main

----

## 关键：谁会进 main

```python
def evict_small(self):
    key = self.small.popitem(last=False)   # 最旧
    if key.visited:
        self.main[key] = key.value         # 留下了访问痕迹 → 进主缓存
    else:
        self.ghost.add(key)                # 一次性流量 → 只留个记录
```

--

对比 2Q 的 A1in / A1out：

| | 2Q | S3-FIFO |
|--|----|---------|
| 主缓存 | LRU | FIFO |
| ghost 命中 | 进主缓存 | 进主缓存 |
| 主缓存淘汰 | LRU 顺序 | FIFO + visited 二次机会 |

<red>S3-FIFO 相当于把 2Q 的 LRU 全部换成了 FIFO。</red>

----

## main 的二次机会

```python
def evict_main(self):
    while True:
        key = self.main.popitem(last=False)
        if key.visited:
            key.visited = 0
            self.main[key] = key.value     # 放回队尾
        else:
            return key                     # 淘汰
```

效果和 SIEVE 的免死金牌一样，只是发生在大池子里。

--

完整实现约 80 行，配套代码里有。

---

# 实测对比

----

## 命中率

| trace | LRU | SIEVE | S3-FIFO | W-TinyLFU |
|-------|-----|-------|---------|-----------|
| Zipf α=0.9 | 62% | 63% | **66%** | 70% |
| 周期扫描 | 11% | 46% | **55%** | 57% |
| 扫描 + 突发 | 18% | 43% | **51%** | 54% |
| 热点稳定 | 71% | **72%** | 72% | 73% |

示例 trace，容量 1%，脚本见配套代码。趋势与论文结论一致。

--

## 吞吐（8 线程，命中率对齐后）

| 算法 | 相对吞吐 | 命中路径写操作 |
|------|---------|--------------|
| LRU（加锁） | 1.0 | 3+ 次指针写 |
| SIEVE | **1.6** | 1 bit |
| S3-FIFO | **2.1** | 1 bit |

示例压测，具体倍数与机器和并发度相关。

--

<red>SIEVE 用更少的代码，拿到了更高的吞吐，命中率还略高于 LRU。</red>

----

## 为什么 S3-FIFO 命中率更高

因为它同时做了两件事：

1. small 区挡住一次性流量（抗扫描）
2. ghost 命中直接进 main（识别回头客）

SIEVE 只做了第 1 件（visited 免死），没有 ghost。

--

所以：

| 负载 | 更优 |
|------|------|
| 纯扫描 | SIEVE 够用 |
| 扫描 + 大量回头客 | S3-FIFO |
| 强频率分布（搜索、推荐） | W-TinyLFU |

---

# 工程视角

----

## 它们已经被用在生产

| 算法 | 落地 |
|------|------|
| S3-FIFO | 论文报告在多家公司的缓存系统中验证（CDN、存储） |
| SIEVE | 论文报告用于 Web 缓存场景，替代 LRU 无需调参 |

--

注意「无需调参」这一点：

SIEVE 没有 window 比例、没有 sketch 深度、没有衰减周期。

<red>它是 turn-key 的：接上就能用，效果不低于 LRU。</red>

对基础设施团队来说，这比多 2 个点命中率更有吸引力。

----

## 坑一：并发实现不等于算法

论文的吞吐优势来自「读多写少」。

但如果你的实现里：

```text
visited 位和 key 在同一个 cache line
→ 多核同时置位，仍然争用
```

--

对策：

- visited 位单独打包（bitmap）
- 每个 CPU 一份本地队列，定期合并
- 或者干脆用现有的库实现

----

## 坑二：SIEVE 的 worst case

visited 位全为 1 时，一次淘汰会扫描整条链表。

---

如果缓存里全是热点（比如容量远小于工作集，且访问极其均匀）：

```text
每次淘汰都把所有对象翻一遍 → O(N)
```

--

论文的缓解：hand 指针跨轮次保留，扫描是渐进的。

但极端负载下，延迟毛刺仍可能比 LRU 明显。

----

## 坑三：命中率不是免费涨的

S3-FIFO 在「热点稳定 + 大量重复访问」的负载上，可能略输 W-TinyLFU。

因为它对频率只有 1 bit 的记忆。

--

选型建议：

| 负载特征 | 优先 |
|---------|------|
| 扫描多、吞吐敏感 | S3-FIFO / SIEVE |
| 频率分布明显 | W-TinyLFU |
| 需要零调参、快速替换 LRU | SIEVE |
| 延迟极敏感、对象小 | 先测，再换 |

---

# 本期小结

----

## 三个要点

1. LRU 的成本不在淘汰，在每次 get 的链表写
2. SIEVE：单向链表 + visited 位，免死一次
3. S3-FIFO：small / main / ghost，把 2Q 的 LRU 换成 FIFO

--

<red>更简单的数据结构，常常比更聪明的淘汰规则更值钱。</red>

--

## 下期预告

到这里，你已经见了六种策略：

LRU、LFU/TinyLFU、采样 LRU、2Q/SLRU/ARC、S3-FIFO、SIEVE。

最后一期不再讲算法，讲**怎么选**：

- 怎么造 trace
- 怎么定指标
- 怎么用一周时间得出「该换哪个」的结论

--

> 本期代码：`labs/eviction/05_s3fifo_sieve/`
