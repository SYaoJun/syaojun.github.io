---
layout: post
title: "VTune 火焰图：看穿被模板遮蔽的热点"
date: 2023-10-29
description: "视频文字版：VTune 火焰图：看穿被模板遮蔽的热点"
note_slug: perf-vtune_flame_graph
---

<div class="note-source">
  <strong>视频文字版</strong> &middot;
  <a href="{{ '/teaching/perf-vtune_flame_graph.html' | relative_url }}">配套幻灯片</a> &middot;
  <a href="https://www.bilibili.com/video/BV1hg4y1o7Sb" target="_blank" rel="noopener">Bilibili 视频</a>
</div>

<h2>VTune Profiler 实战</h2>

<div class="note-slide">
<h3>用火焰图看穿被遮蔽的热点</h3>
<blockquote>
<blockquote>
<p>姚军</p>
</blockquote>
</blockquote>
</div>

<h2>工具没有骗你，是默认视图骗了你</h2>

<div class="note-slide">
<h4>一个真实的分析结果</h4>
<p>Intel 官方 cookbook 里的 C++ 样例，Hotspots 分析跑完，
Top Hotspots 长这样：</p>
<table>
<thead>
<tr>
<th>排名</th>
<th>函数</th>
<th>CPU Time 占比</th>
</tr>
</thead>
<tbody>
<tr>
<td>1</td>
<td><code>std::vector</code> 模板</td>
<td>46.4%</td>
</tr>
<tr>
<td>2</td>
<td><code>boost::algorithm::detail::token_finderF</code> 模板</td>
<td>23.7%</td>
</tr>
<tr>
<td>3</td>
<td><code>main</code></td>
<td>14.9%</td>
</tr>
<tr>
<td>4</td>
<td><code>boost::algorithm::split_iterator</code> 模板</td>
<td>8.4%</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>四个里有三个是库模板，第四个是 main。</p>
<p><strong>这个列表告诉你「谁在花时间」，却完全没告诉你「该改哪里」。</strong></p>
</div>

<div class="note-slide">
<h4>换一个视图，答案就变了</h4>
<p>同一份数据，火焰图给出的是一条完整路径：</p>
<pre><code>splitByWordsBoost  -&gt;  boost::algorithm::split  -&gt;  token_finderF  -&gt;  std::vector
      13.992 s (81.7% CPU Time) 全部挂在这条链上
</code></pre>
<ul>
<li>归因清楚了：<code>splitByWordsBoost</code> 及其子调用吃了 81.7%。</li>
<li>结论可执行了：函数是我们自己写的，可以改。</li>
<li>迭代有基线了：下一轮就对着 13.992 s 比。</li>
</ul>
</div>

<div class="note-slide">
<p><strong>这就是这篇文章要讲的全部：如何让 profiling 结果变成可执行的结论。</strong></p>
</div>

<div class="note-slide">
<h4>官方的四轮迭代收益</h4>
<p>同一个程序，只换 split 实现，其他不动：</p>
<table>
<thead>
<tr>
<th>轮次</th>
<th>实现</th>
<th>Elapsed</th>
<th>split 函数 CPU Time</th>
</tr>
</thead>
<tbody>
<tr>
<td>1</td>
<td><code>boost::split</code></td>
<td>17.328 s</td>
<td>13.992 s（81.7%）</td>
</tr>
<tr>
<td>2</td>
<td><code>std::string::find</code> + <code>substr</code></td>
<td>12.016 s</td>
<td>8.702 s（73.6%）</td>
</tr>
<tr>
<td>3</td>
<td><code>std::string_view</code></td>
<td>6.421 s</td>
<td>3.618 s（57.6%）</td>
</tr>
<tr>
<td>4</td>
<td><code>string_view</code> + <code>reserve</code></td>
<td>4.252 s</td>
<td>1.484 s（35.8%）</td>
</tr>
</tbody>
</table>
<p><strong>总收益：17.3 s → 4.25 s，快 4 倍。</strong></p>
<p>数字来自 Intel VTune Cookbook 2025.4 的 <code>flame-graph-cpp</code> 配方（原始采集环境：Xeon E5-2695 v3 / Windows Server 2016 / VTune 2021.9）。</p>
</div>

<h2>先搞清楚 VTune 是什么</h2>

<div class="note-slide">
<h4>它在工具链里的位置</h4>
<table>
<thead>
<tr>
<th>工具</th>
<th>数据来源</th>
<th>强项</th>
<th>弱项</th>
</tr>
</thead>
<tbody>
<tr>
<td><code>gprof</code></td>
<td>编译插桩</td>
<td>调用次数精确</td>
<td>插桩开销大，内联后失真</td>
</tr>
<tr>
<td><code>perf</code></td>
<td>PMU + 采样</td>
<td>零安装、脚本化、内核态</td>
<td>指标要自己查 SDM，图形化弱</td>
</tr>
<tr>
<td><code>valgrind --tool=callgrind</code></td>
<td>二进制翻译</td>
<td>指令级精确</td>
<td>慢 20~50 倍，不能测真实时序</td>
</tr>
<tr>
<td><strong>VTune</strong></td>
<td>采样（PMU / 定时器）</td>
<td>微架构归因、源码关联、跨平台 GUI</td>
<td>装驱动要 root，结果文件大</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p><strong>VTune 不可替代的地方：它把「CPU 为什么停下」拆成了硬件计数器级别的原因。</strong></p>
</div>

<div class="note-slide">
<h4>四类分析类型，对应四个问题</h4>
<table>
<thead>
<tr>
<th>分析类型</th>
<th>回答的问题</th>
<th>命令</th>
</tr>
</thead>
<tbody>
<tr>
<td><strong>Hotspots</strong></td>
<td>时间花在哪个函数</td>
<td><code>-collect hotspots</code></td>
</tr>
<tr>
<td><strong>Microarchitecture Exploration</strong></td>
<td>流水线卡在哪一级</td>
<td><code>-collect uarch-exploration</code></td>
</tr>
<tr>
<td><strong>Memory Access</strong></td>
<td>访存瓶颈在 L1/L2/L3/DRAM 哪层</td>
<td><code>-collect memory-access</code></td>
</tr>
<tr>
<td><strong>Threading</strong></td>
<td>锁、同步、线程迁移的代价</td>
<td><code>-collect threading</code></td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>分析顺序几乎是固定的：</p>
<ol>
<li>Hotspots 找「谁」。</li>
<li>Microarchitecture 找「为什么慢」。</li>
<li>Memory Access 找「数据从哪来、为什么慢」。</li>
<li>Threading 找「并发到底并发了没有」。</li>
</ol>
<p><strong>跳步是最常见的浪费：还没定位函数就去分析缓存命中率。</strong></p>
</div>

<div class="note-slide">
<h4>三种驱动方式</h4>
<pre><code class="language-bash"># 1. GUI：图形化，适合探索
vtune-gui

# 2. CLI：可复现，适合写进脚本 / CI
vtune -collect hotspots -result-dir r001hs -- ./app

# 3. attach：进程已经在跑了
vtune -collect hotspots -target-pid 12345 -duration 30
</code></pre>
</div>

<div class="note-slide">
<p>做内容、做调优、写文章，<strong>一律用 CLI</strong>：</p>
<ul>
<li>命令能贴进文章，读者能复现。</li>
<li>结果目录能归档，半年后能拿出来对比。</li>
<li>参数即文档，不会出现「我当时点了哪个按钮」。</li>
</ul>
</div>

<h2>动手前的三道关</h2>

<div class="note-slide">
<h4>关一：编译选项</h4>
<pre><code class="language-bash">g++ -O2 -g -fno-omit-frame-pointer -std=c++17 split.cpp -o split -pthread
</code></pre>
<ul>
<li><code>-g</code>：没有调试信息，VTune 只能给你 <code>??</code> 和一堆十六进制地址。</li>
<li><code>-O2</code>：<strong>不要用 <code>-O0</code></strong>。不优化的代码跑出来的热点，和线上代码的热点毫无关系。</li>
<li><code>-fno-omit-frame-pointer</code>：让栈回溯便宜且可靠。</li>
<li><code>-O3</code> 可以用，但要预期到内联：小函数会从栈上消失。</li>
</ul>
</div>

<div class="note-slide">
<p><strong>最危险的做法：在 -O0 下调优，然后发版用 -O2。</strong></p>
<p>两个版本的瓶颈根本不是一个东西。</p>
</div>

<div class="note-slide">
<h4>关二：权限（Linux 上 90% 的失败卡在这）</h4>
<p>硬件事件采样需要读 PMU，需要下面任意一条：</p>
<pre><code class="language-bash"># 方案 A：装 Intel 采样驱动（推荐，一次到位）
cd /path/to/vtune/sepdk/src &amp;&amp; sudo ./insmod-sep -r -g $USER

# 方案 B：放开 perf 事件权限（临时）
sudo sysctl -w kernel.perf_event_paranoid=1

# 方案 C：容器里跑
docker run --cap-add=SYS_ADMIN --cap-add=SYS_PTRACE \
           -v /sys:/sys:ro -v /proc:/proc:ro ...
</code></pre>
</div>

<div class="note-slide">
<p>排查口诀：</p>
<ul>
<li>报 <code>Cannot enable Event-Based Sampling</code> → 驱动没装，或 PMU 被虚拟机屏蔽。</li>
<li>报 <code>Cannot Load Data File</code> → 结果目录权限 / 磁盘满。</li>
<li>只有函数名没有行号 → 缺 <code>-g</code>，或者二进制被 strip 了。</li>
</ul>
</div>

<div class="note-slide">
<h4>关三：符号</h4>
<pre><code class="language-bash"># 确认你的二进制里还有没有调试信息
file ./split                 # 看是否 "not stripped"
readelf -S ./split | grep debug

# 发行版常把符号拆出去，需要告诉 VTune 去哪找
vtune -collect hotspots -search-dir /usr/lib/debug:/path/to/split.debug.dSYM ...
</code></pre>
</div>

<div class="note-slide">
<ul>
<li><code>.debug</code> 文件可以单独归档，线上二进制照样能 strip。</li>
<li>用 <code>objcopy --only-keep-debug app app.debug</code> + <code>objcopy --strip-debug app</code> 分离。</li>
<li>没有源码也没关系：<code>-source-search-dir</code> 指向源码根目录即可。</li>
</ul>
</div>

<h2>把 cookbook 复现一遍</h2>

<div class="note-slide">
<h4>样例：1 亿个单词，四种切分方式</h4>
<pre><code class="language-cpp">#include &lt;vector&gt;
#include &lt;string&gt;
#include &lt;string_view&gt;
#include &lt;sstream&gt;
#include &lt;chrono&gt;
#include &lt;thread&gt;
#include &lt;iostream&gt;

using namespace std::chrono;

void generateRandomText(std::string&amp; text, size_t words, size_t symbolsInWord) {
    text.reserve(words * (symbolsInWord + 1));
    for (size_t i = 0; i &lt; words; i++) {
        for (size_t j = 0; j &lt; symbolsInWord; j++)
            text += 'a' + i % 26;
        text += ' ';
    }
}
</code></pre>
<p>1 亿词 × 10 字符 ≈ 1.1 GB 文本，单线程切分。</p>
</div>

<div class="note-slide">
<h4>四个实现</h4>
<pre><code class="language-cpp">// 1: stringstream，最"自然"的写法
void split_ss(const std::string&amp; t, std::vector&lt;std::string&gt;&amp; out) {
    std::istringstream iss(t);
    std::string w;
    while (iss &gt;&gt; w) out.push_back(w);
}

// 2: find + substr，手动扫描
void split_str(const std::string&amp; t, std::vector&lt;std::string&gt;&amp; out) {
    size_t start = 0, end = 0;
    while ((start = t.find_first_not_of(' ', end)) != std::string::npos) {
        end = t.find(' ', start);
        out.push_back(t.substr(start, end - start));   // 拷贝
    }
}

// 3: string_view，只存指针 + 长度，不拷贝
void split_sv(const std::string&amp; t, std::vector&lt;std::string_view&gt;&amp; out) {
    std::string_view v(t);
    size_t start = 0, end = 0;
    while ((start = v.find_first_not_of(' ', end)) != std::string_view::npos) {
        end = v.find(' ', start);
        out.emplace_back(v.substr(start, end - start));
    }
}

// 4: 同 3，但出参 vector 先 reserve
</code></pre>
</div>

<div class="note-slide">
<p>说明：cookbook 用的是 <code>boost::split</code>，这里换成 <code>std::istringstream</code>，
观测现象一致，但省掉你装 Boost 的 20 分钟。</p>
</div>

<div class="note-slide">
<h4>采集：一行命令</h4>
<pre><code class="language-bash">for mode in 1 2 3 4; do
  vtune -collect hotspots \
        -result-dir r00${mode}hs \
        -knob sampling-mode=hw \
        -knob enable-stack-collection=true \
        -- ./split ${mode}
done
</code></pre>
<ul>
<li><code>-knob sampling-mode=hw</code>：用 PMU 采样，精度 1 ms 级。</li>
<li>不加则走 user-mode 定时器采样（不需要驱动，精度差，但能看栈）。</li>
<li><code>--</code> 之后全部属于被测程序，<strong>少这个符号，参数会被 VTune 吃掉</strong>。</li>
</ul>
</div>

<div class="note-slide">
<p>跑完四份结果，用 GUI 打开任一份对比：</p>
<pre><code class="language-bash">vtune-gui r001hs
</code></pre>
</div>

<h2>第 1 轮：Top Hotspots 撒了谎</h2>

<div class="note-slide">
<h4>结果长这样</h4>
<table>
<thead>
<tr>
<th>函数</th>
<th>CPU Time</th>
</tr>
</thead>
<tbody>
<tr>
<td><code>std::vector&lt;std::string&gt;::_M_realloc_insert</code></td>
<td>46.4%</td>
</tr>
<tr>
<td><code>std::istream::sentry</code> / <code>operator&gt;&gt;</code> 模板</td>
<td>23.7%</td>
</tr>
<tr>
<td><code>main</code></td>
<td>14.9%</td>
</tr>
<tr>
<td><code>std::string</code> 构造 / 拷贝</td>
<td>8.4%</td>
</tr>
</tbody>
</table>
<p><code>split_ss</code> 一个都没进榜。</p>
</div>

<div class="note-slide">
<p>为什么？</p>
<ul>
<li>它在栈的第 3~4 层，Top Hotspots 只看 <strong>self time</strong>，也就是「函数自己花的 CPU 时间」。</li>
<li>真正的开销发生在它调用的 STL 模板里，所以计到了子函数头上。</li>
<li>模板函数展开后名字超长，GUI 里被截断，更加认不出来。</li>
</ul>
</div>

<div class="note-slide">
<h4>换一个问法：不是「谁最热」，而是「哪条路径最热」</h4>
<p>Bottom-up 视图可以看，但要点开 3~4 层才找得到 <code>split_ss</code>。</p>
<p>火焰图直接给答案：</p>
<pre><code>|  std::vector  |  string ctor  |  istream  |
+-------------------------------------------+
|  split_ss                                 |  &lt;- 一横条，宽 81.7%
+-------------------------------------------+
|  std::thread 启动的 service 线程           |
+-------------------------------------------+
|  main                                     |
+-------------------------------------------+
</code></pre>
<p><strong>一眼看到「整条链」而不是「最上层那个框」。</strong></p>
</div>

<h2>火焰图怎么读</h2>

<div class="note-slide">
<h4>四条规则，读错一条全盘皆输</h4>
<ol>
<li><strong>宽度 = CPU Time，含所有子调用</strong>。
   宽框不一定是瓶颈，可能是「它底下有个大坑」。</li>
<li><strong>水平轴不是时间轴</strong>。是按字母序排列的，方便比较，不代表先后。</li>
<li><strong>垂直轴是调用深度</strong>，从下往上：下面是调用者，上面是被调用者。</li>
<li><strong>从下往上、先看宽的</strong>。窄尖塔是细节，宽平台才是钱。</li>
</ol>
</div>

<div class="note-slide">
<p><strong>「火焰图看不出时间顺序」—— 这是 80% 的人第一次读错的地方。</strong></p>
</div>

<div class="note-slide">
<h4>与 Timeline 联动</h4>
<p>VTune 的火焰图不是孤立的：</p>
<ul>
<li>顶部 <strong>Timeline</strong> 面板显示线程活动轨迹。</li>
<li><strong>Filter By Thread</strong> 下拉框能只保留一个线程。</li>
<li>框选 Timeline 上的一段时间，火焰图会跟着只统计这段。</li>
</ul>
</div>

<div class="note-slide">
<p>样例程序开了两个线程：<code>main</code> 和 <code>service</code>。
真正干活的是 service，所以：</p>
<p><strong>Filter By Thread → 选中 service 线程 → 火焰图干净得像换了张图。</strong></p>
<p><strong>多线程程序不按线程过滤，火焰图基本没有可读性。</strong></p>
</div>

<div class="note-slide">
<h4>双击下钻到源码和汇编</h4>
<p>选中火焰图上任意一帧后：</p>
<ul>
<li>右侧 <strong>Call Stacks</strong> 面板列出经过这个函数的所有完整栈。</li>
<li>双击栈里的帧 → 跳到 <strong>Source / Assembly</strong> 视图。</li>
<li>源码行按耗时着色，热行直接标红。</li>
<li>汇编视图能精确到指令，看到是哪条 <code>mov</code> 在等内存。</li>
</ul>
</div>

<div class="note-slide">
<p>这一步是从「函数级」走到「指令级」的桥。</p>
<p><strong>很多微架构问题只有看到具体指令才解释得通。</strong></p>
</div>

<h2>第 2~4 轮：把归因变成行动</h2>

<div class="note-slide">
<h4>第 2 轮：<code>find + substr</code></h4>
<p>采集结果：</p>
<pre><code>split_str 及其子调用：8.702 s（73.6% CPU Time）
Elapsed：12.016 s
</code></pre>
<p>火焰图上的路径变了：</p>
<pre><code>|  _M_realloc_insert  |  std::string::string(const char*)  |
+----------------------------------------------------------+
|  split_str                                               |  &lt;- 73.6%
+----------------------------------------------------------+
</code></pre>
</div>

<div class="note-slide">
<p>问题清楚了：<strong>不是查找慢，是每个词都新建一个 <code>std::string</code></strong>。</p>
<p>1.1 亿个词，就是 1.1 亿次堆分配 + 1.1 亿次 memcpy。</p>
<p><strong>热点在 vector 上，病因在「要不要拷贝」上。</strong></p>
</div>

<div class="note-slide">
<h4>第 3 轮：<code>string_view</code>，消灭拷贝</h4>
<pre><code>split_sv 及其子调用：3.618 s（57.6% CPU Time）
Elapsed：6.421 s
</code></pre>
<p>火焰图顶部的高台塌了：</p>
<pre><code>|  _M_realloc_insert  |     &lt;- 仍在，还是宽
+---------------------+
|  split_sv           |     &lt;- 57.6%
+---------------------+
</code></pre>
</div>

<div class="note-slide">
<p><code>string_view</code> 只存指针和长度，<code>substr</code> 不再分配。</p>
<p>剩下的宽框只剩一个：<strong>vector 扩容</strong>。</p>
<p>因果链走到了倒数第二环。</p>
</div>

<div class="note-slide">
<h4>第 4 轮：<code>reserve</code>，消灭扩容</h4>
<pre><code>split_sv + reserve：1.484 s（35.8% CPU Time）
Elapsed：4.252 s
</code></pre>
<p>Top Hotspots 里再没有任何 STL 模板函数。</p>
<p>火焰图最宽的路径变成了 <code>main</code>（生成文本那一段）。</p>
</div>

<div class="note-slide">
<p>到这一步就该停：</p>
<ul>
<li>优化收益开始小于复杂度成本。</li>
<li>剩下的热点是「生成随机文本」，属于测试脚手架。</li>
<li><strong>知道什么时候停，比知道怎么优化更重要。</strong></li>
</ul>
</div>

<div class="note-slide">
<h4>四轮的归因链</h4>
<table>
<thead>
<tr>
<th>轮次</th>
<th>火焰图上一眼看到</th>
<th>结论</th>
<th>动作</th>
</tr>
</thead>
<tbody>
<tr>
<td>1</td>
<td>三层库模板压在我们函数上</td>
<td>归因被遮蔽</td>
<td>换实现</td>
</tr>
<tr>
<td>2</td>
<td>vector 扩容 + string 构造最宽</td>
<td>每词一次分配</td>
<td>消除拷贝</td>
</tr>
<tr>
<td>3</td>
<td>只剩 vector 扩容</td>
<td>扩容是最后一环</td>
<td>预分配</td>
</tr>
<tr>
<td>4</td>
<td>最宽的是 main</td>
<td>收益见顶</td>
<td>停</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p><strong>每一步的「动作」都由上一张图的「最宽框」直接决定。</strong></p>
<p>这就是火焰图真正的价值：不是画得好看，是每次都能推出下一步。</p>
</div>

<h2>从 Hotspots 走到微架构</h2>

<div class="note-slide">
<h4>Hotspots 只回答「谁」，不回答「为什么」</h4>
<p>同一个函数，可能因为完全不同的原因慢：</p>
<table>
<thead>
<tr>
<th>现象</th>
<th>硬件层面的原因</th>
<th>用什么查</th>
</tr>
</thead>
<tbody>
<tr>
<td>函数 40% CPU</td>
<td>后端卡在 L3 未命中</td>
<td><code>uarch-exploration</code></td>
</tr>
<tr>
<td>函数 40% CPU</td>
<td>分支预测失败 30%</td>
<td><code>uarch-exploration</code></td>
</tr>
<tr>
<td>函数 40% CPU</td>
<td>端口冲突，除法器打满</td>
<td><code>uarch-exploration</code></td>
</tr>
<tr>
<td>函数 40% CPU</td>
<td>跨 NUMA 节点读内存</td>
<td><code>memory-access</code></td>
</tr>
<tr>
<td>函数 40% CPU</td>
<td>自旋锁空转</td>
<td><code>threading</code></td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p><strong>同样的 40%，五种完全不同的修法。</strong></p>
</div>

<div class="note-slide">
<h4>Top-down：把「卡住」拆成四份</h4>
<pre><code>CPU 流水线槽位（100%）
├── Retiring              正常退休，真的在干活
├── Bad Speculation       白干：分支猜错、机器清空
├── Frontend Bound        前端喂不饱：取指、解码
└── Backend Bound         后端等资源
    ├── Core Bound        端口/执行单元不够
    └── Memory Bound
        ├── L1 / L2 Bound
        ├── L3 Bound
        └── DRAM Bound
</code></pre>
</div>

<div class="note-slide">
<p>用法极简：<strong>看哪一项超过 10%，就从那里往下钻</strong>。</p>
<p>不到 10% 的项，改它的收益上限也就 10%。</p>
</div>

<div class="note-slide">
<h4>关键指标</h4>
<table>
<thead>
<tr>
<th>指标</th>
<th>含义</th>
<th>健康值（经验）</th>
</tr>
</thead>
<tbody>
<tr>
<td>IPC</td>
<td>每周期退休指令数</td>
<td>&gt; 1.0 算流畅，&lt; 0.5 有明显停顿</td>
</tr>
<tr>
<td>CPI</td>
<td>每指令周期数，IPC 的倒数</td>
<td>与 IPC 互为倒数</td>
</tr>
<tr>
<td>Branch Mispredict Rate</td>
<td>分支猜错比例</td>
<td>&lt; 1% 良好，&gt; 5% 值得改</td>
</tr>
<tr>
<td>LLC MPKI</td>
<td>每千条指令的三级缓存缺失</td>
<td>&gt; 10 说明访存是主因</td>
</tr>
<tr>
<td>Memory Bandwidth</td>
<td>实际 DRAM 带宽 / 峰值</td>
<td>接近 80% 就是带宽墙</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p><strong>这些数字，只靠读代码永远得不到。</strong></p>
<p>必须让 CPU 自己告诉你。</p>
</div>

<div class="note-slide">
<h4>一个典型场景：memcpy 占了 60%，但你改不了它</h4>
<p>火焰图告诉你 <code>memcpy</code> 最宽。然后呢？</p>
<p><code>-collect memory-access</code> 之后能看到：</p>
<ul>
<li>这次拷贝跨越了 NUMA 节点（本地访问 vs 远程访问比例）。</li>
<li>数据量超过了 LLC，全是 DRAM Bound。</li>
<li>每 4K 页一次 TLB miss（大页没开）。</li>
</ul>
</div>

<div class="note-slide">
<p><strong>修法不在 <code>memcpy</code> 里，在调用它的地方：</strong></p>
<ul>
<li>换 <code>numa_alloc_onnode</code> 把数据放在本地节点。</li>
<li>提前做预取 / 换数据结构减少搬运。</li>
<li>开透明大页，或者用 <code>mmap(MAP_HUGETLB)</code>。</li>
</ul>
<p><strong>微架构视图能把你从「优化不了库函数」的死胡同里捞出来。</strong></p>
</div>

<div class="note-slide">
<h4>Threading：并发到底并发了没有</h4>
<p><code>-collect threading</code> 直接给出：</p>
<ul>
<li><strong>Elapsed Time vs CPU Time</strong>：比值接近 1 说明只有一个核在干活。</li>
<li><strong>Spin Time / Wait Time</strong>：线程到底是在自旋还是在睡。</li>
<li><strong>线程迁移次数</strong>：在 NUMA 机器上，迁移一次就意味着缓存全丢。</li>
<li><strong>锁竞争热力图</strong>：哪个 mutex 的所有者在拖后腿。</li>
</ul>
</div>

<div class="note-slide">
<p>最常见的发现：</p>
<blockquote>
<p>代码里写了 16 个线程，实际只有 1.3 个核在跑。</p>
</blockquote>
</div>

<div class="note-slide">
<h4>Linux 上 VTune 的边界</h4>
<table>
<thead>
<tr>
<th>情况</th>
<th>能不能用</th>
</tr>
</thead>
<tbody>
<tr>
<td>裸机 Intel Linux</td>
<td>完整功能</td>
</tr>
<tr>
<td>裸机 AMD Linux</td>
<td>采样能用，Intel 专属微架构指标不可用</td>
</tr>
<tr>
<td>虚拟机 / 云主机</td>
<td>需要宿主机透传 vPMU，多数公有云默认关闭</td>
</tr>
<tr>
<td>Docker 容器</td>
<td>需 <code>--cap-add SYS_ADMIN</code> 且挂载 <code>/sys</code> <code>/proc</code></td>
</tr>
<tr>
<td>Apple Silicon / macOS</td>
<td><strong>不支持</strong>，VTune 只出 Linux / Windows 版本</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>Mac 上的替代：远程到 Linux 机器，<code>vtune -target-system=ssh:user@host</code> 采集，本地 GUI 看结果。</p>
</div>

<h2>CLI：让 profiling 可复现</h2>

<div class="note-slide">
<h4>采集 + 出报告，两条命令</h4>
<pre><code class="language-bash"># 采集
vtune -collect hotspots -result-dir r001hs -- ./split 3

# 出文本报告（可直接贴进文章）
vtune -report hotspots -result-dir r001hs \
      -group-by=function \
      -column="CPU Time:Self,CPU Time:Total,Module" \
      -format=text
</code></pre>
</div>

<div class="note-slide">
<p>导出成网页：</p>
<pre><code class="language-bash">vtune -report hotspots -r r001hs -format=html -report-output=r001hs.html
</code></pre>
<p><strong>文本报告 + 采集命令 = 一个别人能完整复现的实验。</strong></p>
</div>

<div class="note-slide">
<h4>塞进 CI 的几个开关</h4>
<pre><code class="language-bash">vtune -collect hotspots \
      -result-dir r001hs \
      -quiet \                        # 不打进度条
      -data-limit=2000 \              # 结果上限 2 GB，防止撑爆磁盘
      -duration=60 \                  # 最多采 60 秒
      -return-app-exitcode \          # 把被测程序的退出码透传出来
      -- ./bench --iterations=100
</code></pre>
</div>

<div class="note-slide">
<ul>
<li><code>-return-app-exitcode</code> 是 CI 的关键：程序崩了，流水线要红。</li>
<li><code>-duration</code> 防长跑任务把 runner 卡死。</li>
<li><code>-result-dir</code> 用 commit hash 命名，方便回溯。</li>
</ul>
</div>

<div class="note-slide">
<h4>从 GUI 反查 CLI</h4>
<p>VTune 有个很实用的功能：GUI 里配好一次分析后，
可以在结果窗口一键生成 <strong>等价的命令行</strong>。</p>
<p>用途：</p>
<ul>
<li>先在图形界面摸索参数，再固化成脚本文档。</li>
<li>复现别人文章里的分析时，直接抄命令，不猜按钮。</li>
</ul>
</div>

<div class="note-slide">
<p><strong>会 GUI 的人做一次分析；会 CLI 的人做一百次。</strong></p>
</div>

<h2>五个一定会踩的坑</h2>

<div class="note-slide">
<h4>坑 1：把火焰图当时间轴读</h4>
<ul>
<li>水平方向是按字母序排的，<strong>不表示先后</strong>。</li>
<li>想看时间顺序，去看 <strong>Timeline</strong> 面板。</li>
<li>火焰图回答的是「谁调用了谁、各花多少」，不是「什么时候发生了什么」。</li>
</ul>
<p><strong>想要时间维度的火焰图，那叫 flame chart，不是 flame graph。</strong></p>
</div>

<div class="note-slide">
<h4>坑 2：<code>-O3</code> + 内联后帧全没了</h4>
<ul>
<li>小函数被内联进调用者，火焰图上直接消失。</li>
<li>看起来像「调用者自己很慢」，实际是被内联的孩子在慢。</li>
</ul>
</div>

<div class="note-slide">
<p>解法：</p>
<pre><code class="language-bash"># 保留内联帧（VTune 支持从 DWARF 里还原被内联的调用）
vtune -collect hotspots -knob enable-stack-collection=true \
      -knob sampling-mode=hw -- ./app

vtune -report hotspots -r r001hs -inline-mode=ext
</code></pre>
<p><code>-inline-mode=ext</code> 会把所有内联帧展开显示。</p>
<p><strong>调优时用 -O2 + 开内联帧，比用 -O0 准得多，也比 -O3 好看得多。</strong></p>
</div>

<div class="note-slide">
<h4>坑 3：容器 / 云主机里采不到硬件事件</h4>
<p>现象：只有函数名，没有微架构指标；或者直接报 <code>Cannot enable Event-Based Sampling</code>。</p>
<p>原因：vPMU 没透传，或者容器缺 capability。</p>
</div>

<div class="note-slide">
<ul>
<li>公有云：查实例规格是否支持 PMU（多数通用型不支持，部分计算型支持）。</li>
<li>KVM：需要 <code>&lt;cpu mode='host-passthrough'/&gt;</code> 才会暴露 PMU。</li>
<li>容器：<code>--cap-add=SYS_ADMIN --cap-add=SYS_PTRACE</code> 并只读挂载 <code>/sys</code>、<code>/proc</code>。</li>
</ul>
<p><strong>降级方案：用 user-mode sampling（不加 -knob sampling-mode=hw），至少能拿到火焰图和调用栈。</strong></p>
</div>

<div class="note-slide">
<h4>坑 4：进程太短，采不到几个样本</h4>
<p>4 秒的程序，10 ms 采样间隔 = 400 个样本，噪声极大。</p>
</div>

<div class="note-slide">
<p>三种解法：</p>
<ul>
<li>调小间隔：<code>-knob sampling-interval=1</code>（1 ms，样本量 10 倍）。</li>
<li>循环跑：<code>-- ./bench --repeat=100</code>，把被测代码放大。</li>
<li>用 <code>-duration</code> 明确截止，别让它采到程序退出前那一刻。</li>
</ul>
<p><strong>样本少于 1000，任何占比差异都不要当真。</strong></p>
</div>

<div class="note-slide">
<h4>坑 5：拿 VTune 去做它不擅长的事</h4>
<ul>
<li>想测<strong>分配器行为</strong>：用 <code>heaptrack</code> / <code>massif</code>，VTune 不是干这个的。</li>
<li>想测<strong>系统调用次数</strong>：用 <code>strace -c</code>。</li>
<li>想测<strong>锁的持有时间分布</strong>：<code>-collect threading</code> 可以，但 <code>perf lock</code> 更直接。</li>
<li>想看<strong>跨进程的调用关系</strong>：<code>perf</code> + 分布式追踪。</li>
</ul>
</div>

<div class="note-slide">
<p><strong>VTune 的主场是「单进程、CPU 侧、需要硬件计数器解释」的场景。</strong></p>
<p>超出这个范围，换工具比调参数快。</p>
</div>

<h2>小结</h2>

<div class="note-slide">
<h4>五句话</h4>
<ol>
<li><strong>Top Hotspots 只看 self time，会把热点算到库函数头上。</strong></li>
<li><strong>火焰图的宽度是 CPU Time（含子调用），水平轴不是时间。</strong></li>
<li><strong>按线程过滤 + 双击下钻源码，是从「函数」走到「指令」的两步。</strong></li>
<li><strong>Hotspots 回答「谁」，uarch-exploration 回答「为什么」。</strong></li>
<li><strong>CLI 采集 + 文本报告，才是一个别人能复现的实验。</strong></li>
</ol>
</div>

<div class="note-slide">
<p><strong>工具本身不难，难的是知道默认视图在什么情况下会骗你。</strong></p>
</div>

<div class="note-slide">
<h4>一张决策图</h4>
<pre><code>程序慢
 ├─ 不知道慢在哪         -&gt; -collect hotspots，看火焰图
 ├─ 知道函数但改不动     -&gt; -collect memory-access，看数据从哪来
 ├─ 怀疑流水线卡顿       -&gt; -collect uarch-exploration，看 Top-down
 ├─ 多线程没提速         -&gt; -collect threading，看 Elapsed/CPU 比值
 └─ 想长期监控趋势       -&gt; CLI + -report，进 CI
</code></pre>
</div>

<div class="note-slide">
<p><strong>先定位，再解释，最后才优化。顺序反了就是在猜。</strong></p>
</div>

<h2>练习</h2>

<div class="note-slide">
<h4>动手</h4>
<ol>
<li>用上面的样例代码，四轮全部跑一遍，验证官方那组数字的趋势（绝对值会不同）。</li>
<li>把 <code>-O2</code> 改成 <code>-O3</code>，观察火焰图上哪些帧消失了，再用 <code>-inline-mode=ext</code> 找回来。</li>
<li>加一个 <code>std::mutex</code> 保护的累加，用 <code>-collect threading</code> 看锁竞争。</li>
</ol>
<h4>思考</h4>
<ol start="4">
<li>为什么 <code>string_view</code> 版本仍然有 35.8% 的 CPU 时间？</li>
<li>如果你的机器在云上采不到硬件事件，你能得出哪些结论、不能得出哪些结论？</li>
</ol>
</div>

<div class="note-slide">
<h4>参考资料</h4>
<ul>
<li>Intel VTune Cookbook 2025.4 · <em>Improving Hotspot Observability in a C++ Application Using Flame Graphs</em></li>
<li>Intel VTune Cookbook 2025.4 · <em>Top-down Microarchitecture Analysis Method</em></li>
<li>Brendan Gregg, <em>Flame Graphs</em>（火焰图原始论文与方法）</li>
<li>Intel VTune User Guide · <em>Window: Flame Graph</em> / <em>Hotspots Analysis</em></li>
</ul>
</div>

<div class="note-slide">
<p><strong>下一期：把 VTune 挂到 PostgreSQL 上，看缓冲池淘汰的真实指令级行为。</strong></p>
</div>
