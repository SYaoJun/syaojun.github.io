title: VTune 火焰图：从「改不了的热点」到可执行结论
+++++

# VTune Profiler 实战
# 用火焰图看穿被遮蔽的热点

>> 姚军

---

# 工具没有骗你，是默认视图骗了你

----

## 一个真实的分析结果

Intel 官方 cookbook 里的 C++ 样例，Hotspots 分析跑完，
Top Hotspots 长这样：

| 排名 | 函数 | CPU Time 占比 |
|------|------|---------------|
| 1 | `std::vector` 模板 | 46.4% |
| 2 | `boost::algorithm::detail::token_finderF` 模板 | 23.7% |
| 3 | `main` | 14.9% |
| 4 | `boost::algorithm::split_iterator` 模板 | 8.4% |

--

四个里有三个是库模板，第四个是 main。

<red>这个列表告诉你「谁在花时间」，却完全没告诉你「该改哪里」。</red>

----

## 换一个视图，答案就变了

同一份数据，火焰图给出的是一条完整路径：

```
splitByWordsBoost  ->  boost::algorithm::split  ->  token_finderF  ->  std::vector
      13.992 s (81.7% CPU Time) 全部挂在这条链上
```

- 归因清楚了：`splitByWordsBoost` 及其子调用吃了 81.7%。
- 结论可执行了：函数是我们自己写的，可以改。
- 迭代有基线了：下一轮就对着 13.992 s 比。

--

<red>这就是这篇文章要讲的全部：如何让 profiling 结果变成可执行的结论。</red>

----

## 官方的四轮迭代收益

同一个程序，只换 split 实现，其他不动：

| 轮次 | 实现 | Elapsed | split 函数 CPU Time |
|------|------|---------|---------------------|
| 1 | `boost::split` | 17.328 s | 13.992 s（81.7%） |
| 2 | `std::string::find` + `substr` | 12.016 s | 8.702 s（73.6%） |
| 3 | `std::string_view` | 6.421 s | 3.618 s（57.6%） |
| 4 | `string_view` + `reserve` | 4.252 s | 1.484 s（35.8%） |

**总收益：17.3 s → 4.25 s，快 4 倍。**

数字来自 Intel VTune Cookbook 2025.4 的 `flame-graph-cpp` 配方（原始采集环境：Xeon E5-2695 v3 / Windows Server 2016 / VTune 2021.9）。

---

# 先搞清楚 VTune 是什么

----

## 它在工具链里的位置

| 工具 | 数据来源 | 强项 | 弱项 |
|------|----------|------|------|
| `gprof` | 编译插桩 | 调用次数精确 | 插桩开销大，内联后失真 |
| `perf` | PMU + 采样 | 零安装、脚本化、内核态 | 指标要自己查 SDM，图形化弱 |
| `valgrind --tool=callgrind` | 二进制翻译 | 指令级精确 | 慢 20~50 倍，不能测真实时序 |
| **VTune** | 采样（PMU / 定时器） | 微架构归因、源码关联、跨平台 GUI | 装驱动要 root，结果文件大 |

--

<red>VTune 不可替代的地方：它把「CPU 为什么停下」拆成了硬件计数器级别的原因。</red>

----

## 四类分析类型，对应四个问题

| 分析类型 | 回答的问题 | 命令 |
|----------|-----------|------|
| **Hotspots** | 时间花在哪个函数 | `-collect hotspots` |
| **Microarchitecture Exploration** | 流水线卡在哪一级 | `-collect uarch-exploration` |
| **Memory Access** | 访存瓶颈在 L1/L2/L3/DRAM 哪层 | `-collect memory-access` |
| **Threading** | 锁、同步、线程迁移的代价 | `-collect threading` |

--

分析顺序几乎是固定的：

1. Hotspots 找「谁」。
2. Microarchitecture 找「为什么慢」。
3. Memory Access 找「数据从哪来、为什么慢」。
4. Threading 找「并发到底并发了没有」。

<red>跳步是最常见的浪费：还没定位函数就去分析缓存命中率。</red>

----

## 三种驱动方式

```bash
# 1. GUI：图形化，适合探索
vtune-gui

# 2. CLI：可复现，适合写进脚本 / CI
vtune -collect hotspots -result-dir r001hs -- ./app

# 3. attach：进程已经在跑了
vtune -collect hotspots -target-pid 12345 -duration 30
```

--

做内容、做调优、写文章，<red>一律用 CLI</red>：

- 命令能贴进文章，读者能复现。
- 结果目录能归档，半年后能拿出来对比。
- 参数即文档，不会出现「我当时点了哪个按钮」。

---

# 动手前的三道关

----

## 关一：编译选项

```bash
g++ -O2 -g -fno-omit-frame-pointer -std=c++17 split.cpp -o split -pthread
```

- `-g`：没有调试信息，VTune 只能给你 `??` 和一堆十六进制地址。
- `-O2`：**不要用 `-O0`**。不优化的代码跑出来的热点，和线上代码的热点毫无关系。
- `-fno-omit-frame-pointer`：让栈回溯便宜且可靠。
- `-O3` 可以用，但要预期到内联：小函数会从栈上消失。

--

<red>最危险的做法：在 -O0 下调优，然后发版用 -O2。</red>

两个版本的瓶颈根本不是一个东西。

----

## 关二：权限（Linux 上 90% 的失败卡在这）

硬件事件采样需要读 PMU，需要下面任意一条：

```bash
# 方案 A：装 Intel 采样驱动（推荐，一次到位）
cd /path/to/vtune/sepdk/src && sudo ./insmod-sep -r -g $USER

# 方案 B：放开 perf 事件权限（临时）
sudo sysctl -w kernel.perf_event_paranoid=1

# 方案 C：容器里跑
docker run --cap-add=SYS_ADMIN --cap-add=SYS_PTRACE \
           -v /sys:/sys:ro -v /proc:/proc:ro ...
```

--

排查口诀：

- 报 `Cannot enable Event-Based Sampling` → 驱动没装，或 PMU 被虚拟机屏蔽。
- 报 `Cannot Load Data File` → 结果目录权限 / 磁盘满。
- 只有函数名没有行号 → 缺 `-g`，或者二进制被 strip 了。

----

## 关三：符号

```bash
# 确认你的二进制里还有没有调试信息
file ./split                 # 看是否 "not stripped"
readelf -S ./split | grep debug

# 发行版常把符号拆出去，需要告诉 VTune 去哪找
vtune -collect hotspots -search-dir /usr/lib/debug:/path/to/split.debug.dSYM ...
```

--

- `.debug` 文件可以单独归档，线上二进制照样能 strip。
- 用 `objcopy --only-keep-debug app app.debug` + `objcopy --strip-debug app` 分离。
- 没有源码也没关系：`-source-search-dir` 指向源码根目录即可。

---

# 把 cookbook 复现一遍

----

## 样例：1 亿个单词，四种切分方式

```cpp
#include <vector>
#include <string>
#include <string_view>
#include <sstream>
#include <chrono>
#include <thread>
#include <iostream>

using namespace std::chrono;

void generateRandomText(std::string& text, size_t words, size_t symbolsInWord) {
    text.reserve(words * (symbolsInWord + 1));
    for (size_t i = 0; i < words; i++) {
        for (size_t j = 0; j < symbolsInWord; j++)
            text += 'a' + i % 26;
        text += ' ';
    }
}
```

1 亿词 × 10 字符 ≈ 1.1 GB 文本，单线程切分。

----

## 四个实现

```cpp
// 1: stringstream，最"自然"的写法
void split_ss(const std::string& t, std::vector<std::string>& out) {
    std::istringstream iss(t);
    std::string w;
    while (iss >> w) out.push_back(w);
}

// 2: find + substr，手动扫描
void split_str(const std::string& t, std::vector<std::string>& out) {
    size_t start = 0, end = 0;
    while ((start = t.find_first_not_of(' ', end)) != std::string::npos) {
        end = t.find(' ', start);
        out.push_back(t.substr(start, end - start));   // 拷贝
    }
}

// 3: string_view，只存指针 + 长度，不拷贝
void split_sv(const std::string& t, std::vector<std::string_view>& out) {
    std::string_view v(t);
    size_t start = 0, end = 0;
    while ((start = v.find_first_not_of(' ', end)) != std::string_view::npos) {
        end = v.find(' ', start);
        out.emplace_back(v.substr(start, end - start));
    }
}

// 4: 同 3，但出参 vector 先 reserve
```

--

说明：cookbook 用的是 `boost::split`，这里换成 `std::istringstream`，
观测现象一致，但省掉你装 Boost 的 20 分钟。

----

## 采集：一行命令

```bash
for mode in 1 2 3 4; do
  vtune -collect hotspots \
        -result-dir r00${mode}hs \
        -knob sampling-mode=hw \
        -knob enable-stack-collection=true \
        -- ./split ${mode}
done
```

- `-knob sampling-mode=hw`：用 PMU 采样，精度 1 ms 级。
- 不加则走 user-mode 定时器采样（不需要驱动，精度差，但能看栈）。
- `--` 之后全部属于被测程序，<red>少这个符号，参数会被 VTune 吃掉</red>。

--

跑完四份结果，用 GUI 打开任一份对比：

```bash
vtune-gui r001hs
```

---

# 第 1 轮：Top Hotspots 撒了谎

----

## 结果长这样

| 函数 | CPU Time |
|------|----------|
| `std::vector<std::string>::_M_realloc_insert` | 46.4% |
| `std::istream::sentry` / `operator>>` 模板 | 23.7% |
| `main` | 14.9% |
| `std::string` 构造 / 拷贝 | 8.4% |

`split_ss` 一个都没进榜。

--

为什么？

- 它在栈的第 3~4 层，Top Hotspots 只看 <red>self time</red>，也就是「函数自己花的 CPU 时间」。
- 真正的开销发生在它调用的 STL 模板里，所以计到了子函数头上。
- 模板函数展开后名字超长，GUI 里被截断，更加认不出来。

----

## 换一个问法：不是「谁最热」，而是「哪条路径最热」

Bottom-up 视图可以看，但要点开 3~4 层才找得到 `split_ss`。

火焰图直接给答案：

```
|  std::vector  |  string ctor  |  istream  |
+-------------------------------------------+
|  split_ss                                 |  <- 一横条，宽 81.7%
+-------------------------------------------+
|  std::thread 启动的 service 线程           |
+-------------------------------------------+
|  main                                     |
+-------------------------------------------+
```

<red>一眼看到「整条链」而不是「最上层那个框」。</red>

---

# 火焰图怎么读

----

## 四条规则，读错一条全盘皆输

1. **宽度 = CPU Time，含所有子调用**。
   宽框不一定是瓶颈，可能是「它底下有个大坑」。
2. **水平轴不是时间轴**。是按字母序排列的，方便比较，不代表先后。
3. **垂直轴是调用深度**，从下往上：下面是调用者，上面是被调用者。
4. **从下往上、先看宽的**。窄尖塔是细节，宽平台才是钱。

--

<red>「火焰图看不出时间顺序」—— 这是 80% 的人第一次读错的地方。</red>

----

## 与 Timeline 联动

VTune 的火焰图不是孤立的：

- 顶部 **Timeline** 面板显示线程活动轨迹。
- **Filter By Thread** 下拉框能只保留一个线程。
- 框选 Timeline 上的一段时间，火焰图会跟着只统计这段。

--

样例程序开了两个线程：`main` 和 `service`。
真正干活的是 service，所以：

**Filter By Thread → 选中 service 线程 → 火焰图干净得像换了张图。**

<red>多线程程序不按线程过滤，火焰图基本没有可读性。</red>

----

## 双击下钻到源码和汇编

选中火焰图上任意一帧后：

- 右侧 **Call Stacks** 面板列出经过这个函数的所有完整栈。
- 双击栈里的帧 → 跳到 **Source / Assembly** 视图。
- 源码行按耗时着色，热行直接标红。
- 汇编视图能精确到指令，看到是哪条 `mov` 在等内存。

--

这一步是从「函数级」走到「指令级」的桥。

<red>很多微架构问题只有看到具体指令才解释得通。</red>

---

# 第 2~4 轮：把归因变成行动

----

## 第 2 轮：`find + substr`

采集结果：

```
split_str 及其子调用：8.702 s（73.6% CPU Time）
Elapsed：12.016 s
```

火焰图上的路径变了：

```
|  _M_realloc_insert  |  std::string::string(const char*)  |
+----------------------------------------------------------+
|  split_str                                               |  <- 73.6%
+----------------------------------------------------------+
```

--

问题清楚了：**不是查找慢，是每个词都新建一个 `std::string`**。

1.1 亿个词，就是 1.1 亿次堆分配 + 1.1 亿次 memcpy。

<red>热点在 vector 上，病因在「要不要拷贝」上。</red>

----

## 第 3 轮：`string_view`，消灭拷贝

```
split_sv 及其子调用：3.618 s（57.6% CPU Time）
Elapsed：6.421 s
```

火焰图顶部的高台塌了：

```
|  _M_realloc_insert  |     <- 仍在，还是宽
+---------------------+
|  split_sv           |     <- 57.6%
+---------------------+
```

--

`string_view` 只存指针和长度，`substr` 不再分配。

剩下的宽框只剩一个：<red>vector 扩容</red>。

因果链走到了倒数第二环。

----

## 第 4 轮：`reserve`，消灭扩容

```
split_sv + reserve：1.484 s（35.8% CPU Time）
Elapsed：4.252 s
```

Top Hotspots 里再没有任何 STL 模板函数。

火焰图最宽的路径变成了 `main`（生成文本那一段）。

--

到这一步就该停：

- 优化收益开始小于复杂度成本。
- 剩下的热点是「生成随机文本」，属于测试脚手架。
- <red>知道什么时候停，比知道怎么优化更重要。</red>

----

## 四轮的归因链

| 轮次 | 火焰图上一眼看到 | 结论 | 动作 |
|------|------------------|------|------|
| 1 | 三层库模板压在我们函数上 | 归因被遮蔽 | 换实现 |
| 2 | vector 扩容 + string 构造最宽 | 每词一次分配 | 消除拷贝 |
| 3 | 只剩 vector 扩容 | 扩容是最后一环 | 预分配 |
| 4 | 最宽的是 main | 收益见顶 | 停 |

--

<red>每一步的「动作」都由上一张图的「最宽框」直接决定。</red>

这就是火焰图真正的价值：不是画得好看，是每次都能推出下一步。

---

# 从 Hotspots 走到微架构

----

## Hotspots 只回答「谁」，不回答「为什么」

同一个函数，可能因为完全不同的原因慢：

| 现象 | 硬件层面的原因 | 用什么查 |
|------|----------------|----------|
| 函数 40% CPU | 后端卡在 L3 未命中 | `uarch-exploration` |
| 函数 40% CPU | 分支预测失败 30% | `uarch-exploration` |
| 函数 40% CPU | 端口冲突，除法器打满 | `uarch-exploration` |
| 函数 40% CPU | 跨 NUMA 节点读内存 | `memory-access` |
| 函数 40% CPU | 自旋锁空转 | `threading` |

--

<red>同样的 40%，五种完全不同的修法。</red>

----

## Top-down：把「卡住」拆成四份

```
CPU 流水线槽位（100%）
├── Retiring              正常退休，真的在干活
├── Bad Speculation       白干：分支猜错、机器清空
├── Frontend Bound        前端喂不饱：取指、解码
└── Backend Bound         后端等资源
    ├── Core Bound        端口/执行单元不够
    └── Memory Bound
        ├── L1 / L2 Bound
        ├── L3 Bound
        └── DRAM Bound
```

--

用法极简：**看哪一项超过 10%，就从那里往下钻**。

不到 10% 的项，改它的收益上限也就 10%。

----

## 关键指标

| 指标 | 含义 | 健康值（经验） |
|------|------|----------------|
| IPC | 每周期退休指令数 | > 1.0 算流畅，< 0.5 有明显停顿 |
| CPI | 每指令周期数，IPC 的倒数 | 与 IPC 互为倒数 |
| Branch Mispredict Rate | 分支猜错比例 | < 1% 良好，> 5% 值得改 |
| LLC MPKI | 每千条指令的三级缓存缺失 | > 10 说明访存是主因 |
| Memory Bandwidth | 实际 DRAM 带宽 / 峰值 | 接近 80% 就是带宽墙 |

--

<red>这些数字，只靠读代码永远得不到。</red>

必须让 CPU 自己告诉你。

----

## 一个典型场景：memcpy 占了 60%，但你改不了它

火焰图告诉你 `memcpy` 最宽。然后呢？

`-collect memory-access` 之后能看到：

- 这次拷贝跨越了 NUMA 节点（本地访问 vs 远程访问比例）。
- 数据量超过了 LLC，全是 DRAM Bound。
- 每 4K 页一次 TLB miss（大页没开）。

--

**修法不在 `memcpy` 里，在调用它的地方：**

- 换 `numa_alloc_onnode` 把数据放在本地节点。
- 提前做预取 / 换数据结构减少搬运。
- 开透明大页，或者用 `mmap(MAP_HUGETLB)`。

<red>微架构视图能把你从「优化不了库函数」的死胡同里捞出来。</red>

----

## Threading：并发到底并发了没有

`-collect threading` 直接给出：

- **Elapsed Time vs CPU Time**：比值接近 1 说明只有一个核在干活。
- **Spin Time / Wait Time**：线程到底是在自旋还是在睡。
- **线程迁移次数**：在 NUMA 机器上，迁移一次就意味着缓存全丢。
- **锁竞争热力图**：哪个 mutex 的所有者在拖后腿。

--

最常见的发现：

> 代码里写了 16 个线程，实际只有 1.3 个核在跑。

----

## Linux 上 VTune 的边界

| 情况 | 能不能用 |
|------|----------|
| 裸机 Intel Linux | 完整功能 |
| 裸机 AMD Linux | 采样能用，Intel 专属微架构指标不可用 |
| 虚拟机 / 云主机 | 需要宿主机透传 vPMU，多数公有云默认关闭 |
| Docker 容器 | 需 `--cap-add SYS_ADMIN` 且挂载 `/sys` `/proc` |
| Apple Silicon / macOS | <red>不支持</red>，VTune 只出 Linux / Windows 版本 |

--

Mac 上的替代：远程到 Linux 机器，`vtune -target-system=ssh:user@host` 采集，本地 GUI 看结果。

---

# CLI：让 profiling 可复现

----

## 采集 + 出报告，两条命令

```bash
# 采集
vtune -collect hotspots -result-dir r001hs -- ./split 3

# 出文本报告（可直接贴进文章）
vtune -report hotspots -result-dir r001hs \
      -group-by=function \
      -column="CPU Time:Self,CPU Time:Total,Module" \
      -format=text
```

--

导出成网页：

```bash
vtune -report hotspots -r r001hs -format=html -report-output=r001hs.html
```

<red>文本报告 + 采集命令 = 一个别人能完整复现的实验。</red>

----

## 塞进 CI 的几个开关

```bash
vtune -collect hotspots \
      -result-dir r001hs \
      -quiet \                        # 不打进度条
      -data-limit=2000 \              # 结果上限 2 GB，防止撑爆磁盘
      -duration=60 \                  # 最多采 60 秒
      -return-app-exitcode \          # 把被测程序的退出码透传出来
      -- ./bench --iterations=100
```

--

- `-return-app-exitcode` 是 CI 的关键：程序崩了，流水线要红。
- `-duration` 防长跑任务把 runner 卡死。
- `-result-dir` 用 commit hash 命名，方便回溯。

----

## 从 GUI 反查 CLI

VTune 有个很实用的功能：GUI 里配好一次分析后，
可以在结果窗口一键生成 <red>等价的命令行</red>。

用途：

- 先在图形界面摸索参数，再固化成脚本文档。
- 复现别人文章里的分析时，直接抄命令，不猜按钮。

--

<red>会 GUI 的人做一次分析；会 CLI 的人做一百次。</red>

---

# 五个一定会踩的坑

----

## 坑 1：把火焰图当时间轴读

- 水平方向是按字母序排的，**不表示先后**。
- 想看时间顺序，去看 **Timeline** 面板。
- 火焰图回答的是「谁调用了谁、各花多少」，不是「什么时候发生了什么」。

<red>想要时间维度的火焰图，那叫 flame chart，不是 flame graph。</red>

----

## 坑 2：`-O3` + 内联后帧全没了

- 小函数被内联进调用者，火焰图上直接消失。
- 看起来像「调用者自己很慢」，实际是被内联的孩子在慢。

--

解法：

```bash
# 保留内联帧（VTune 支持从 DWARF 里还原被内联的调用）
vtune -collect hotspots -knob enable-stack-collection=true \
      -knob sampling-mode=hw -- ./app

vtune -report hotspots -r r001hs -inline-mode=ext
```

`-inline-mode=ext` 会把所有内联帧展开显示。

<red>调优时用 -O2 + 开内联帧，比用 -O0 准得多，也比 -O3 好看得多。</red>

----

## 坑 3：容器 / 云主机里采不到硬件事件

现象：只有函数名，没有微架构指标；或者直接报 `Cannot enable Event-Based Sampling`。

原因：vPMU 没透传，或者容器缺 capability。

--

- 公有云：查实例规格是否支持 PMU（多数通用型不支持，部分计算型支持）。
- KVM：需要 `<cpu mode='host-passthrough'/>` 才会暴露 PMU。
- 容器：`--cap-add=SYS_ADMIN --cap-add=SYS_PTRACE` 并只读挂载 `/sys`、`/proc`。

<red>降级方案：用 user-mode sampling（不加 -knob sampling-mode=hw），至少能拿到火焰图和调用栈。</red>

----

## 坑 4：进程太短，采不到几个样本

4 秒的程序，10 ms 采样间隔 = 400 个样本，噪声极大。

--

三种解法：

- 调小间隔：`-knob sampling-interval=1`（1 ms，样本量 10 倍）。
- 循环跑：`-- ./bench --repeat=100`，把被测代码放大。
- 用 `-duration` 明确截止，别让它采到程序退出前那一刻。

<red>样本少于 1000，任何占比差异都不要当真。</red>

----

## 坑 5：拿 VTune 去做它不擅长的事

- 想测**分配器行为**：用 `heaptrack` / `massif`，VTune 不是干这个的。
- 想测**系统调用次数**：用 `strace -c`。
- 想测**锁的持有时间分布**：`-collect threading` 可以，但 `perf lock` 更直接。
- 想看**跨进程的调用关系**：`perf` + 分布式追踪。

--

<red>VTune 的主场是「单进程、CPU 侧、需要硬件计数器解释」的场景。</red>

超出这个范围，换工具比调参数快。

---

# 小结

----

## 五句话

1. **Top Hotspots 只看 self time，会把热点算到库函数头上。**
2. **火焰图的宽度是 CPU Time（含子调用），水平轴不是时间。**
3. **按线程过滤 + 双击下钻源码，是从「函数」走到「指令」的两步。**
4. **Hotspots 回答「谁」，uarch-exploration 回答「为什么」。**
5. **CLI 采集 + 文本报告，才是一个别人能复现的实验。**

--

<red>工具本身不难，难的是知道默认视图在什么情况下会骗你。</red>

----

## 一张决策图

```
程序慢
 ├─ 不知道慢在哪         -> -collect hotspots，看火焰图
 ├─ 知道函数但改不动     -> -collect memory-access，看数据从哪来
 ├─ 怀疑流水线卡顿       -> -collect uarch-exploration，看 Top-down
 ├─ 多线程没提速         -> -collect threading，看 Elapsed/CPU 比值
 └─ 想长期监控趋势       -> CLI + -report，进 CI
```

--

<red>先定位，再解释，最后才优化。顺序反了就是在猜。</red>

---

# 练习

----

## 动手

1. 用上面的样例代码，四轮全部跑一遍，验证官方那组数字的趋势（绝对值会不同）。
2. 把 `-O2` 改成 `-O3`，观察火焰图上哪些帧消失了，再用 `-inline-mode=ext` 找回来。
3. 加一个 `std::mutex` 保护的累加，用 `-collect threading` 看锁竞争。

## 思考

4. 为什么 `string_view` 版本仍然有 35.8% 的 CPU 时间？
5. 如果你的机器在云上采不到硬件事件，你能得出哪些结论、不能得出哪些结论？

----

## 参考资料

- Intel VTune Cookbook 2025.4 · *Improving Hotspot Observability in a C++ Application Using Flame Graphs*
- Intel VTune Cookbook 2025.4 · *Top-down Microarchitecture Analysis Method*
- Brendan Gregg, *Flame Graphs*（火焰图原始论文与方法）
- Intel VTune User Guide · *Window: Flame Graph* / *Hotspots Analysis*

--

<red>下一期：把 VTune 挂到 PostgreSQL 上，看缓冲池淘汰的真实指令级行为。</red>
