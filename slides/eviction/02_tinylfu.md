title: 淘汰策略 02 · TinyLFU：4 bit 打败 LRU
+++++

# 淘汰策略 02

## 用 4 bit 记住「谁才是真热点」

>> 姚军

---

# LFU 的两个死穴

----

## 死穴一：历史包袱

LFU 按访问次数淘汰，于是：

```text
对象 A：三个月前被访问 10000 次，之后无人问津
对象 B：今天被访问 5000 次，正在被狂刷
```

A 的计数比 B 高，淘汰时 A 安全，B 出局。

--

<red>计数只增不减，缓存就会被「曾经的王者」长期占用。</red>

----

## 死穴二：计数器内存

给每个对象配一个 64 位计数器：

| 缓存对象数 | 计数器内存 |
|-----------|-----------|
| 100 万 | 8 MB |
| 1000 万 | 80 MB |
| 1 亿 | 800 MB |

还没算对齐和哈希表开销。

--

<red>缓存本身可能只有几 GB，光计数器就吃掉一大块。</red>

所以工业上真实的 LFU 几乎都不存精确计数。

---

# Count-Min Sketch

----

## 用概率结构估算频率

不给每个 key 单独计数，而是共享一张计数矩阵：

```text
4 行 × N 列，每格 4 bit
key → 4 个哈希 → 4 个格子，取最小值作为频率估计
```

--

为什么取最小值？

- 哈希冲突会让格子里的数偏大（其他 key 的访问混进来）
- 但不会偏小
- 所以四行取 min，误差可控

<red>代价是：可能高估，永远不会低估。</red>

----

## 4 bit 够用吗

一格 4 bit，最大 15。

看起来很小，但注意两点：

1. 我们只需要比较「谁更热」，不需要精确次数
2. 超高频对象只需要知道「它满了」

--

当总计数达到 `容量 × 10` 时，所有格子右移一位（整体减半）：

```text
计数 15 → 7 → 3 → 1 → 0
```

这解决了历史包袱：老对象的计数会自然衰减。

--

## 一个可运行的 Sketch

```python
class CountMinSketch:
    def __init__(self, capacity, depth=4, width=None):
        self.width = width or self.next_pow2(capacity)
        self.table = bytearray(self.width * depth)  # 每格 1 字节，只用低 4 bit
        self.depth = depth
        self.size = 0
        self.sample_size = capacity * 10

    def _idx(self, h, row):
        return row * self.width + (h >> (row * 8)) % self.width

    def increment(self, key):
        h = hash(key)
        for row in range(self.depth):
            i = self._idx(h, row)
            if self.table[i] < 15:
                self.table[i] += 1
        self.size += 1
        if self.size >= self.sample_size:
            self._reset()

    def estimate(self, key):
        h = hash(key)
        return min(self.table[self._idx(h, r)] for r in range(self.depth))

    def _reset(self):
        for i in range(len(self.table)):
            self.table[i] >>= 1
        self.size //= 2

    @staticmethod
    def next_pow2(n):
        p = 1
        while p < n:
            p <<= 1
        return p
```

--

100 万对象：`width = 2^20`，4 行 → 4 MB 的 bytearray。

如果按 4 bit 紧凑打包，只要 2 MB。

---

# W-TinyLFU

----

## 光有频率还不够

如果只按频率准入，新对象第一次进来时计数是 0：

```text
新对象 → 频率 0 → 永远竞争不过任何老对象 → 永远进不来
```

<red>纯频率策略会饿死新热点。</red>

--

Caffeine 的解法：给新对象留一块「特区」。

----

## 三段式结构

```text
         新对象
           │
           ▼
   ┌───────────────┐      满
   │  window LRU   │ ─────────┐
   │    1% 容量    │          │ 淘汰候选 candidate
   └───────────────┘          ▼
                    ┌──────────────────┐
                    │  main (99%)      │
                    │  ┌────────────┐  │
                    │  │ protected  │  │  80%
                    │  ├────────────┤  │
                    │  │ probation  │  │  20%  ← victim
                    │  └────────────┘  │
                    └──────────────────┘
```

- **window**：1% 容量，标准 LRU，吸收新对象和突发
- **main**：99% 容量，SLRU 分段（protected 80% / probation 20%）
- **准入**：window 淘汰出的 candidate，与 main 的 victim 比频率

----

## 准入判断

```python
def on_evict_from_window(candidate):
    victim = main.probation.tail()          # 最冷的一个
    if sketch.estimate(candidate) > sketch.estimate(victim):
        main.admit(candidate)               # 新人上位
        main.evict(victim)                  # 老人出局
    else:
        drop(candidate)                     # 直接丢弃，不占 main
```

--

注意最后一行：

<red>被拒绝的 candidate 就地丢弃，不进入 main。</red>

这是 TinyLFU 和普通 LRU 最大的区别：**缓存有了准入门槛**。

----

## 为什么要 SLRU 分段

main 内部再分 protected / probation：

- probation 是「试用期」，新准入的对象先放这里
- 在 probation 期间被再次访问，才晋升到 protected
- protected 满了会降级回 probation

效果：

| 结构 | 作用 |
|------|------|
| window | 抗突发，保护新对象 |
| probation | 抗污染，试用期观察 |
| protected | 保护真热点 |
| sketch | 决定谁能进 main |

---

# 把它跑起来

----

## 实验设置

| 项 | 值 |
|----|----|
| 容量 | 1000 个对象 |
| trace | Zipf α=0.9 + 每 5 万次一次扫描 |
| 对比 | LRU / LFU / W-TinyLFU |

--

## 结果

| 策略 | 命中率 | 抗扫描后命中率 | 内存开销 |
|------|--------|--------------|---------|
| LRU | 62% | 11% | 每对象 2 指针 |
| LFU（精确） | 68% | 54% | 每对象 8 字节计数 |
| W-TinyLFU | **70%** | **57%** | 全表约 0.5 MB / 100 万对象 |

示例 trace 数据，脚本见配套代码。趋势与 Caffeine 论文报告一致。

--

<red>W-TinyLFU 用 4 bit 的近似计数，打赢了 64 位的精确 LFU。</red>

原因：衰减机制解决了历史包袱。

----

## 代价是什么

| 代价 | 说明 |
|------|------|
| 实现复杂度 | 三个 LRU + sketch + 准入逻辑 |
| 命中率抖动 | sketch 有误判，个别场景不如纯 LRU |
| 写放大 | 每次访问要更新 sketch（随机写 4 个格子） |
| 调试困难 | 命中率异常时，很难判断是哪一段出了问题 |

--

Caffeine 为此提供了统计接口：

```java
cache.stats().hitRate();
cache.stats().evictionCount();
```

生产上先看 hitRate 和 evictionCount 的比值，再看分段。

---

# 工程应用

----

## Caffeine 的默认参数

```java
Cache<String, Data> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .recordStats()
    .build();
```

内部默认值：

| 参数 | 默认 |
|------|------|
| window 占比 | 1% |
| protected 占比（main 内） | 80% |
| sketch 深度 | 4 |
| 衰减周期 | 10 × 容量 次访问 |

--

这些参数在 99% 的场景下不需要调。

<red>但如果你知道负载里有大量扫描，可以把 window 调大一点。</red>

----

## 哪些系统用了它

| 系统 | 用法 |
|------|------|
| Caffeine | W-TinyLFU 主算法 |
| Apache Solr / Druid | 通过 Caffeine 间接使用 |
| Cassandra | 部分缓存路径 |

反例：

| 系统 | 为什么不用 |
|------|-----------|
| Redis | 单线程 + 内存敏感，用采样 LRU/LFU |
| InnoDB | 页大小固定，用 midpoint insertion 更便宜 |
| RocksDB | Block Cache 用 LRU/LRUClock，实现简单 |

<red>算法好不好，取决于它跑在什么约束里。</red>

---

# 三个坑

----

## 坑一：哈希函数质量决定一切

sketch 的误差完全依赖哈希分布。

用 Python 内置 `hash()` 做实验没问题，生产里必须用高质量哈希（如 xxHash、MurmurHash3）。

--

否则：

- 某些 key 恒定冲突 → 频率被严重高估
- 热点被判成冷数据 → 命中率断崖

----

## 坑二：衰减周期拍脑袋

衰减太快，频率信息留不住；衰减太慢，历史包袱又回来了。

Caffeine 取 `10 × 容量`，是大量 trace 调出来的经验值。

--

自己实现时，至少要在你的真实 trace 上扫一遍：

```text
衰减周期 = {2x, 5x, 10x, 20x} × 容量
```

----

## 坑三：把命中率当成唯一指标

TinyLFU 的命中率通常更高，但：

- sketch 更新是随机写，CPU cache 不友好
- 高并发下争用比 LRU 更分散，但总量更大

吞吐敏感的场景，要先测 P99，再看命中率。

---

# 本期小结

----

## 记住三件事

1. LFU 的两个死穴：历史包袱、计数器内存
2. Count-Min Sketch 用 4 bit 近似频率，衰减解决历史包袱
3. W-TinyLFU = window 特区 + SLRU 分段 + 频率准入

--

## 下期预告

TinyLFU 是一个「理想实现」：全局 sketch、精确的准入判断。

Redis 是单线程、内存敏感、还要支持持久化。

它选了一条完全不同的路：**随机采样 + 淘汰池**。

下期把 Redis 的 `evict.c` 拆开看。

--

> 本期代码：`labs/eviction/02_tinylfu/`
