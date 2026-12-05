title: KV Manager 02 · PagedAttention 的核心数据结构
+++++

# 从零实现 KV Cache Manager 02

## 逻辑连续，物理离散：把操作系统搬进显存

>> 姚军

---

# 从一次碎片事故说起

----

## 显存还剩 8 GB，但新请求进不来

```text
[请求 A: 预留 4096][请求 B: 预留 4096][空闲 500][请求 C: 预留 4096]
                                                  ↑
                                            放不下
```

总空闲显存足够，但没有一块连续的 2 GB。

--

<red>碎片不是「内存不够」，是「连续的内存不够」。</red>

--

操作系统在 1960 年代就遇到过这个问题，答案是分页。

这一期把它搬到 GPU 上。

---

# 分页的三个概念

----

## 逻辑块与物理块

```text
请求视角（逻辑）          物理显存（真实）
┌────┬────┬────┐        ┌────┬────┬────┬────┬────┐
│ L0 │ L1 │ L2 │        │ P0 │ P1 │ P2 │ P3 │ P4 │
└────┴────┴────┘        └────┴────┴────┴────┴────┘
     │    │    │             ▲    ▲         ▲
     └────┼────┼─────────────┘    │         │
          └────┼──────────────────┘         │
               └────────────────────────────┘
```

- 每个块固定 16 个 token 的 KV
- 逻辑块连续，物理块可以任意分散

<red>请求以为自己用的是连续内存，实际是拼起来的。</red>

----

## Block Table：逻辑到物理的翻译表

```text
block_table = [P0, P4, P2]
```

含义：

| 逻辑块 | 物理块 | 覆盖 token 位置 |
|--------|--------|----------------|
| L0 | P0 | 0 ~ 15 |
| L1 | P4 | 16 ~ 31 |
| L2 | P2 | 32 ~ 47 |

--

## slot mapping：一步定位

```python
def slot(self, pos):
    logical = pos // self.block_size
    offset = pos % self.block_size
    return self.block_table[logical] * self.block_size + offset
```

--

以 pos=20、block_size=16 为例：

```text
logical = 20 // 16 = 1
offset  = 20 % 16  = 4
slot    = P4 * 16 + 4
```

<red>任何 token 的 KV，都能用一条乘加算出来。</red>

---

# 把数据结构写出来

----

## BlockTable

```python
class BlockTable:
    def __init__(self, block_size=16, blocks=None):
        self.block_size = block_size
        self.blocks = blocks or []      # 物理块 id 列表
        self.num_tokens = 0

    def slot(self, pos):
        if pos >= self.num_tokens:
            raise IndexError(pos)
        logical, offset = divmod(pos, self.block_size)
        return self.blocks[logical] * self.block_size + offset

    def append_slot(self):
        """追加一个 token，返回物理槽位；需要时由 Manager 分配新块"""
        pos = self.num_tokens
        self.num_tokens += 1
        return self.slot(pos)

    def tail_slots(self, k=1):
        """最后 k 个 token 的槽位，decode 时用"""
        return [self.slot(p) for p in range(self.num_tokens - k, self.num_tokens)]
```

--

注意 `append_slot` 里没有「分配块」：

<red>块表只管翻译，分配是 Manager 的事。</red>

两者分离，是后面能实现共享和迁移的前提。

----

## 一份真实的 KV 张量长什么样

vLLM 的 KV cache 在 GPU 上的布局（简化）：

```text
shape: [num_layers, 2, num_blocks, block_size, num_kv_heads, head_dim]
              │      │      │           │            │
              │      │      │           │            └─ 128
              │      │      │           └─ 每块 16 个 token
              │      │      └─ 物理块总数
              │      └─ K 和 V
              └─ 层数
```

--

按这个布局，写一个 token 的 KV：

```python
def write_kv(kv_cache, layer, slot, k, v):
    block_id, offset = divmod(slot, block_size)
    kv_cache[layer, 0, block_id, offset] = k
    kv_cache[layer, 1, block_id, offset] = v
```

--

<red>slot 是全局唯一的「槽位编号」，kernel 拿它直接寻址。</red>

---

# 为什么 block_size 是 16

----

## 三个约束

| block_size | 问题 |
|-----------|------|
| 1 | 每 token 一个块 → block table 长达序列长度，寻址开销爆炸 |
| 16 | vLLM 默认，权衡点 |
| 128 | 内部碎片变大，小请求浪费严重 |

--

## 内部碎片怎么算

最后一块通常填不满，平均浪费 `block_size / 2` 个 token 的空间。

| block_size | 平均浪费 | 4096 token 请求的浪费率 |
|-----------|---------|----------------------|
| 16 | 8 token | 0.2% |
| 64 | 32 token | 0.8% |
| 128 | 64 token | 1.6% |

--

看起来 128 也不高？

但短请求（比如 100 token）的浪费率是 `64 / 100 = 64%`。

<red>block_size 的代价，由短请求承担。</red>

---

# 分页带来了什么

----

## 显存利用率

| 方案 | 浪费来源 | 实测利用率 |
|------|---------|-----------|
| 连续预分配 | 预留 + 外部碎片 | 20% ~ 40% |
| 分页（block=16） | 末块内部碎片 | **95%+** |

--

vLLM 论文报告：分页浪费低于 4%。

我们的模拟器在随机长度请求下测到 96.2% 利用率（配套代码可复现）。

----

## 更重要的：共享

两个请求有相同前缀时，直接指向同一批物理块：

```text
请求 A: [P0, P4, P2]
请求 B: [P0, P4, P7]     ← 前两块共享
```

--

前提是**块不可变**：

- 前缀块只读，可以共享
- 一旦要写入共享块（比如 beam search 分叉），必须 copy-on-write

<red>分页的价值不只是省内存，是让「共享」变得可能。</red>

---

# 一个可运行的迷你版

----

## 分配 + 寻址

```python
class PagedKV:
    def __init__(self, num_blocks, block_size=16):
        self.block_size = block_size
        self.free = list(range(num_blocks))[::-1]
        self.tables = {}

    def create(self, req_id):
        self.tables[req_id] = BlockTable(self.block_size)

    def append(self, req_id):
        t = self.tables[req_id]
        if t.num_tokens % self.block_size == 0:
            if not self.free:
                raise MemoryError("no free block")
            t.blocks.append(self.free.pop())
        return t.append_slot()

    def free_req(self, req_id):
        t = self.tables.pop(req_id)
        self.free.extend(t.blocks)
```

--

50 行不到，已经具备分页的全部要素。

----

## 验证碎片

```python
import random

kv = PagedKV(num_blocks=1000)
for req in range(200):
    kv.create(req)
    for _ in range(random.randint(10, 100)):
        kv.append(req)

used = 1000 - len(kv.free)
tokens = sum(t.num_tokens for t in kv.tables.values())
print("块利用率:", used / 1000)
print("token 数:", tokens, "理论最少块:", (tokens + 15) // 16)
```

--

输出里会看到：实际用块数只比理论最少多几个。

<red>这「多出来的几个」，就是末块没填满的浪费。</red>

---

# 三个坑

----

## 坑一：以为 slot 是 token 的全局编号

slot 是「物理槽位」，不是位置。

同一个逻辑位置，在不同请求里对应不同 slot。

--

把 slot 当成 pos 传进 kernel，是初学实现最常见的 bug。

----

## 坑二：block table 每步都要传给 kernel

decode 时，attention 需要知道每个历史 token 的物理位置。

实现上有两种方式：

| 方式 | 代价 |
|------|------|
| 传 block table，kernel 内部翻译 | 表长随序列增长 |
| 预生成 slot mapping | 每步生成一次，内存换速度 |

vLLM 用前者，把 block table 作为 kernel 参数。

----

## 坑三：块大小与 kernel 绑定

很多 attention kernel（如 FlashAttention 的 paged 版本）对 block_size 有假设。

换了 block_size，kernel 的 tile 大小、共享内存用量都要重算。

<red>block_size 不是一个可以随便调的超参。</red>

---

# 本期小结

----

## 三句话

1. 分页 = 逻辑块连续 + 物理块离散
2. block_table 是翻译表，slot 是物理槽位编号
3. block_size=16 是「表长度」和「内部碎片」的权衡

--

## 下期预告

这一期我们假设「需要新块时，总能拿到」。

真实系统里：

- 块会被多个请求共享
- 释放时机不确定
- 前缀缓存需要哈希索引

下期实现 Block Manager：空闲队列、引用计数、前缀共享。

--

> 本期代码：`labs/kv_manager/02_paged/`
