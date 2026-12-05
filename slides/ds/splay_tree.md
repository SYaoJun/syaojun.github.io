title: 伸展树（Splay Tree）
+++++

# 伸展树 Splay Tree
>> 姚军

---

# 为什么还需要另一种平衡树？

----

## 二叉搜索树的困境
- 查找、插入、删除的代价都是 $O(h)$，$h$ 为树高。
- 有序插入会退化成一条链，$h = n$。
- AVL 树、红黑树用高度、颜色等额外信息维持平衡，实现复杂。
- 它们对所有节点“一视同仁”，不关心谁被访问得更多。

--

现实中，访问往往有很强的<red>局部性</red>：刚访问过的数据，很可能马上又被访问。

----

## 利用局部性
- 缓存、索引、符号表都有明显的热点数据。
- 如果把热点节点不断推向靠近根的位置，平均访问代价会显著降低。
- 于是有了自调整（self-adjusting）的二叉搜索树：伸展树。

----

## 伸展树的核心思想
1. 不存储任何平衡信息：没有高度、颜色、优先级。
2. 每次访问节点 x 后，通过旋转把 x 一路推到根，称为 `splay(x)`。
3. 单次操作最坏 $O(n)$，但任意 m 次操作均摊 $O(m\log n)$。
4. 访问模式越局部，实际性能越好。

--

代价：树可能变得很不平衡，单次操作没有最坏情况保证。

---

# 旋转与三种情形

----

## 基础：旋转
- 左旋、右旋都保持二叉搜索树的中序序列不变。
- 把 x 旋转到父节点 p 的位置：
  - x 上升一层，p 下降一层；
  - x 原来靠向 p 的那棵子树，改挂到 p 的另一侧。
- 旋转只会改变局部指针，代价 O(1)。

--

下面的三种情形，都是由单旋转组合出来的。

----

## 情形 1：zig
- x 的父节点 p 就是根。
- 对 x 做一次旋转，x 成为新的根。

<img style="display:block;margin:0 auto;" src="img/splay_zig.svg" width="640">

----

## 情形 2：zig-zig
- x 与 p 同为左孩子，或同为右孩子。
- 先对 g 旋转 p，再对 p 旋转 x。
- 注意顺序：<red>先父后子</red>。

<img style="display:block;margin:0 auto;" src="img/splay_zigzig.svg" width="820">

----

## 情形 3：zig-zag
- x 与 p 一个在左、一个在右，方向相反。
- 先对 p 旋转 x，再对 g 旋转 x。
- 注意顺序：<red>先子后父</red>。

<img style="display:block;margin:0 auto;" src="img/splay_zigzag.svg" width="820">

----

## 为什么不能一路单旋到根？
- 设树是一条长链，访问最深的节点 x。
- 若每次都把 x 直接向上单旋（等价于 move-to-root），链的形状几乎不变，只是整体翻转。
- 下一次访问新的最深节点，仍然要走 $O(n)$ 步，m 次访问退化为 $O(mn)$。
- zig-zig 先把父节点提上来，相当于把访问路径<red>成对折叠</red>，路径长度大约减半，为均摊分析中的势能下降埋下伏笔。

--

一句话：zig-zig 的顺序不是随便定的，它决定了伸展树能否达到均摊 $O(\log n)$。

----

## splay 操作
```cpp
void splay(int x) {
    while (fa[x]) {
        int y = fa[x], z = fa[y];
        if (z) {
            // 同侧：先转 y；异侧：先转 x
            rotate(isRight(x) == isRight(y) ? y : x);
        }
        rotate(x);
    }
    root = x;
}
```

- 循环不变式：每次迭代后 x 的深度减少 2（没有祖父时减少 1）。
- 迭代实现，不用担心递归爆栈。

---

# 基本操作

----

## 查找
- 按普通 BST 查找。
- 找到就 `splay(x)`，把它推到根。
- 找不到也 `splay` 最后一个访问的节点，让“最接近”的节点上浮，为后续访问做准备。

```cpp
bool contains(int v) {
    int p = root, last = 0;
    while (p && val[p] != v) { last = p; p = ch[p][v > val[p]]; }
    if (p) { splay(p); return true; }
    if (last) splay(last);             // 把最后访问的节点提到根
    return false;
}
```

----

## 插入
- 按 BST 插入新叶子，然后 `splay` 新节点。
- 若键已存在，计数加一后再 `splay` 该节点。
- 插入后新节点一定在根，接下来访问它的代价是 O(1)。

```cpp
void insert(int v) {
    int p = root, f = 0;
    while (p && val[p] != v) { f = p; p = ch[p][v > val[p]]; }
    if (p) {
        ++cnt[p]; pull(p);             // 已存在
    } else {
        p = ++tot;
        val[p] = v; cnt[p] = sz[p] = 1;
        fa[p] = f;
        if (f) ch[f][v > val[f]] = p;
    }
    splay(p);
}
```

----

## 删除
- 先把目标节点 splay 到根。
- 若计数大于 1，直接减一。
- 否则拆掉根，合并左右两棵子树。
- 合并方法：在左子树中找最大节点 m，splay(m) 后把右子树挂到 m 的右侧。

--

因为 m 是左子树的最大值，它一定小于右子树中的所有键，挂上去后仍然满足 BST 性质。

----

## 删除：代码
```cpp
void erase(int v) {
    if (!contains(v)) return;          // 存在时 v 已在根
    int x = root;
    if (cnt[x] > 1) { --cnt[x]; pull(x); return; }
    int L = ch[x][0], R = ch[x][1];
    fa[L] = fa[R] = 0;                 // 断开左右子树
    if (!L) { root = R; return; }
    if (!R) { root = L; return; }
    root = L;                          // 在左子树中找最大值
    int m = L;
    while (ch[m][1]) m = ch[m][1];
    splay(m);                          // m 成为左子树的根
    ch[m][1] = R; fa[R] = m; pull(m);
}
```

--

空指针统一用哨兵 0 表示，`fa[0] = 0` 不会影响任何真实节点。

----

## split 与 join
- `split(v)`：把树拆成 `< v` 和 `>= v` 两棵。
  - 先 `contains(v)`；根的左子树全部小于 v，根和右子树全部不小于 v。
- `join(L, R)`：要求 L 中所有键都小于 R 中的键。
  - 在 L 中 splay 最大节点 m，把 R 挂到 m 的右子树。
- 用 split/join 可以组合出插入、删除、区间操作。
- 两者都是均摊 $O(\log n)$。

----

## 例子：访问 3
- 初始是一棵平衡的 1~7。
- 3 是 2 的右孩子，2 是 4 的左孩子，属于 zig-zag。
- 两次旋转后，3 成为根，树仍然保持 BST 性质。

<img style="display:block;margin:0 auto;" src="img/splay_access.svg" width="820">

--

继续访问 5，就会从当前的形状出发再调整一次，热点不断向根靠拢。

---

# 均摊分析

----

## 势能法
- 记 `size(x)` 为 x 子树的节点数，定义 rank：$r(x) = \log_2 size(x)$。
- 势函数：$\Phi(T) = \sum_{x \in T} r(x)$。
- 一步 zig-zig / zig-zag 的均摊代价 ≤ $3(r'(x) - r(x))$。
- 最后一步 zig 的均摊代价 ≤ $1 + 3(r'(x) - r(x))$。
- 累加后一次 splay 的均摊代价 ≤ $3(r(root) - r(x)) + 1 = O(\log n)$。

--

直观理解：zig-zig 把路径成对折叠，使势能大幅下降，相当于为后续操作“预付”了代价。

----

## 均摊结论
- 从空树开始，任意 m 次操作的总代价为 $O((n+m)\log n)$。
- 单次操作最坏仍然是 $O(n)$，例如在长链上访问最深节点。
- 初始建树可以递归地把有序数组建成平衡树，$O(n)$。

--

注意：这是均摊保证，不是最坏保证。实时系统里要谨慎使用。

----

## 顺序访问与动态最优性
- <red>顺序访问定理</red>：从任意一棵伸展树出发，按中序访问所有节点，总代价为 $O(n)$。
- 也就是说，顺序扫描的均摊代价是 $O(1)$。
- 静态最优性：对固定的访问概率，伸展树的代价不超过最优静态树的一个常数倍。
- <red>动态最优性猜想</red>：伸展树的代价不超过任意算法（即使提前知道整个访问序列）的常数倍。至今仍未解决。

---

# 工程与实践

----

## 与其他平衡树对比
| 树 | 平衡信息 | 单次最坏 | 均摊 |
|----|----------|----------|------|
| AVL | 高度 | O(log n) | O(log n) |
| 红黑树 | 颜色 | O(log n) | O(log n) |
| Treap | 随机优先级 | O(log n) 期望 | O(log n) 期望 |
| 伸展树 | 无 | O(n) | O(log n) |

--

- 伸展树的代码最短，不需要维护任何额外字段。
- 代价是单次操作可能退化，换取的是均摊效率和局部性。

----

## 应用场景
- 具有时间局部性的缓存、索引结构。
- Windows 内核中的缓存管理是伸展树的经典应用之一。
- 内存分配器、网络路由表等热点集中的场景。
- 作为 link-cut tree（动态树）的基础组件。
- 需要 split/join 的区间问题，例如维护序列的“文艺平衡树”。

--

不适合：对单次最坏延迟敏感、需要持久化（结构每次访问都会改变）的场景。

----

## 实现：节点与旋转
```cpp
const int MAXN = 100005;
int ch[MAXN][2], fa[MAXN], val[MAXN], cnt[MAXN], sz[MAXN];
int root, tot;

bool isRight(int x) { return ch[fa[x]][1] == x; }
void pull(int x) { sz[x] = sz[ch[x][0]] + sz[ch[x][1]] + cnt[x]; }

void rotate(int x) {
    int y = fa[x], z = fa[y], d = isRight(x);
    int b = ch[x][d ^ 1];              // x 的内侧子树
    ch[y][d] = b; if (b) fa[b] = y;
    if (z) ch[z][isRight(y)] = x;
    fa[x] = z;
    ch[x][d ^ 1] = y; fa[y] = x;
    pull(y); pull(x);
}
```

----

## 实现：splay
```cpp
void splay(int x) {
    while (fa[x]) {
        int y = fa[x], z = fa[y];
        if (z) rotate(isRight(x) == isRight(y) ? y : x);
        rotate(x);
    }
    root = x;
}
```

--

- 有祖父时先按同侧/异侧旋转一次，再把 x 旋上去。
- 每次循环 x 至少上升一层，直到成为根。

----

## 实现：按排名查询
- 利用 `sz` 可以在伸展树上做排名、第 k 小等操作。
- 找到目标后 splay 到根，保证后续访问更快。

```cpp
int kth(int k) {                       // 返回第 k 小的值，k 从 1 开始
    int p = root;
    while (p) {
        int l = sz[ch[p][0]];
        if (k <= l) p = ch[p][0];
        else if (k <= l + cnt[p]) { splay(p); return val[p]; }
        else { k -= l + cnt[p]; p = ch[p][1]; }
    }
    return -1;                         // k 越界
}
```

--

把 `sz` 换成区间标记并下传，就能支持区间翻转、区间加等操作。

----

## 常见坑
- 旋转后忘记 `pull`，`sz` 全部错误。
- `splay` 中先判断祖父是否存在，否则会访问空指针。
- 删除根之后忘记把新根的 `fa` 置 0。
- 重复键用 `cnt` 处理，避免插入相同节点。
- 递归实现 splay 或遍历时，链的深度可能达到 n，导致爆栈。
- 数组实现时节点编号从 1 开始，把 0 留作空指针哨兵。

----

## 小结
1. 伸展树不存平衡信息，靠 splay 把访问节点推到根。
2. zig、zig-zig、zig-zag 三种情形，关键是顺序。
3. 单次最坏 $O(n)$，任意 m 次操作均摊 $O((n+m)\log n)$。
4. 对局部性强的访问模式非常高效，顺序访问均摊 $O(1)$。
5. 代码短、常数小，是很多算法竞赛与系统实现的选择。

----

## 练习
1. 对链 1-2-3-4-5 依次访问 5、1、3，画出每次访问之后的树。
2. 证明：zig-zig 与 zig-zag 都不会改变中序遍历的结果。
3. 用 split/join 实现 `insert` 和 `erase`。
4. 在伸展树上维护区间和，并支持区间翻转。
5. 构造一个访问序列，使得伸展树的单次操作达到 $O(n)$。

---

# 谢谢
