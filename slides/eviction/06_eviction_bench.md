title: 淘汰策略 06 · 一周选出正确的淘汰策略
+++++

# 淘汰策略 06

## 别再问「哪个算法最好」，先搭一个评测台

>> 姚军

---

# 为什么你需要自己的评测台

----

## 别人的结论，对你可能完全相反

同一个 LRU：

| 场景 | 表现 |
|------|------|
| 搜索倒排索引缓存 | 很好 |
| 周期全表扫描的数据库 | 灾难 |
| KV Cache 淘汰 | 接近随机 |
| CDN 对象缓存 | 尚可 |

--

所以「LRU 好还是 TinyLFU 好」这个问题本身是无解的。

<red>能做的是：在你的 trace 上，量出差距。</red>

--

这一期给一套最小可用的方法论：

```text
trace → 重放器 → 指标 → 决策
```

每一步都有可以直接抄的代码。

---

# 第一步：拿到 trace

----

## 三种 trace，按可信度排序

| 来源 | 可信度 | 成本 |
|------|--------|------|
| 生产环境埋点 | 最高 | 需要改造，涉及隐私 |
| 公开 trace（SNIA、CDN） | 高 | 需要适配格式 |
| 合成 trace | 低 | 几分钟 |

--

建议：

<red>至少用一条真实 trace 校准，再用合成 trace 做压力测试。</red>

只有合成 trace 的评测，结论大概率不可信。

----

## 最小 trace 格式

每行一次访问：

```text
timestamp,key,size,op
1700000000,user:8848,128,get
1700000001,item:1024,4096,get
1700000002,item:1024,4096,put
```

四列足够：

| 列 | 用途 |
|----|------|
| timestamp | 计算命中延迟、并发度 |
| key | 命中判断 |
| size | 字节命中率、容量核算 |
| op | 区分读写（写分配策略不同） |

----

## 合成 trace 生成器

```python
import random

def zipf_trace(n, alpha=0.9, keys=100_000):
    """Zipf 分布访问"""
    weights = [1.0 / (i + 1) ** alpha for i in range(keys)]
    return random.choices(range(keys), weights=weights, k=n)

def scan_burst_trace(n, keys=100_000, period=50_000):
    """Zipf + 周期性全量扫描"""
    base = zipf_trace(n, 0.9, keys)
    for start in range(0, n, period):
        end = min(start + keys, n)
        base[start:end] = list(range(end - start))   # 顺序扫描
    return base
```

--

关键：**扫描段要覆盖整个 key 空间**，否则测不出污染。

---

# 第二步：重放器

----

## 骨架

```python
class Replayer:
    def __init__(self, policy, capacity_bytes):
        self.policy = policy
        self.capacity = capacity_bytes
        self.used = 0
        self.hits = self.misses = 0
        self.hit_bytes = self.miss_bytes = 0

    def run(self, trace):
        for ts, key, size, op in trace:
            hit = self.policy.get(key) is not None
            if hit:
                self.hits += 1
                self.hit_bytes += size
                continue
            self.misses += 1
            self.miss_bytes += size
            self._insert(key, size)

    def _insert(self, key, size):
        while self.used + size > self.capacity:
            victim = self.policy.evict()
            if victim is None:
                break
            self.used -= victim.size
        self.policy.put(key, size)
        self.used += size
```

--

注意 `evict()` 可能返回 None（容量小于单个对象），要防死循环。

----

## 三个容易写错的地方

| 错误 | 后果 |
|------|------|
| 不预热 | 前 10% 访问全是 miss，命中率被低估 |
| 按对象数算容量 | 大对象场景结论完全错 |
| 忽略写操作 | 写分配策略（write-allocate）影响巨大 |

--

正确做法：

```text
预热：丢弃前 10% 的统计
容量：按字节，且单独记录对象数
写：明确 write-allocate 还是 write-through
```

----

## 容量扫描

不要只测一个容量。

```python
for ratio in [0.001, 0.005, 0.01, 0.02, 0.05, 0.1]:
    cap = total_bytes * ratio
    run(policy, cap)
```

--

画出「命中率 - 容量」曲线后，很多争论会直接消失：

- 小容量下 S3-FIFO 领先
- 容量接近工作集后，所有策略收敛
- 曲线交叉点，才是你该关心的位置

<red>单点对比是评测里最大的谎言。</red>

---

# 第三步：指标

----

## 四个必须报的数

| 指标 | 说明 |
|------|------|
| 对象命中率 | hits / (hits + misses) |
| 字节命中率 | hit_bytes / total_bytes |
| P99 命中延迟 | 缓存命中路径的尾延迟 |
| 稳态吞吐 | 每秒访问数（固定命中率下） |

--

为什么必须同时报对象和字节命中率：

```text
小对象命中率 90%，字节命中率可能只有 40%
```

如果你的下游按带宽计费，字节命中率才是关键。

----

## 上界：Belady 最优

Belady 需要预知未来，现实中不可实现。

但它是**评测的标尺**：

```text
距离 Belady 越近，说明策略浪费的潜力越小
```

--

实现很简单：离线知道完整序列，淘汰「下次访问最远」的对象。

配套代码里有 20 行的实现，用来画上界线。

----

## 抖动比平均值更危险

同一个策略，跑 10 次不同 seed 的合成 trace：

| 统计量 | 命中率 |
|--------|--------|
| 平均 | 62% |
| 最好 | 66% |
| 最差 | **51%** |

--

如果你的业务对尾延迟敏感，最差一次的 51% 才是你会遇到的。

对策：

- 至少 5 个 seed，报中位数和区间
- 扫描负载单独测，不混在平均值里

---

# 第四步：决策

----

## 决策树

```text
负载里有明显的周期性扫描？
├─ 是 → 吞吐敏感？
│        ├─ 是 → S3-FIFO / SIEVE
│        └─ 否 → ARC / 2Q
└─ 否 → 频率分布明显（搜索/推荐）？
         ├─ 是 → W-TinyLFU
         └─ 否 → 命中延迟敏感？
                  ├─ 是 → SIEVE（命中路径最轻）
                  └─ 否 → LRU / 采样 LRU
```

--

决策树只是起点，最终仍以你的 trace 数据为准。

----

## 先卡住三个问题

在选算法之前，先回答：

| 问题 | 为什么关键 |
|------|-----------|
| 缓存的是值还是状态？ | 状态不能随便淘汰（KV Cache 就是） |
| 对象大小分布如何？ | 大对象会让按对象计的 LRU 失真 |
| 能否接受 1% 的命中率下降换 2 倍吞吐？ | 决定要不要换数据结构 |

--

第一个问题最重要。

<red>KV Cache 不是缓存，是推理状态。淘汰它要付重算代价。</red>

这也是下一个系列要讲的事。

---

# 一周落地流程

----

## Day 1-2：采集

- 从生产环境抽 24 小时访问日志
- 脱敏，转成四列格式
- 统计：对象数、总字节、大小分布、重复率

--

## Day 3：搭台

- 用本期的 Replayer 骨架
- 跑 LRU 作为基线
- 确认命中率与线上监控一致（误差 5% 以内）

<red>对不上就是 trace 有问题，先别急着换算法。</red>

----

## Day 4-5：横评

- 至少 4 个策略：LRU、S3-FIFO、SIEVE、W-TinyLFU
- 容量扫描 6 个点
- 3 个 seed
- 记录对象/字节命中率、P99、吞吐

--

## Day 6：灰度

- 线上 5% 流量切新策略
- 对比命中率、CPU、P99
- 观察 48 小时

--

## Day 7：决策

- 数据达标 → 全量
- 不达标 → 回滚，说明评测台漏了什么

<red>一次评测台搭好，后面每个季度都能复用。</red>

---

# 系列回顾

----

## 六期讲了什么

| 期数 | 主题 | 一句话 |
|------|------|--------|
| 01 | LRU 盲区 | 扫描会让命中率归零 |
| 02 | TinyLFU | 4 bit 记频率，准入控制 |
| 03 | Redis 采样 | 16 个槽换掉整条链表 |
| 04 | 2Q/SLRU/ARC | 分段或 ghost，挡住垃圾 |
| 05 | S3-FIFO/SIEVE | 更简单的结构赢在并发 |
| 06 | 评测台 | 用 trace 说话 |

--

## 一个总的结论

<red>淘汰策略没有最优解，只有「与负载匹配」的解。</red>

--

## 下一个系列

从零实现一个 AI KV Cache Manager：

- KV Cache 为什么不是缓存
- PagedAttention 的数据结构
- 块管理器、分配、淘汰
- GPU / CPU / SSD 三级迁移

淘汰策略会以「块级淘汰」的形式再出现一次，但约束完全不同。

--

> 全系列代码与 trace：`labs/eviction/`
