title: 淘汰策略 04 · 2Q、SLRU 与 ARC：给缓存分段
+++++

# 淘汰策略 04

## 不排序，分家：让扫描流量进不了「主卧」

>> 姚军

---

# 为什么分段能治扫描

----

## 回顾上期的失败

周期扫描下，LRU 命中率 11%，FIFO 反而 25%。

问题不在「淘汰谁」，而在「谁有资格进缓存」。

--

思路：

<red>不要用一个池子接所有流量，先分拣，再决定谁进主缓存。</red>

--

这一期讲三种分拣方案：

| 方案 | 分拣依据 |
|------|---------|
| 2Q | 是否被第二次访问 |
| SLRU | 试用期表现 |
| ARC | ghost 命中的方向，动态调比例 |

---

# 2Q：用 ghost 列表记住「谁被赶走」

----

## 三个区域

```text
新对象
  │
  ▼
┌─────────┐   淘汰（不丢 key）
│  A1in   │ ──────────────► ┌─────────┐
│  FIFO   │                 │  A1out  │  ghost，只存 key
└─────────┘                 └─────────┘
                                 │ 再次访问（命中 ghost）
                                 ▼
                            ┌─────────┐
                            │   Am    │  LRU，主缓存
                            └─────────┘
```

- **A1in**：新对象试用区，FIFO，约 10% 容量
- **A1out**：刚被 A1in 淘汰的 key 记录，不存 value
- **Am**：真正的主缓存，LRU

----

## 分拣逻辑

```python
def access(key):
    if key in am:                 # 主缓存命中
        am.touch(key); return am[key]
    if key in a1in:               # 试用区命中
        return a1in[key]
    if key in a1out:              # 命中 ghost：它被赶走过一次，又回来了
        a1out.remove(key)
        am.put(key)               # 晋升主缓存
        return load(key)
    # 全新对象
    put_into_a1in(key)
    return load(key)
```

--

关键在最后一步：

<red>全新对象只进 A1in，永远进不了 Am。</red>

扫描流量每个 key 只访问一次，全部在 A1in 里打转，随即被淘汰。

----

## 为什么 ghost 列表这么有效

ghost 只存 key，不存 value。

1000 个 ghost 记录的成本，大约是一个 LRU 节点的 1/10。

--

它提供的信息是：

```text
这个 key 在不久前被淘汰过，现在又被访问了
→ 说明它是「回头客」，不是一次性流量
```

<red>用极低的内存，换来了「二次访问」这个信号。</red>

---

# SLRU：试用期 + 保护区

----

## 结构比 2Q 更简单

```text
        ┌──────────────────────────────┐
        │ probation（试用区）  20%      │
        └──────────────────────────────┘
              │ 试用期内再次访问
              ▼
        ┌──────────────────────────────┐
        │ protected（保护区）  80%      │
        └──────────────────────────────┘
              │ protected 满了，最冷的降级
              ▼
          回到 probation
```

- 新对象一律进 probation
- 在 probation 被二次访问，晋升 protected
- protected 溢出，降级回 probation

--

没有 ghost 列表，实现更轻。

代价是：无法区分「从未访问」和「被淘汰后再访问」。

----

## InnoDB：SLRU 的生产版本

InnoDB 的 Buffer Pool 就是两段：

| 参数 | 默认值 | 含义 |
|------|--------|------|
| `innodb_old_blocks_pct` | 37 | old 区占比 |
| `innodb_old_blocks_time` | 1000 ms | 进入 old 区后多久内再次访问才晋升 |

--

`innodb_old_blocks_time` 是精髓：

```text
全表扫描时，同一个页会被连续访问多次（页内多行）
但没有时间间隔的连续访问，不算「热」
```

<red>只有间隔超过 1 秒的再次访问，才值得晋升。</red>

这一条把「扫描时的局部性」和「真实的重复访问」区分开了。

---

# ARC：让比例自己动

----

## 四个列表

| 列表 | 内容 | 作用 |
|------|------|------|
| T1 | 最近访问一次的对象 | recency |
| T2 | 访问两次以上的对象 | frequency |
| B1 | T1 的 ghost | 记录 recency 不足 |
| B2 | T2 的 ghost | 记录 frequency 不足 |

--

T1 + T2 占实际缓存，B1 + B2 只存 key。

参数 `p`：T1 的目标大小。

----

## 自适应规则

```python
def replace(in_b2):
    if in_b2:
        # 命中 B2：说明 frequency 区不够用
        p = min(p + delta, capacity)
    else:
        # 命中 B1：说明 recency 区不够用
        p = max(p - delta, 0)
```

`delta` 通常取 `max(1, len(B2) // len(B1))`，让调整幅度随 ghost 规模变化。

--

效应：

| 负载 | p 的变化 |
|------|---------|
| 扫描为主 | p 变大，T1 扩容，抗污染 |
| 热点稳定 | p 变小，T2 扩容，保频率 |

<red>ARC 不需要你告诉它负载长什么样，它自己试。</red>

----

## 一个最小 ARC 实现

```python
class ARC:
    def __init__(self, cap):
        self.cap = cap
        self.p = 0
        self.t1, self.t2 = OrderedDict(), OrderedDict()   # key -> value
        self.b1, self.b2 = OrderedDict(), OrderedDict()   # key -> None

    def get(self, key):
        if key in self.t1:
            self.t1.pop(key)
            self.t2[key] = None
            return self.t2[key]
        if key in self.t2:
            self.t2.move_to_end(key)
            return self.t2[key]
        return None

    def put(self, key, value):
        if key in self.b1:
            self.p = min(self.p + self._delta(), self.cap)
            self.b1.pop(key)
        elif key in self.b2:
            self.p = max(self.p - self._delta(), 0)
            self.b2.pop(key)
        self._evict()
        self.t1[key] = value
```

（完整版需要处理 T1/T2 的容量分配，配套代码里有）

--

注意：`t2` 的 value 这里简化了，真实实现要分开存 key 和 value。

---

# 三者对比

----

## 同一组 trace 下的命中率

| trace | LRU | 2Q | SLRU | ARC |
|-------|-----|----|------|-----|
| Zipf α=0.9 | 62% | 65% | 64% | **67%** |
| 周期扫描 | 11% | 48% | 45% | **56%** |
| 扫描 + 突发 | 18% | 41% | 44% | **52%** |
| 热点稳定 | 71% | 70% | 71% | **73%** |

容量为对象总数的 1%，示例 trace，脚本见配套代码。

--

## 成本对比

| 方案 | 实现复杂度 | 额外内存 | 每次访问开销 |
|------|-----------|---------|------------|
| 2Q | 中 | ghost 列表 | 两次字典查询 |
| SLRU | 低 | 无 | 一次晋升判断 |
| ARC | 高 | 两个 ghost 列表 | 多次分支 + 自适应 |

<red>ARC 命中率最高，但它的复杂度也是最高的。</red>

---

# 工程应用与坑

----

## 谁在用

| 系统 | 方案 | 说明 |
|------|------|------|
| InnoDB | SLRU | young / old 两段 + 时间阈值 |
| ZFS | ARC | 名字就来自这个算法 |
| Squid | LRU + 分段 | 早期 Web 缓存 |
| Caffeine | W-TinyLFU | 放弃 ARC，改用频率准入 |

--

Caffeine 作者 Ben Manes 写过：ARC 的专利和复杂度是放弃它的主要原因。

<red>算法选型从来不只是「谁命中率高」。</red>

----

## 坑一：ARC 的专利

ARC 由 IBM 在 2003 年申请专利，之后长期受保护。

这也是为什么：

- 开源系统里 ARC 的实现往往改头换面
- 很多团队直接用 2Q / SLRU 替代

专利到期后（2023 年前后），ARC 才重新被广泛讨论。

----

## 坑二：ghost 列表不是免费的

2Q 和 ARC 都依赖 ghost 记录。

如果 key 本身很大（比如 1 KB），ghost 只存 key 还好；

如果 key 是长字符串（URL、SQL），ghost 内存会迅速膨胀。

--

对策：

- 对 key 做定长哈希再存 ghost
- 限制 ghost 列表大小
- 命中 ghost 时用哈希比对，接受极小概率误判

----

## 坑三：`innodb_old_blocks_time` 调错会伤热点

把时间阈值调到很大（比如 10 秒），会变成：

```text
新页进来 → 10 秒内的重复访问都不算热 → 热点迟迟进不了 young 区
```

表现是：扫描被挡住了，正常热点的命中率也下降。

--

默认 1000 ms 是权衡结果，不要随意翻倍。

---

# 本期小结

----

## 三种分拣思路

1. **2Q**：用 ghost 列表识别「回头客」
2. **SLRU**：用试用期筛选，InnoDB 加了时间阈值
3. **ARC**：用两个 ghost 列表的方向，动态调整 recency / frequency 比例

--

## 一句话

<red>治扫描的核心不是「淘汰得更准」，而是「让垃圾进不来」。</red>

--

## 下期预告

2Q、ARC 都需要 ghost 列表和额外的分支判断。

2023 年之后出现了两个更「便宜」的答案：S3-FIFO 和 SIEVE。

它们只用 FIFO 和几个 bit，就在多个 trace 上打赢了 LRU。

下期看它们凭什么。

--

> 本期代码：`labs/eviction/04_arc_2q/`
