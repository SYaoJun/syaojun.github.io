title: KV Manager 03 · 实现一个 Block Manager
+++++

# 从零实现 KV Cache Manager 03

## 空闲队列、引用计数、前缀共享：把块管起来

>> 姚军

---

# 上期的缺口

----

## 分页解决了一半问题

上期实现了「逻辑块 → 物理块」的映射。

但分配逻辑是假的：

```python
if not self.free:
    raise MemoryError("no free block")
```

--

真实系统里，块会被：

| 场景 | 需求 |
|------|------|
| 多个请求共享前缀 | 同一块被多处引用 |
| 请求结束 | 引用减一，归零才能回收 |
| 前缀命中 | 按内容找到已有块 |

--

<red>块需要被管理，而不只是被分配。</red>

---

# Block Manager 的职责

----

## 一张图

```text
        allocate(n)                 free(ids)
             │                         │
             ▼                         ▼
      ┌─────────────┐          ┌─────────────┐
      │  BlockPool  │◄─────────│  引用计数   │
      │ free_blocks │          │  ref_cnt    │
      └─────────────┘          └─────────────┘
             │                         ▲
             │ 命中                    │ 共享
             ▼                         │
      ┌─────────────┐          ┌─────────────┐
      │ prefix cache│─────────►│  多个请求   │
      │ hash → block│          │  的块表     │
      └─────────────┘          └─────────────┘
```

--

四个数据结构：

```python
self.free_blocks  = deque()        # 空闲块 id
self.ref_cnt      = [0] * num      # 每个块的引用数
self.hash_to_block = {}            # 前缀哈希 -> 块 id
self.block_to_hash = {}            # 反向索引，回收时用
```

----

## 三条不变量

| 不变量 | 含义 |
|--------|------|
| ref_cnt > 0 | 块在用，不能回收 |
| ref_cnt == 0 且不在 cache | 块在空闲队列 |
| 前缀块只读 | 要写共享块，必须 COW |

--

第三条是后面 fork 和 beam search 的基础。

<red>先立规矩，再写分配。</red>

---

# 分配：优先命中前缀

----

## allocate 的逻辑

```python
def allocate(self, block_hashes):
    """block_hashes: 每个逻辑块的哈希（完整块才有）"""
    blocks = []
    for h in block_hashes:
        block = self.hash_to_block.get(h)
        if block is not None:
            self.ref_cnt[block] += 1       # 命中：共享
            blocks.append(block)
        else:
            block = self._pop_free()
            self.hash_to_block[h] = block
            self.block_to_hash[block] = h
            self.ref_cnt[block] = 1
            blocks.append(block)
    return blocks
```

--

注意：命中缓存不等于「不用写」——

<red>命中的块里已经有 KV，直接复用；没命中的块才需要算。</red>

所以 prefill 时可以跳过命中部分，这是 prefix caching 省时间的地方。

----

## 块哈希怎么算

不能只哈希本块的 16 个 token：

```text
请求 A: [the, cat, sat, ...]       前缀不同
请求 B: [a, dog, ran, ...]         但某块 token 相同
```

--

正确做法是链式哈希：

```python
def block_hash(self, parent_hash, token_ids):
    return xxhash(parent_hash, token_ids)
```

```text
h0 = hash(None,      tokens[0:16])
h1 = hash(h0,        tokens[16:32])
h2 = hash(h1,        tokens[32:48])
```

<red>块的哈希包含它之前的所有内容，所以相同哈希 = 相同前缀。</red>

---

# 释放：引用计数

----

## free 的逻辑

```python
def free(self, block_ids):
    for b in block_ids:
        assert self.ref_cnt[b] > 0
        self.ref_cnt[b] -= 1
        if self.ref_cnt[b] == 0:
            # 不立刻放回空闲队列：先留在前缀缓存里
            self.cached.add(b)
```

--

为什么不立刻回收？

<red>刚释放的块，很可能马上被下一个相同前缀的请求命中。</red>

----

## 缓存的淘汰

块在前缀缓存里滞留，总要还给空闲队列。

策略：**引用计数为 0 的块，按 LRU 淘汰**。

```python
def _pop_free(self):
    if not self.free_blocks:
        self._evict_cache()          # 从缓存里回收一个
    return self.free_blocks.popleft()

def _evict_cache(self):
    while self.cached:
        b = self.cached_lru.pop()    # 最久未命中
        h = self.block_to_hash.pop(b, None)
        self.hash_to_block.pop(h, None)
        self.free_blocks.append(b)
        return
    raise MemoryError("no free block")
```

--

注意：上期讲的淘汰策略，在这里以「块级 LRU」的形式回来了。

但约束变了：**只能淘汰 ref_cnt == 0 的块**。

---

# 完整实现

----

## 核心类

```python
from collections import deque, OrderedDict

class BlockManager:
    def __init__(self, num_blocks, block_size=16):
        self.block_size = block_size
        self.free_blocks = deque(range(num_blocks))
        self.ref_cnt = [0] * num_blocks
        self.hash_to_block = {}
        self.block_to_hash = {}
        self.cached = OrderedDict()      # 缓存块，LRU 顺序

    def allocate(self, hashes):
        ids = []
        for h in hashes:
            b = self.hash_to_block.get(h)
            if b is None:
                b = self._new_block()
                self.hash_to_block[h] = b
                self.block_to_hash[b] = h
            self.ref_cnt[b] += 1
            self.cached.pop(b, None)     # 从缓存转回使用中
            ids.append(b)
        return ids

    def _new_block(self):
        if not self.free_blocks:
            self._evict_cache()
        return self.free_blocks.popleft()

    def free(self, ids):
        for b in ids:
            self.ref_cnt[b] -= 1
            if self.ref_cnt[b] == 0:
                self.cached[b] = None    # 进缓存，等待复用或淘汰

    def _evict_cache(self):
        if not self.cached:
            raise MemoryError("no evictable block")
        b, _ = self.cached.popitem(last=False)
        h = self.block_to_hash.pop(b, None)
        self.hash_to_block.pop(h, None)
        self.free_blocks.append(b)
```

--

80 行，覆盖了分配、共享、缓存、淘汰。

----

## fork：共享前缀

```python
def fork(self, parent_blocks, num_shared):
    shared = parent_blocks[:num_shared]
    for b in shared:
        self.ref_cnt[b] += 1
    return list(shared)
```

--

之后如果子请求要写共享块：

```python
def cow(self, block_id):
    if self.ref_cnt[block_id] == 1:
        return block_id
    new = self._new_block()
    copy_kv(block_id, new)
    self.ref_cnt[block_id] -= 1
    self.ref_cnt[new] = 1
    return new
```

<red>引用计数是 1 就不用拷，直接写。</red>

---

# 跑一遍：三个请求共享前缀

----

## 场景

```text
系统提示词 32 token（2 个块）
请求 A: 系统提示词 + 问题 A
请求 B: 系统提示词 + 问题 B
请求 C: 系统提示词 + 问题 C
```

--

## 执行

```python
mgr = BlockManager(num_blocks=10)

# A 先来，系统提示词的 2 个块被创建
a = mgr.allocate([h0, h1])          # ref_cnt: [1, 1]
# B、C 进来，直接命中
b = mgr.allocate([h0, h1])          # ref_cnt: [2, 2]
c = mgr.allocate([h0, h1])          # ref_cnt: [3, 3]

mgr.free(a)                          # ref_cnt: [2, 2]
mgr.free(b)                          # ref_cnt: [1, 1]
```

--

关键观察：

<red>3 个请求，系统提示词的 KV 只算了一遍。</red>

----

## 省了多少

| 项 | 无共享 | 有共享 |
|----|--------|--------|
| 系统提示词 prefill | 3 次 | **1 次** |
| 前缀显存 | 3 × 2 块 | **2 块** |

系统提示词越长，收益越大。

--

所以生产上的常见做法：

```text
把 system prompt、few-shot 示例、长文档前缀固定下来
→ 所有请求共享这一段 KV
→ TTFT 直接降一个数量级
```

---

# 工程对照：vLLM 怎么做的

----

## 结构对应

| 我们的实现 | vLLM |
|-----------|------|
| `free_blocks` | `BlockPool.free_blocks` |
| `ref_cnt` | 块级引用计数 |
| `hash_to_block` | 前缀缓存索引 |
| `allocate / free` | `KVCacheManager` 的分配接口 |
| `cow` | 写时复制（beam search、并行采样） |

--

vLLM 的早期版本把这套逻辑放在 `BlockSpaceManager` 里，新版本拆成了 `BlockPool` 和 `KVCacheManager`。

拆分的目的：把「物理块管理」和「调度决策」分开。

<red>物理层只管块，逻辑层决定给谁、给多少。</red>

----

## 哈希的工程细节

vLLM 用 token id 序列做哈希，并在块边界上做链式累积。

注意两个细节：

| 细节 | 原因 |
|------|------|
| 只缓存「满块」 | 半块的内容会变，哈希不稳定 |
| 哈希含模型标识 | 不同模型的 KV 不能混用 |

--

还有一个容易忽略的点：

<red>不同请求的 block table 不同，但物理块可以相同。</red>

这就是 PagedAttention 能共享的前提。

---

# 三个坑

----

## 坑一：释放后立刻复用，会踩到正在读的块

如果 kernel 还在异步读取某个块，而你把它分配给了新请求：

```text
旧请求的 attention 读到一半 → 块被覆盖 → 输出乱码
```

--

对策：

- 用 stream 同步，确认 kernel 完成再回收
- 或者维护「正在使用」的 epoch 计数

----

## 坑二：哈希碰撞

哈希碰撞会导致「不同前缀被当成相同」。

后果不是崩溃，是**静默的错误输出**。

--

对策：

- 用 64 位哈希（xxhash / blake3）
- 碰撞概率足够低，但关键场景仍要存原始 token 校验
- 至少存块内 token 的指纹

----

## 坑三：缓存把空闲块吃光

前缀缓存会保留大量 ref_cnt=0 的块。

如果缓存不设上限：

```text
空闲队列里没有块 → 触发淘汰 → 但缓存里的块可能马上要用
```

--

vLLM 的做法：缓存块可被随时回收，回收代价只是「下次重算」。

<red>前缀缓存本质上是「用显存换 prefill 时间」，和 KV 淘汰是同一笔账。</red>

---

# 本期小结

----

## 三个结构

1. `free_blocks`：空闲块队列
2. `ref_cnt`：引用计数，归零才可回收
3. `hash_to_block`：前缀哈希索引

--

## 一个原则

<red>物理块共享，逻辑块私有。</red>

--

## 下期预告

现在块能分配、能共享、能缓存了。

但显存总会满：

- 满了淘汰谁？
- 淘汰后请求怎么办？
- 是换出到 CPU，还是直接丢掉重算？

下期讲分配、释放和淘汰的完整调度。

--

> 本期代码：`labs/kv_manager/03_block_manager/`
