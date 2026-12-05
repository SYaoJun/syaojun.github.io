---
layout: post
title: "io_uring 与 NVMe：什么场景才能吃满硬件"
date: 2025-01-09
description: "视频文字版：io_uring 与 NVMe：什么场景才能吃满硬件"
note_slug: perf-io_uring_nvme
---

<div class="note-source">
  <strong>视频文字版</strong> &middot;
  <a href="{{ '/teaching/perf-io_uring_nvme.html' | relative_url }}">配套幻灯片</a> &middot;
  <a href="https://www.bilibili.com/video/BV1kyr6Y8Eap" target="_blank" rel="noopener">Bilibili 视频</a>
</div>

<h2>iouring 与 NVMe</h2>

<div class="note-slide">
<h3>什么场景才能真正吃满硬件？</h3>
<blockquote>
<blockquote>
<p>姚军</p>
</blockquote>
</blockquote>
</div>

<h2>一个反直觉的结论</h2>

<div class="note-slide">
<h4>同一块盘，两种引擎，结果相反</h4>
<p>4K 随机读，队列深度 QD=1：</p>
<table>
<thead>
<tr>
<th>引擎</th>
<th>IOPS</th>
<th>p99 延迟</th>
</tr>
</thead>
<tbody>
<tr>
<td>同步 pread</td>
<td>基准</td>
<td>最低</td>
</tr>
<tr>
<td>io_uring</td>
<td>略低</td>
<td>略高</td>
</tr>
</tbody>
</table>
<p>队列深度 QD=32：</p>
<table>
<thead>
<tr>
<th>引擎</th>
<th>IOPS</th>
<th>p99 延迟</th>
</tr>
</thead>
<tbody>
<tr>
<td>同步 pread（多线程）</td>
<td>受线程数限制</td>
<td>抖动大</td>
</tr>
<tr>
<td>io_uring</td>
<td><strong>数倍提升</strong></td>
<td>更稳定</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>io_uring 不是“更快的 IO”，是<strong>“更省成本的批量提交”</strong>。</p>
</div>

<h2>NVMe 的硬件特性</h2>

<div class="note-slide">
<h4>队列模型</h4>
<ul>
<li>最多 65535 个队列对（Queue Pair）。</li>
<li>每个队列深度最大 65536 条命令。</li>
<li>提交队列 SQ、完成队列 CQ 通过 doorbell 寄存器通知。</li>
</ul>
</div>

<div class="note-slide">
<p>这意味着硬件天生支持<strong>极深的并发</strong>，问题是软件能不能喂饱它。</p>
</div>

<div class="note-slide">
<h4>延迟量级</h4>
<table>
<thead>
<tr>
<th>设备类型</th>
<th>随机读延迟</th>
</tr>
</thead>
<tbody>
<tr>
<td>企业级 NVMe</td>
<td>3 ~ 10 μs</td>
</tr>
<tr>
<td>消费级 NVMe</td>
<td>20 ~ 100 μs</td>
</tr>
<tr>
<td>SATA SSD</td>
<td>100 ~ 500 μs</td>
</tr>
<tr>
<td>机械盘</td>
<td>5 ~ 10 ms</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>单次 IO 只要几微秒，<strong>一次系统调用就可能比 IO 本身还贵</strong>。</p>
</div>

<div class="note-slide">
<h4>并行单元与写放大</h4>
<ul>
<li>闪存内部按 channel / chip / die / plane 并行。</li>
<li>写入必须先擦除，垃圾回收（GC）会产生额外写。</li>
<li>预留空间（OP）越多，GC 越从容，稳态写性能越好。</li>
</ul>
</div>

<div class="note-slide">
<p>这解释了一个现象：<strong>顺序写跑分很高，稳态随机写会掉到几分之一</strong>。</p>
</div>

<div class="note-slide">
<h4>4K 随机 vs 128K 顺序</h4>
<table>
<thead>
<tr>
<th>模式</th>
<th>瓶颈</th>
<th>优化方向</th>
</tr>
</thead>
<tbody>
<tr>
<td>4K 随机</td>
<td>IOPS、队列深度</td>
<td>提高并发、减少 syscall</td>
</tr>
<tr>
<td>128K 顺序</td>
<td>带宽</td>
<td>大块传输、减少拷贝</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>所以“要不要上 io_uring”，先看你的负载属于哪一类。</p>
</div>

<h2>传统 IO 路径的瓶颈</h2>

<div class="note-slide">
<h4>一次同步读发生了什么</h4>
<ol>
<li>用户态陷入内核（syscall）。</li>
<li>内核检查 page cache，未命中则构造块层请求。</li>
<li>驱动把命令写入 SQ，敲 doorbell。</li>
<li>进程睡眠等待完成。</li>
<li>中断唤醒，数据拷贝回用户态。</li>
</ol>
</div>

<div class="note-slide">
<p>一次 IO 至少两次上下文切换，加上一次数据拷贝。</p>
</div>

<div class="note-slide">
<h4>O_DIRECT 解决了什么</h4>
<ul>
<li>绕过 page cache，避免双份内存和拷贝。</li>
<li>但仍然是<strong>一次 syscall 一次 IO</strong>，无法批量提交。</li>
</ul>
</div>

<div class="note-slide">
<h4>libaio 的局限</h4>
<ul>
<li>只支持 O_DIRECT，带缓冲的 IO 会退化为同步。</li>
<li><code>io_submit</code> 仍是系统调用，完成通知依赖轮询或 eventfd。</li>
<li>接口难用，错误处理复杂。</li>
</ul>
</div>

<div class="note-slide">
<p>这就是 io_uring 出现的直接原因。</p>
</div>

<h2>iouring 的机制</h2>

<div class="note-slide">
<h4>共享内存的双环</h4>
<ul>
<li>SQ 和 CQ 通过 <code>mmap</code> 映射到用户态。</li>
<li>用户态直接写 SQE，不需要每次 syscall。</li>
<li>内核把完成结果写回 CQE，用户态直接读。</li>
</ul>
</div>

<div class="note-slide">
<p>极端情况下（SQPOLL），提交完全不需要系统调用。</p>
</div>

<div class="note-slide">
<h4>四个关键能力</h4>
<table>
<thead>
<tr>
<th>能力</th>
<th>作用</th>
</tr>
</thead>
<tbody>
<tr>
<td>批量提交</td>
<td>一次 <code>io_uring_submit</code> 提交多条命令</td>
</tr>
<tr>
<td>注册缓冲区</td>
<td>避免每次 IO 做页面锁定</td>
</tr>
<tr>
<td>注册文件</td>
<td>减少 fd 查找开销</td>
</tr>
<tr>
<td>链式操作</td>
<td>多条命令按顺序执行，如写 + fsync</td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<h4>最小示例</h4>
<pre><code class="language-cpp">#include &lt;liburing.h&gt;

io_uring ring;
io_uring_queue_init(256, &amp;ring, 0);

struct io_uring_sqe *sqe = io_uring_get_sqe(&amp;ring);
io_uring_prep_read(sqe, fd, buf, 4096, offset);
io_uring_submit(&amp;ring);

struct io_uring_cqe *cqe;
io_uring_wait_cqe(&amp;ring, &amp;cqe);
int ret = cqe-&gt;res;
io_uring_cqe_seen(&amp;ring, cqe);
</code></pre>
</div>

<div class="note-slide">
<p>这是“能用”；要“吃满”，还得加上注册缓冲区和批量提交。</p>
</div>

<div class="note-slide">
<h4>SQPOLL 模式</h4>
<pre><code class="language-cpp">io_uring_queue_init(256, &amp;ring, IORING_SETUP_SQPOLL);
</code></pre>
<ul>
<li>内核线程持续轮询 SQ，用户态写入即被处理。</li>
<li>省掉 <code>io_uring_enter</code> 的开销。</li>
<li>代价：一个核被占住，且需要相应权限。</li>
</ul>
</div>

<div class="note-slide">
<p><strong>只有 IO 足够密集时，轮询才划算。</strong>低频场景用 SQPOLL 是浪费。</p>
</div>

<h2>四种能发挥硬件特性的场景</h2>

<div class="note-slide">
<h4>场景一：高 QD 随机读</h4>
<ul>
<li>数据库索引查找、KV 点查。</li>
<li>特征：单次 4K~16K，QD 需要 32 以上。</li>
<li>io_uring 优势最大：批量提交 + 深队列。</li>
</ul>
</div>

<div class="note-slide">
<p>判断标准：<strong>你的线程数 × 每线程并发是否已经打满设备 IOPS</strong>。</p>
</div>

<div class="note-slide">
<h4>场景二：WAL 批量写 + fsync</h4>
<pre><code class="language-cpp">// 写日志 + 刷盘，链式提交
sqe1 = io_uring_get_sqe(&amp;ring);
io_uring_prep_write(sqe1, fd, buf, len, off);
sqe2 = io_uring_get_sqe(&amp;ring);
io_uring_prep_fsync(sqe2, fd, IORING_FSYNC_DATASYNC);
sqe1-&gt;flags |= IOSQE_IO_LINK;   // 顺序执行
</code></pre>
</div>

<div class="note-slide">
<p>把“写 + fsync”合并成一次提交，减少往返，是 WAL 场景的常见优化。</p>
</div>

<div class="note-slide">
<h4>场景三：每核一个 ring</h4>
<ul>
<li>每个工作线程独立 ring，避免共享 SQ 的竞争。</li>
<li>配合 <code>IORING_SETUP_SQ_AFF</code> 绑定核。</li>
<li>适合多核网关、代理、存储服务。</li>
</ul>
</div>

<div class="note-slide">
<p>注意：多个 ring 共享同一块设备时，设备侧仍然是统一调度的，<strong>ring 隔离不等于 IO 隔离</strong>。</p>
</div>

<div class="note-slide">
<h4>场景四：网络多路复用</h4>
<ul>
<li><code>IORING_OP_ACCEPT</code> 的 multishot 模式，一次提交持续接受连接。</li>
<li><code>IORING_OP_RECV</code> 的 multishot，持续收包。</li>
<li>适合高连接数的服务端。</li>
</ul>
</div>

<div class="note-slide">
<p>这把“事件循环”从 epoll 的“通知 + 再 read”变成“直接投递读请求”。</p>
</div>

<div class="note-slide">
<h4>反面场景：别硬上</h4>
<table>
<thead>
<tr>
<th>场景</th>
<th>为什么不适合</th>
</tr>
</thead>
<tbody>
<tr>
<td>QD=1 的低延迟单次 IO</td>
<td>提交开销占比高</td>
</tr>
<tr>
<td>顺序大块读且命中 page cache</td>
<td>内核路径已经足够快</td>
</tr>
<tr>
<td>元数据密集（大量 open/stat）</td>
<td>提升有限，复杂度高</td>
</tr>
<tr>
<td>内核版本过旧</td>
<td>功能和稳定性都不完整</td>
</tr>
</tbody>
</table>
</div>

<h2>怎么测：用数据说话</h2>

<div class="note-slide">
<h4>fio 对比三种引擎</h4>
<pre><code class="language-bash"># io_uring
fio --name=randread --ioengine=io_uring --iodepth=32 \
    --bs=4k --rw=randread --direct=1 --filename=/dev/nvme0n1 \
    --runtime=60 --time_based

# libaio
fio --name=randread --ioengine=libaio --iodepth=32 \
    --bs=4k --rw=randread --direct=1 --filename=/dev/nvme0n1

# 同步
fio --name=randread --ioengine=psync --iodepth=1 \
    --bs=4k --rw=randread --direct=1 --filename=/dev/nvme0n1
</code></pre>
</div>

<div class="note-slide">
<p>一定要扫 QD：1、8、32、128、256，才能看出拐点。</p>
</div>

<div class="note-slide">
<h4>看哪些指标</h4>
<table>
<thead>
<tr>
<th>指标</th>
<th>含义</th>
</tr>
</thead>
<tbody>
<tr>
<td>IOPS</td>
<td>吞吐能力</td>
</tr>
<tr>
<td>p50 / p99 / p999 延迟</td>
<td>尾延迟是否可控</td>
</tr>
<tr>
<td>CPU per IO</td>
<td>每次 IO 消耗多少 CPU</td>
</tr>
<tr>
<td>上下文切换次数</td>
<td><code>vmstat -w</code>、<code>pidstat -w</code></td>
</tr>
</tbody>
</table>
</div>

<div class="note-slide">
<p>io_uring 的收益常常体现在<strong>CPU per IO 下降</strong>，而不只是 IOPS 上升。</p>
</div>

<div class="note-slide">
<h4>三个容易踩的坑</h4>
<ol>
<li><strong>忘了注册缓冲区</strong>：每次 IO 都做页面锁定，收益大打折扣。</li>
<li><strong>测了文件系统却没开 O_DIRECT</strong>：page cache 把差异掩盖了。</li>
<li><strong>只看平均值</strong>：尾延迟才是线上体验。</li>
</ol>
</div>

<h2>小结</h2>

<div class="note-slide">
<h4>四句话</h4>
<ol>
<li>NVMe 的硬件能力是“深队列 + 高并发”，软件要能批量喂给它。</li>
<li>io_uring 的本质是<strong>共享内存提交 + 批量完成</strong>，省的是 syscall 和拷贝。</li>
<li>它在高 QD 随机 IO、批量写刷盘、多核网络服务里收益最大。</li>
<li>QD=1、顺序大块、元数据密集的场景，投入产出比很低。</li>
</ol>
</div>

<div class="note-slide">
<blockquote>
<p>下一节：把 io_uring 接进存储引擎，还要处理完成顺序、错误恢复和优雅退出。</p>
</blockquote>
</div>

<h2>练习</h2>

<div class="note-slide">
<ol>
<li>用 fio 扫 QD=1/8/32/128，画出同步、libaio、io_uring 的 IOPS 曲线。</li>
<li>写一个程序，用 io_uring 链式提交“写 4K + fsync”，对比分开提交的吞吐。</li>
<li>注册缓冲区前后，CPU per IO 差多少？设计实验测量。</li>
<li>为什么 SQPOLL 在低频场景反而更慢？</li>
<li>多 ring 绑定不同核，为什么不一定能提高设备总吞吐？</li>
</ol>
</div>

<h2>谢谢</h2>
