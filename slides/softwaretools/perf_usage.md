title: perf 实战：从 stat 到火焰图
+++++

# perf 实战
# 计数、采样、追踪：把“慢”拆开

>> 姚军

---

# 为什么要 perf

----

## 一个“慢”字的三种含义

- CPU 跑得久：指令多、IPC 低、缓存不命中。
- CPU 没跑但请求慢：等锁、等 IO、等调度。
- 偶发卡顿：某条路径偶尔退化，平均值看不见。

--
`perf stat` 回答第一种，`perf sched` 与 off-CPU 回答第二种，<red>采样加火焰图</red>回答第三种。

----

## perf 的三个子系统

| 子系统 | 数据来源 | 典型命令 |
|--------|----------|----------|
| PMU 计数 | 硬件计数器 | `perf stat` |
| 采样 | 计数器溢出中断，记 IP 与栈 | `perf record` |
| 追踪 | tracepoint / kprobe / uprobe | `perf trace`、`perf probe` |

--
采样是<red>抽样</red>：样本够多才有统计意义，样本太少就是猜。这是 perf 的第一条纪律。

----

## 能力边界

- 采样看到的热点是概率结论，1% 以内的差异先别下判断。
- 用户态调用栈靠帧指针或 DWARF；`-O2` 默认省略帧指针，栈会断。
- 内核符号受权限限制，`perf_event_paranoid` 说了算。
- 虚拟机里 PMU 可能被宿主屏蔽，`cycles` 直接不可用。

--
先确认“能测什么”，再问“为什么慢”。

---

# 安装与权限

----

## 安装

```sh
# Debian / Ubuntu：版本必须和内核对得上
sudo apt install linux-tools-common linux-tools-generic
sudo apt install linux-tools-$(uname -r)

# RHEL / CentOS / openEuler
sudo dnf install perf

perf --version
```

--
`perf` 与内核紧耦合：<red>用发行版打包的 perf</red>，不要自己随手编，否则 tracepoint 名字和格式字符串容易对不上。

----

## 四个 sysctl 决定你能看到什么

| 文件（省略 kernel.） | 作用 |
|------|------|
| `perf_event_paranoid` | ≥2 看不到内核，-1 几乎全开 |
| `kptr_restrict` | 内核地址是否可见 |
| `perf_event_max_sample_rate` | 采样频率上限，超限降频 |
| `perf_event_mlock_kb` | 采样缓冲区锁定的内存 |

```sh
sudo sysctl -w kernel.perf_event_paranoid=1
```

----

## 为什么输出里全是 `:u`

```sh
$ perf stat -- make

83723.452481   task-clock:u (msec)   #  1.004 CPUs utilized
229,570,665,834 cycles:u             #  2.742 GHz
313,163,853,778 instructions:u       #  1.36 insn per cycle
2,078,861,393 branch-misses:u        #  2.98% of all branches
```

--
`:u` 表示只统计用户态。看到它就要想到 <red>perf_event_paranoid 拦住了内核</red>，而不是“内核没开销”。

----

## 容器与虚拟机

- 容器：要 `CAP_PERFMON`（或 `--privileged`），看别的进程还要 `--pid=host`。
- 镜像里自带的 perf 常常与宿主内核不匹配，<red>用宿主的 perf 二进制</red>。
- 虚拟机：`perf stat -e cycles true` 报 `<not supported>` 就是 vPMU 没开。
- 云主机：多数只开放用户态计数，内核态采样要额外申请。

---

# 工作流

----

## 先定问题，再定命令

| 你想知道 | 第一条命令 |
|----------|------------|
| 快不快、卡在哪类资源 | `perf stat` |
| 哪个函数吃 CPU | `perf record -F 99 -g` |
| 哪条指令在停等 | `perf annotate` |
| 谁在等锁、等 IO | `perf sched`、off-CPU 火焰图 |
| 是不是伪共享 | `perf c2c` |
| 系统调用开销 | `perf trace` |

----

## 四步法

```
1. stat      定性：IPC、缓存、分支、上下文切换
2. record    定位：热函数、调用栈、火焰图
3. annotate  抠细节：热点指令、停等周期
4. 专项      深挖：锁、调度、内存、syscall
```

--
每一步都要能<red>否掉上一步的结论</red>，否则就只是在猜。

---

# perf stat：先量出来

----

## 最小用法

```sh
perf stat ./app
perf stat -p 1234
perf stat -a -- sleep 5
perf stat -- make -j8
```

- 默认统计八个指标：task-clock、context-switches、cpu-migrations、page-faults、cycles、instructions、branches、branch-misses。
- 程序退出就结束；`-- sleep 5` 是给系统级统计一个时间窗。

----

## 读指标

| 指标 | 读法 |
|------|------|
| task-clock → CPUs utilized | 平均用满几个核 |
| cycles / instructions | 倒数即 IPC，<1 说明在等 |
| cache-misses / cache-references | 缺失率 >10% 查布局 |
| branch-misses | >5% 查分支预测 |
| context-switches | 多则查锁与绑核 |
| page-faults | 多则查分配与大页 |

--
IPC 是<red>第一指标</red>：先看它是 0.3 还是 2.5，决定后面查什么。

----

## 事件语法

```sh
# 多个事件
perf stat -e cache-misses,cache-references ./app

# 只看用户态 / 只看内核态
perf stat -e cycles:u ./app
perf stat -e cycles:k -a -- sleep 1

# 精确采样：p / pp / ppp 越高越精确（Intel PEBS）
perf record -e cycles:ppp ./app

# 分组：组内事件被同时调度，比值才有意义
perf stat -e '{cycles,instructions}' ./app
```

--
`perf list` 看全集，`perf list hw`、`perf list tracepoint` 分类查。

----

## 更多维度

| 开关 | 用途 |
|------|------|
| `-d` / `-dd` / `-ddd` | 依次加入 L1 与 LLC、TLB、预取事件 |
| `-r 5` | 重复 5 次，输出均值与方差 |
| `-I 1000` | 每 1000ms 打印一次增量，看时间序列 |
| `--per-core` / `--per-thread` | 按物理核 / 按线程聚合 |
| `-G cgroup` | 只统计某个容器（需系统级模式） |
| `-M TopdownL1` | 用预定义指标组（Intel） |

```sh
perf stat -d -d -r 5 -I 1000 ./app
```

----

## 把测量存下来

```sh
perf stat record -o stat.data -- ./app
perf stat report -i stat.data
```

--
一次测量、多次解读；<red>把 stat.data 和 perf.data 一起归档</red>，复现时不用重跑业务。

---

# perf top：现场直播

----

## 用法

```sh
perf top                     # 全机
perf top -p 1234             # 指定进程
perf top -g                  # 展开调用链
perf top --sort dso,sym      # 按模块与符号聚合
perf top -e cache-misses     # 换事件：谁在制造缓存缺失
```

- 默认按 `cycles` 采样；界面里按 `?` 看快捷键。
- 适合“先看一眼谁在跑”，不适合拿它下定量结论。

--
现场直播的价值是<red>低成本排除</red>：一眼看到 `memcpy` 占 40%，就不用去查业务逻辑了。

---

# perf record / report：定位热函数

----

## 基本流程

```sh
perf record -F 99 -g -p 1234 -- sleep 30
perf report
```

```sh
# 不指定目标时默认 -a（全机），记得给结束条件
perf record -F 99 -g -- sleep 10

# 指定输出文件，方便前后对比
perf record -o before.data -F 99 -g -- ./app
```

--
`-F 99` 是火焰图实践中验证过的折中：<red>开销可控，样本又够画图</red>。

----

## 频率还是周期

- `-F 99`：按频率采样，每秒 99 次，与主频无关，<red>推荐</red>。
- `-c 100000`：按周期采样，每 10 万个事件采一次，事件多就采得多。
- `-F max`：用内核允许的上限，超限会被限流。
- `--strict-freq`：设不上去就报错，而不是悄悄降级。

--
结论可靠性和样本数直接挂钩：<red>总量不到 100 个样本，就别写进报告</red>。

----

## 调用栈怎么采

| 方式 | 要求 | 适用 |
|------|------|------|
| `fp`（默认） | 保留帧指针 | 自研 C/C++ |
| `dwarf` | 不需帧指针 | 三方库、-O2 |
| `lbr` | Intel 硬件 | 短栈、精确链 |

- `fp` 最省，栈深度受 `kernel.perf_event_max_stack` 限制。
- `dwarf` 要拷贝栈，开销高，必须给栈大小。
- `lbr` 靠硬件记录分支，短栈最准。

```sh
perf record -F 99 --call-graph dwarf,16384 -- ./app
perf record -F 99 --call-graph fp,32 -- ./app
```

--
`dwarf` 一定要给栈大小，<red>16KB 常常不够</red>；`fp` 则要程序真的保留了帧指针。

----

## report 的读法

```sh
perf report --stdio                   # 无 TUI，方便管道处理
perf report --sort dso,sym            # 按模块和符号聚合
perf report --percent-limit 1         # 只看占比 1% 以上
perf report -g graph,0.5,caller       # 调用图，只展开占比 >0.5% 的
```

- **Children**：含被调用者，回答“这条路径总共花了多少”。
- **Self**：只算自己，回答“指令到底花在谁身上”。
- 默认按 Children 排序，<red>想看真正干活的函数要切到 Self</red>。

----

## 对比前后两次采样

```sh
perf record -o before.data -F 99 -g -- ./app-before
perf record -o after.data  -F 99 -g -- ./app-after
perf diff before.data after.data
```

```
# Event 'cycles'
#
# Baseline  Delta Abs  Shared Object   Symbol
# ........  .........  ..............  ..................
#
     2.31%     +1.20%  [.] app         [.] process_batch
    12.04%     -1.87%  [.] app         [.] hash_lookup
```

--
优化有没有效，<red>用 diff 说，不要用感觉说</red>。

---

# perf annotate：看到指令这一层

----

## 用法

```sh
perf annotate -i perf.data -s process_batch --stdio
perf annotate -i perf.data -s process_batch -l
```

输出是<red>反汇编加每行采样占比</red>（示意）：

```
       │  mov    0x18(%rdi),%rax
 32.15 │  test   %rax,%rax
       │  je     1a2f <process_batch+0x4f>
 41.02 │  mov    (%rax),%rdx
       │  add    $0x8,%rax
```

--
加 `-l` 能把源码行对上来，<red>前提是编译时有 -g、系统里有 debuginfo</red>。

----

## 读注释视图的三条线索

1. 热点集中在 **load 指令**：查数据布局、缓存行、指针追逐。
2. 热点集中在 **分支指令**：查可预测性，考虑改无分支写法。
3. 热点集中在 **除法与取模**：换移位或查表。

--
一句“这里慢，是因为这条指令在等内存”，比十句“这里好像有点慢”有用。

---

# 火焰图

----

## 三步生成

```sh
# 1. 采样
perf record -F 99 -g -p 1234 -- sleep 30

# 2. 折叠栈
perf script > out.perf
git clone --depth 1 https://github.com/brendangregg/FlameGraph
./FlameGraph/stackcollapse-perf.pl out.perf > out.folded

# 3. 画图
./FlameGraph/flamegraph.pl --title "cpu profile" out.folded > cpu.svg
```

----

## 怎么读

- **宽度**是采样占比，和颜色无关。
- **上下**是调用方向，下面的函数调用上面的。
- **最上层**是叶子，也就是真正在执行的地方。
- 先找<red>最宽的平顶</red>，再顺着宽度往下追是谁调用的。

--
颜色只用于区分栈帧，<red>不要用颜色判断热点</red>。

----

## 常见变体

```sh
# off-CPU：统计“没在跑”的时间花在哪
perf record -e sched:sched_switch -a -g -- sleep 10

# 冰柱图：把调用方向翻过来看
./FlameGraph/flamegraph.pl --inverted out.folded > icicle.svg
```

--
on-CPU 图回答“CPU 花在哪”，off-CPU 图回答“线程在哪睡着”，<red>两个都要看</red>。

---

# 专项：调度与 off-CPU

----

## off-CPU 采样

```sh
# sched_stat_* 需要内核统计开关
sudo sysctl -w kernel.sched_schedstats=1

perf record -e sched:sched_switch -e sched:sched_stat_sleep \
            -a -g -- sleep 10
perf script
```

--
只采 `sched_switch` 也能画，但时间权重得自己算；<red>带上 `sched_stat_sleep` 才有睡眠时长</red>。

----

## perf sched：谁在等 CPU

```sh
perf sched record -- sleep 1
perf sched latency
```

```
Task                  | Runtime ms | Count | Avg delay ms  | Max delay ms
-----------------------------------------------------------------------
app:147736            |   2.804 ms |    66 | avg: 0.524 ms | max: 1.069 ms
kworker/1:2-xfs:4649  |   0.012 ms |     1 | avg: 0.008 ms | max: 0.008 ms
```

- Runtime：真正在 CPU 上跑的时间。
- Count 与 delay：就绪但排队等 CPU 的次数与时长。

--
`perf sched timehist` 看逐次调度事件，`perf sched map` 看每个核在跑谁。

---

# 专项：锁、内存、伪共享

----

## 锁竞争

```sh
perf lock record -a -- sleep 5
perf lock report
```

- 依赖内核的 lock 事件（`lock:lock_acquire` 等），不是所有内核都开着。
- 报告给出<red>等待时间最长的锁</red>和调用栈。

----

## 内存访问层次

```sh
perf mem record -t load -a -- sleep 5
perf mem report --sort=mem,sym
```

- 告诉你 load 命中了 L1、LLC 还是 DRAM。
- 需要硬件支持采样内存地址（如 Intel 的 `mem-loads`）。

--
`perf mem` 和 `perf c2c` 都依赖<red>精确事件（PEBS / IBS / SPE）</red>，不是每个平台都有。

----

## 伪共享：perf c2c

```sh
perf c2c record -a -- sleep 5
perf c2c report --stdio
```

- 原理：统计 <red>HITM（Hit Modified）</red>——一个核改了别的核正在用的缓存行。
- Intel 默认采 `mem-loads,ldlat=30/P` 与 `mem-stores/P`；Arm64 用 SPE；<red>AMD Zen3 不支持</red>。
- 报告按缓存行聚合，直接给出冲突地址、函数和线程。

--
两个线程各写各的变量却慢了三倍，<red>先查它们是不是同一行 64 字节</red>。

---

# 专项：系统调用与动态探针

----

## perf trace：不一定非要 strace

```sh
perf trace -p 1234
perf trace -s -p 1234 -- sleep 5       # 汇总模式
perf trace -e openat,read -p 1234
```

- 基于 tracepoint，对目标进程的干扰通常小于 strace。
- `-s` 给出每个系统调用的次数与耗时分布。

----

## perf probe：不给代码加打印

```sh
# 内核函数（kprobe）
sudo perf probe 'do_sys_open'

# 用户态函数与偏移（uprobe）
sudo perf probe -x ./app 'process_batch'
sudo perf probe -x ./app 'main+12'

# 查看与删除
sudo perf probe -l
sudo perf probe -d 'do_sys_open'
```

```sh
sudo perf record -e probe_app:process_batch -a -- sleep 5
```

--
前提：<red>目标文件里这个符号还在</red>。被 strip 过的二进制，uprobe 就没得挂。

---

# 数据管理与符号

----

## 采样文件

| 命令 | 作用 |
|------|------|
| `perf record -o x.data` | 指定输出文件 |
| `perf report -i x.data` | 读取指定文件 |
| `perf buildid-list -i x.data` | 列出用到的模块与 build-id |
| `perf archive` | 打包数据与依赖模块 |
| `perf script -F comm,pid,ip,sym` | 导出文本，自行分析 |

--
换台机器分析时，<red>用 `perf archive` 把模块一起带走</red>，否则一半符号是 `<unknown>`。

----

## 符号缺失排查

| 现象 | 原因 | 处理 |
|------|------|------|
| `[unknown]` | 二进制被 strip | 装 `-dbg` / `-debuginfo` |
| 只有地址 | 缺 vmlinux | 装 `kernel-debuginfo` 或 `--vmlinux` |
| 栈断在半路 | 缺帧指针或栈太小 | `--call-graph dwarf,16384` |
| 全是 `kallsyms` | 权限不足 | 降低 `perf_event_paranoid` |
| 看不到静态函数 | 符号被内联 | 用 `-g3` 编译，或看上一层 |

---

# 常见坑

----

## 六个高频错误

1. 程序跑太快，`perf record ./app` 只采到几十个样本。
2. `-O2` 编译却用默认 `fp` 采栈，火焰图全是断掉的平顶。
3. 采样频率拉到 10 kHz，丢样本还被内核限流。
4. 容器里用镜像自带的 perf，内核版本不匹配。
5. 只看 on-CPU，CPU 利用率低的问题永远找不到。
6. 用平均值下结论，<red>p99 的问题要用 `-I` 看时间序列</red>。

----

## 什么时候 perf 帮不上

- 需要精确到每条指令的周期归因：用 VTune 或硬件特定工具。
- GPU 与加速器上的瓶颈：perf 看不到。
- 分布式链路的延迟：单机视角不够，需要链路追踪。
- 内核太老、缺 tracepoint：只能升内核或换工具。

--
选工具本身也是判断力的一部分。

---

# 小结

----

## 五句话

1. `perf stat` 先定性：IPC 小于 1 的在等，大于 2 的还在算。
2. `perf record -F 99 -g` 是标配；采不到栈，先怀疑帧指针。
3. 火焰图看<red>宽度</red>不看颜色，平顶就是答案。
4. CPU 用不满的问题，去 off-CPU、`perf sched`、`perf lock` 里找。
5. 结论要能被 `perf diff` 复现，否则只是印象。

--

> 下一步：把 perf 接进持续压测，用 `perf diff` 守住每一次发布。

---

# 练习

1. 用 `perf stat -d -r 5` 分别测快排与 `std::sort`，比较 IPC 与缓存缺失率。
2. 写一个 8 线程累加同一数组的 demo，用 `perf c2c` 找出伪共享地址。
3. 同一程序分别用 `--call-graph fp` 和 `dwarf,16384` 采样，解释火焰图差异。
4. 用 `perf sched latency` 找一次容器内的调度延迟抖动，定位到具体线程。
5. 用 `perf probe` 在 `malloc` 上挂 uprobe，统计分配次数。
6. 用 `perf diff` 对比优化前后，量化下降幅度。

---

# 谢谢
