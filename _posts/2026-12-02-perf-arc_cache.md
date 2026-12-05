---
layout: post
title: "ARC 淘汰策略：适用场景、调优与验证"
date: 2026-12-02
description: "视频文字版：ARC 淘汰策略：适用场景、调优与验证"
note_slug: perf-arc_cache
---

<div class="note-source">
  <strong>视频文字版</strong> &middot;
  <a href="{{ '/teaching/perf-arc_cache.html' | relative_url }}">配套幻灯片</a> &middot;
  <a href="https://www.bilibili.com/video/BV1ujkvzqEjF" target="_blank" rel="noopener">Bilibili 视频</a>
</div>

<h2>ARC 淘汰策略</h2>

<div class="note-slide">
<h3>什么场景最适用？怎么证明它更好？</h3>
<blockquote>
<blockquote>
<p>姚军</p>
</blockquote>
</blockquote>
</div>

<h2>先看一个现场</h2>

<div class="note-slide">
<h4>一次全表扫描，把缓存打穿了</h4>
<p>一个跑得好好的服务，缓存命中率 99%。</p>
<p>有人执行了一条全表扫描：
- 大量只访问一次的页涌入缓存。
- 按 LRU 的规则，它们把热点页全部挤了出去。
- 扫描结束后，命中率掉到 <strong>3%</strong>，数据库被打回磁盘。</p>
</div>

<div class="note-slide">
<p>问题不在“缓存太小”，而在<strong>替换策略分不清“刚用过”和“经常用”</strong>。</p>
</div>

<h2>LRU 为什么会失效</h2>

<div class="note-slide">
<h4>LRU 的隐含假设</h4>
<p>LRU 假设：<strong>最近用过的，未来还会用。</strong></p>
<p>这在“热点稳定 + 访问局部性强”时成立。</p>
<p>但它有两个盲区：
- 顺序扫描：每个页只用一次，却全部进入 LRU 头部。
- 突发访问：一次性的大批量读取，同样会污染缓存。</p>
</div>

<div class="note-slide">
<h4>频率与近因的矛盾</h4>
<table>
<thead>
<tr>
<th>访问模式</th>
<th>LRU 的判断</th>
<th>真实价值</th>
</tr>
</thead>
<tbody>
<tr>
<td>热点页，每 10 秒一次</td>
<td>靠后</td>
<td>高</td>
</tr>
<tr>
<td>扫描页，只访问一次</td>
<td>最前</td>
<td>零</td>
</tr>
<tr>
<td>周期性批处理</td>
<td>时前时后</td>
<td>中</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>CLOCK 只是 LRU 的低成本近似，解决的是开销问题，不是判断力问题。</p>
</div>

<h2>ARC 的结构</h2>

<div class="note-slide">
<h4>四个列表</h4>
<p>ARC 把缓存分成两半，再各配一个“幽灵”列表：</p>
<table>
<thead>
<tr>
<th>列表</th>
<th>内容</th>
<th>作用</th>
</tr>
</thead>
<tbody>
<tr>
<td>T1</td>
<td>最近访问过 1 次的页</td>
<td>抓近因</td>
</tr>
<tr>
<td>T2</td>
<td>访问过 ≥2 次的页</td>
<td>抓频率</td>
</tr>
<tr>
<td>B1</td>
<td>从 T1 淘汰的页的编号</td>
<td>记录“该留没留”</td>
</tr>
<tr>
<td>B2</td>
<td>从 T2 淘汰的页的编号</td>
<td>记录“该留没留”</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>幽灵列表<strong>只存 key，不存数据</strong>，成本约为一个指针 + 哈希项。</p>
</div>

<div class="note-slide">
<h4>自适应参数 p</h4>
<p>$p$ 是 T1 的目标大小，也就是“给近因留多少预算”。</p>
<ul>
<li>命中 B1：说明最近淘汰的页很快又被访问 → <strong>p 增大</strong>，多给近因。</li>
<li>命中 B2：说明频繁访问的页被淘汰了 → <strong>p 减小</strong>，多给频率。</li>
</ul>
<p>命中 B1 时：</p>
<p>[
 p \leftarrow \min\left(c,\ p + \max\left(1, \frac{|B2|}{|B1|}\right)\right)
]</p>
<p>命中 B2 时：</p>
<p>[
 p \leftarrow \max\left(0,\ p - \max\left(1, \frac{|B1|}{|B2|}\right)\right)
]</p>
</div>

<div class="note-slide">
<p>调整幅度与两个幽灵列表的长度比挂钩：<strong>哪边欠得越多，往哪边补得越快</strong>。</p>
</div>

<div class="note-slide">
<h4>不变式</h4>
<p>[ |T1| + |T2| \le c, \qquad |T1| + |B1| \le c ]</p>
<ul>
<li>缓存总容量为 $c$ 个页。</li>
<li>幽灵列表总长度不超过 $c$。</li>
<li>所有操作均摊 $O(1)$。</li>
</ul>
</div>

<div class="note-slide">
<h4>核心逻辑（伪代码）</h4>
<pre><code class="language-cpp">void access(Page x) {
    if (x in T1 || x in T2) {          // 缓存命中
        move x to MRU of T2;           // 晋升为“频繁”
        return;
    }
    if (x in B1) {                     // 幽灵命中：近因不足
        p = min(c, p + max(1, B2.size() / max(1, B1.size())));
        evict(x);                      // 腾一个位置
        remove x from B1;
        insert x at MRU of T2;
        return;
    }
    if (x in B2) {                     // 幽灵命中：频率不足
        p = max(0, p - max(1, B1.size() / max(1, B2.size())));
        evict(x);
        remove x from B2;
        insert x at MRU of T2;
        return;
    }
    // 完全新页
    if (T1.size() + B1.size() == c) {
        if (B1.size() &lt; c) { remove LRU of B1; evict(); }
        else               { remove LRU of B1; }
    } else if (T1.size() + B1.size() &lt; c &amp;&amp;
               T1.size() + T2.size() + B1.size() + B2.size() &gt;= c) {
        if (T1.size() + T2.size() + B1.size() + B2.size() == 2 * c)
            remove LRU of B2;
        evict();
    }
    insert x at MRU of T1;
}
</code></pre>
</div>

<div class="note-slide">
<p><code>evict()</code> 的规则：从 T1 或 T2 的尾部淘汰一个页，移入对应的幽灵列表。完整判据是“$|T1| &gt; p$，或待访问页在 B2 中且 $|T1| = p$ 时淘汰 T1，否则淘汰 T2”；上面是<strong>简化版</strong>，精确逻辑见 ARC 论文。</p>
</div>

<h2>什么场景 ARC 最强</h2>

<div class="note-slide">
<h4>适配矩阵</h4>
<table>
<thead>
<tr>
<th>场景特征</th>
<th>ARC 表现</th>
<th>原因</th>
</tr>
</thead>
<tbody>
<tr>
<td>热点 + 周期扫描混合</td>
<td><strong>显著优于 LRU</strong></td>
<td>扫描页进 T1，很快被淘汰，不碰 T2</td>
</tr>
<tr>
<td>工作集大小随时间漂移</td>
<td>好</td>
<td>p 自适应，无需人工调参</td>
</tr>
<tr>
<td>对象大小差异大</td>
<td>一般</td>
<td>原生 ARC 按个数计，不按字节</td>
</tr>
<tr>
<td>访问分布稳定、纯热点</td>
<td>与 LRU 接近</td>
<td>没有可学的信号</td>
</tr>
<tr>
<td>纯随机访问</td>
<td>无优势</td>
<td>没有局部性可利用</td>
</tr>
<tr>
<td>极低延迟要求</td>
<td>谨慎</td>
<td>链表操作和哈希开销高于 CLOCK</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<h4>两个典型适用场景</h4>
<p><strong>1. 数据库 buffer pool</strong>
- 既有 OLTP 热点页，又有 OLAP 扫描。
- 页大小固定，ARC 的“按个数”假设成立。</p>
<p><strong>2. CDN / 对象缓存</strong>
- 热点内容 + 长尾内容并存。
- 但对象大小差异大，需要 size-aware 变体。</p>
</div>

<div class="note-slide">
<p>反例：纯 KV 缓存，key 均匀随机，ARC 的多列表开销换不来命中率。</p>
</div>

<h2>变体：别只会 ARC</h2>

<div class="note-slide">
<h4>几条主流路线</h4>
<table>
<thead>
<tr>
<th>策略</th>
<th>核心思想</th>
<th>适合</th>
</tr>
</thead>
<tbody>
<tr>
<td>LRU / CLOCK</td>
<td>近因</td>
<td>简单、稳定热点</td>
</tr>
<tr>
<td>2Q</td>
<td>两个队列，先进 A1 再晋升</td>
<td>抗扫描，实现简单</td>
</tr>
<tr>
<td>LIRS</td>
<td>用重用距离而非时间</td>
<td>强局部性、循环访问</td>
</tr>
<tr>
<td>ARC</td>
<td>近因 + 频率自适应</td>
<td>混合负载</td>
</tr>
<tr>
<td>W-TinyLFU</td>
<td>频率草图 + 窗口 LRU</td>
<td>高命中率，Caffeine 在用</td>
</tr>
<tr>
<td>S3-FIFO</td>
<td>三个 FIFO 队列 + 小频率门</td>
<td>高吞吐、SSD 友好</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>ARC 的优势是<strong>无需预知负载、无人工参数</strong>；代价是常数开销偏大。</p>
</div>

<div class="note-slide">
<h4>调优的四个旋钮</h4>
<ol>
<li><strong>p 的调整步长</strong>：太大震荡，太小跟不上负载变化。</li>
<li><strong>幽灵列表长度</strong>：决定“记忆”多久，通常取 $c$。</li>
<li><strong>分片数</strong>：降低锁竞争，但会破坏全局替换语义。</li>
<li><strong>大小感知</strong>：按字节而非按个数计费，避免大对象挤爆缓存。</li>
</ol>
</div>

<div class="note-slide">
<p>分片是吞吐与命中率的直接 trade-off，压测时必须一起看。</p>
</div>

<h2>怎么验证你的策略更好</h2>

<div class="note-slide">
<h4>三层验证，从便宜到贵</h4>
<table>
<thead>
<tr>
<th>层次</th>
<th>方法</th>
<th>能回答什么</th>
</tr>
</thead>
<tbody>
<tr>
<td>离线</td>
<td>Trace 回放</td>
<td>在真实访问序列上谁命中率高</td>
</tr>
<tr>
<td>离线</td>
<td>合成负载</td>
<td>极端场景下的鲁棒性</td>
</tr>
<tr>
<td>在线</td>
<td>Shadow cache</td>
<td>真实流量下的无风险对比</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>顺序很重要：先在离线排除明显更差的，再上线做影子验证。</p>
</div>

<div class="note-slide">
<h4>第一层：Trace 回放</h4>
<p>准备三样东西：
- 真实 trace：<code>(timestamp, key, size, op)</code>。
- 模拟器：实现 <code>access()</code> 的纯逻辑版本，不存真实数据。
- 报告：命中率、字节命中率、按时间段切片。</p>
<p>常用公开 trace：ARC 论文 trace、MSR Cambridge、SPC、Twitter cache trace。</p>
</div>

<div class="note-slide">
<p>注意：trace 要包含<strong>冷启动段</strong>，否则命中率虚高。</p>
</div>

<div class="note-slide">
<h4>第二层：合成负载</h4>
<p>构造可控的访问分布：</p>
<p>[ P(i) = \frac{1/i^{\alpha}}{\sum_j 1/j^{\alpha}} \quad (\text{Zipf}) ]</p>
<p>再叠加：
- 周期性全扫描（每 $T$ 秒扫一遍全量）。
- 工作集突变（第 $k$ 段切换到另一批热点）。</p>
</div>

<div class="note-slide">
<p>这一层不是为了证明“更快”，而是为了证明<strong>“不会崩”</strong>。</p>
</div>

<div class="note-slide">
<h4>第三层：Shadow cache</h4>
<p>线上同时跑两套策略：
- 生产流量走旧策略。
- 新策略只做“影子决策”，不真正淘汰数据。</p>
<p>比较两者的<strong>假想命中率</strong>，零风险。</p>
</div>

<div class="note-slide">
<p>前提：影子策略需要能根据 key 判断“如果是我，会不会命中”，所以要维护一份元数据。</p>
</div>

<div class="note-slide">
<h4>指标：不只看命中率</h4>
<table>
<thead>
<tr>
<th>指标</th>
<th>为什么重要</th>
</tr>
</thead>
<tbody>
<tr>
<td>Hit ratio</td>
<td>基础指标，但会被大对象稀释</td>
</tr>
<tr>
<td>Byte hit ratio</td>
<td>按字节加权，更接近真实收益</td>
</tr>
<tr>
<td>MRC（miss ratio curve）</td>
<td>不同容量下的完整曲线</td>
</tr>
<tr>
<td>p99 延迟</td>
<td>替换策略的常数开销会体现在尾延迟</td>
</tr>
<tr>
<td>CPU / 内存开销</td>
<td>幽灵列表本身也占内存</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<h4>MRC：用一条曲线代替一个点</h4>
<p>miss ratio curve 表示“缓存容量 → 缺失率”。</p>
<p>用 Mattson 栈算法离线计算：
- 对每个请求，维护一个按“下次访问距离”排序的栈。
- 栈深度就是它需要的缓存容量。
- 统计每个深度的缺失次数，得到完整 MRC。</p>
</div>

<div class="note-slide">
<p>好处：一次回放得到所有容量下的表现，不用反复调容量重跑。</p>
</div>

<div class="note-slide">
<h4>统计显著性</h4>
<ul>
<li>同一 trace 多次运行结果相同，但<strong>不同 trace 之间差异很大</strong>。</li>
<li>至少用 3 条不同来源的 trace，报告均值和区间。</li>
<li>差异小于 1% 时，先怀疑实现 bug，而不是宣称胜利。</li>
</ul>
</div>

<div class="note-slide">
<h4>一个可复现的实验框架</h4>
<pre><code>bench/
  traces/        # 原始 trace
  simulator.h    # 统一接口：access(key, size) / hit?
  policies/
    lru.cpp
    arc.cpp
    s3fifo.cpp
  run.py         # 扫容量、扫参数、输出 CSV
  report.ipynb   # 画 MRC、命中率对比
</code></pre>
</div>

<div class="note-slide">
<p>统一接口是关键：<strong>策略只依赖 access 序列，不依赖真实存储</strong>，这样对比才公平。</p>
</div>

<div class="note-slide">
<h4>四个常见错误</h4>
<ol>
<li>只测一条 trace 就下结论。</li>
<li>忽略对象大小，用小对象撑高命中率。</li>
<li>热身不足，把冷启动算进稳态。</li>
<li>只报平均值，不报尾延迟和 CPU 开销。</li>
</ol>
</div>

<h2>实现要点</h2>

<div class="note-slide">
<h4>数据结构</h4>
<ul>
<li>四个双向链表：T1、T2、B1、B2。</li>
<li>一个哈希表：key → 节点指针 + 所在列表。</li>
<li>$p$ 用一个整数或浮点计数。</li>
</ul>
</div>

<div class="note-slide">
<p>所有操作 $O(1)$，但常数比 LRU 大：一次访问最多涉及 4 次链表移动。</p>
</div>

<div class="note-slide">
<h4>并发</h4>
<ul>
<li>全局锁最简单，但高并发下会成为瓶颈。</li>
<li>分片可以缓解，但 ARC 的 $p$ 是全局量，分片后退化为“每个分片各自自适应”。</li>
<li>折中：分片 + 定期同步 $p$，或使用 per-CPU 缓存 + 全局淘汰。</li>
</ul>
</div>

<h2>小结</h2>

<div class="note-slide">
<h4>四句话</h4>
<ol>
<li>LRU 的问题不是慢，是分不清“刚用过”和“经常用”。</li>
<li>ARC 用幽灵列表学习“该留没留”，用 $p$ 在近因和频率之间自适应。</li>
<li>它最适合<strong>混合负载、工作集漂移</strong>；纯随机和极低延迟场景未必划算。</li>
<li>验证要三层：trace 回放、合成负载、影子缓存；指标要看 MRC 和尾延迟。</li>
</ol>
</div>

<div class="note-slide">
<blockquote>
<p>下一节：如果把淘汰策略放进 SSD 上的 LSM 引擎，还要考虑写放大和 GC。</p>
</blockquote>
</div>

<h2>练习</h2>

<div class="note-slide">
<ol>
<li>构造一条 Zipf 分布 + 周期扫描的 trace，比较 LRU、2Q、ARC 的命中率。</li>
<li>证明 ARC 的不变式 $|T1| + |B1| \le c$ 在 <code>access()</code> 的每个分支后都成立。</li>
<li>把 ARC 改成按字节计费，$p$ 的含义要怎么变？</li>
<li>分片数为 16 时，ARC 的命中率会下降多少？设计实验测量。</li>
<li>用 Mattson 栈算法手算一条长度为 10 的访问序列的 MRC。</li>
</ol>
</div>

<h2>谢谢</h2>
