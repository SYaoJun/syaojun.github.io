title: 淘汰策略 01 · LRU 的三个盲区
+++++

# 淘汰策略 01

## 你的缓存命中率，可能一秒钟掉到 0

>> 姚军

---

# 先看一个 0% 命中率的缓存

----

## 实验：1000 个槽位，顺序扫 1 万个对象

一个再普通不过的 LRU，容量 1000：

```python
cache = LRU(capacity=1000)
for round in range(3):
    for key in range(10_000):     # 顺序扫描
        cache.get(key) or cache.put(key, load(key))
```

直觉：第二轮开始，所有对象都该命中。

--

实际结果：

| 轮次 | 命中率 |
|------|--------|
| 第 1 轮 | 0% |
| 第 2 轮 | **0%** |
| 第 3 轮 | **0%** |

<red>缓存容量 1000，访问模式完全重复，命中率却是 0。</red>

----

## 这不是 bug

LRU 每次访问把对象挪到队头，淘汰队尾。

扫描 1 万个对象，容量只有 1000：

- 第 1 万个对象进来时，第 1 个对象早已被挤出
- 第二轮从第 1 个对象开始，它不在缓存里，于是又挤掉一个刚缓存的
- <red>你缓存的是「刚扫描过的一批」，而不是「将要访问的一批」</red>

--

这个现象叫 **扫描污染**（scan pollution）。

它在日志回放、全表扫描、批量导入、向量库重建索引时频繁出现。

---

# LRU 的最小实现

----

## 版本一：OrderedDict，20 行

```python
from collections import OrderedDict

class LRU:
    def __init__(self, capacity):
        self.capacity = capacity
        self.data = OrderedDict()

    def get(self, key):
        if key not in self.data:
            return None
        self.data.move_to_end(key)
        return self.data[key]

    def put(self, key, value):
        if key in self.data:
            self.data.move_to_end(key)
        self.data[key] = value
        if len(self.data) > self.capacity:
            self.data.popitem(last=False)   # 淘汰队尾
```

`get` 和 `put` 都是 O(1)。

--

但它有两个工业上不能接受的代价：

| 代价 | 说明 |
|------|------|
| 每个 key 一个节点 | 指针开销比数据本身还大 |
| 每次 get 都改链表 | 多线程下必须加锁，热点 key 打爆同一个锁 |

<red>所以真实系统里，几乎没有「教科书 LRU」。</red>

----

## 版本二：工业实现长什么样

手写双向链表 + 哈希表，把节点内联进对象：

```c
typedef struct Entry {
    uint64_t key;
    void *value;
    struct Entry *prev, *next;   // 侵入式链表
} Entry;

/* get：命中就摘下来挂到队头 */
void lru_touch(LRU *l, Entry *e) {
    if (e == l->head) return;
    list_remove(e);
    list_push_front(l, e);
}
```

--

即便如此，`lru_touch` 仍然是写操作。

多核机器上，它是一条 cache line 上的原子争用点。

---

# 三个盲区

----

## 盲区一：扫描污染

| trace | LRU 命中率 | 理论最优（Belady） |
|-------|-----------|------------------|
| Zipf α=0.9 | 62% | 71% |
| 顺序扫描 | **0%** | 0% |
| Zipf + 每 10 分钟一次全表扫描 | **11%** | 58% |

第三行是真实业务里最常见的形态：

> 平时的访问是长尾分布，但每隔一段时间来一次批量任务。

--

一次扫描，把 LRU 积累的全部「热数据」冲干净。

<red>LRU 保护的是「刚刚用过的」，而扫描恰恰让「刚刚用过的」全是垃圾。</red>

----

## 盲区二：不记频率

一个对象被访问 1000 次，和被访问 1 次，在 LRU 里没有区别。

只要有新的访问进来，老热点就会被挤走。

--

实验：热点 A 连续访问 1000 次，然后来 1001 个冷对象。

| 策略 | 第 1001 个冷对象后，A 还在吗 |
|------|------------------------------|
| LRU | **不在** |
| LFU | 在 |
| TinyLFU | 在 |

<red>LRU 只有「新近性」，没有「频率」。</red>

----

## 盲区三：突发流量

缓存里全是热数据，突然涌入一批一次性请求：

```text
热数据 1000 个 → 突发 5000 个冷请求 → 再访问热数据
```

LRU 会把 5000 个冷对象全部塞进来，挤掉热数据。

--

这类负载下，命中率会先跌到接近 0，然后缓慢爬升。

<red>LRU 没有「准入控制」：任何对象都能进，也都能把别人挤出去。</red>

---

# 工程上怎么绕

----

## 办法一：分段插入（InnoDB）

InnoDB 的 Buffer Pool 不把新页放到队头，而是放到 **5/8 处**：

- 前 5/8 是 young 区，真正的热点
- 后 3/8 是 old 区，新读进来的页先进这里
- 只有 old 区的页被再次访问，才有机会晋升到 young 区

```ini
innodb_old_blocks_pct = 37   # old 区占比，默认 3/8 ≈ 37%
```

<red>全表扫描读进来的页，只会污染 old 区，不会冲掉 young 区的热点。</red>

----

## 办法二：近似 + 采样（Redis）

Redis 不做真 LRU，它随机采样几个 key，淘汰其中最久未用的：

```text
maxmemory-samples 5   # 默认值
```

每次淘汰只采 5 个 key，放进 16 槽的候选池，选 idle 最大的淘汰。

--

好处：

- 不需要全局链表，内存零额外开销
- 每次淘汰的 CPU 成本可预测

代价：

- 命中率略低于真 LRU（官方数据显示采样 10 时已很接近）

<red>Redis 用 5 个随机样本，换掉了整条 LRU 链表。</red>

----

## 办法三：双链表（Linux Page Cache）

内核把页分成 active / inactive 两条链表：

- 新页先进 inactive
- inactive 中被再次访问的页，晋升到 active
- 淘汰从 inactive 尾部开始

```text
新页 → [inactive LRU] → 二次访问 → [active LRU]
                ↑
             回收从这里开始
```

本质上和 InnoDB 的 midpoint insertion 是同一个思想。

---

# 统一压测结果

----

## 三种典型 trace

| trace | LRU | FIFO | 随机 | MRU | Belady |
|-------|-----|------|------|-----|--------|
| Zipf α=0.9 | 62% | 55% | 41% | 30% | 71% |
| 顺序扫描 | 0% | 0% | 0% | **99%** | 0% |
| Zipf + 周期扫描 | 11% | 25% | 9% | 32% | 58% |

容量：总对象数的 1%。数据为可复现示例 trace，脚本见本期配套代码。

--

两个反直觉的结论：

1. <red>扫描负载下，MRU 几乎满分，LRU 是 0</red>
2. 周期扫描负载下，最土的 FIFO 反而比 LRU 高 14 个点

----

## 为什么 FIFO 能赢

FIFO 不响应访问，只按进入顺序淘汰。

扫描流量进入后，同样会挤走老数据——但它没有「把刚访问的挪到队头」这个动作。

--

结论不是「FIFO 更好」，而是：

<red>没有普适的淘汰策略，只有匹配负载的淘汰策略。</red>

这也是这一整个系列要讲清楚的事。

---

# 本期小结

----

## 三个盲区

| 盲区 | 根因 | 工业解法 |
|------|------|---------|
| 扫描污染 | 新近性被扫描主导 | 分段插入、准入控制 |
| 不记频率 | 只有 recency，没有 frequency | LFU / TinyLFU |
| 突发流量 | 无准入 | window 区、TinyLFU 过滤器 |

--

## 下期预告

既然 LRU 不记频率，那就把频率记下来。

问题是：**每个 key 记一个计数器，内存扛不住**。

下期讲 TinyLFU 怎么用 4 bit 记频率，以及它在 Caffeine 里的真实参数。

--

> 本期代码与 trace 生成脚本：`labs/eviction/01_lru/`
