title: Bazel 从入门到实战：BUILD、bzlmod 与缓存
+++++

# Bazel 从入门到实战
# 从 BUILD 文件到远程缓存

>> 姚军

---

# 现场：构建为什么让人头疼

----

## 一个所有 C++ 团队都见过的下午

改了一个头文件里的常量，敲下 make，然后：

- 20 分钟，全量重编。
- CI 上又从零编译一遍。
- 本地能过，CI 报错，原因是依赖版本不一样。

--
三次浪费指向同一件事：<red>构建系统不知道“什么变了”</red>。

----

## 三类根因

| 症状 | 根因 | 谁负责 |
|------|------|--------|
| 改一行等 20 分钟 | 依赖粒度粗，头文件当文件而不是接口 | 构建图 |
| CI 无法复用本地结果 | 产物和环境耦合，不可寻址 | 缓存键 |
| 本地过、CI 挂 | 构建动作读了未声明的环境 | 封闭性 |

--
Make 用时间戳猜变化，CMake 负责生成构建脚本；<red>真正回答“要不要重编”的，一直是人</red>。

----

## Bazel 的三个赌注

1. **声明式依赖图**：每个目标显式列出输入。
2. **内容寻址**：输入内容决定缓存键，与路径、机器无关。
3. **执行沙箱**：动作只能看见声明过的文件和环境。

--
这三条换来的不是“更快”，而是<red>“可信任的增量”</red>。快只是副产品。

----

## 什么时候不该用

- 几十个文件的玩具工程：写 BUILD 比写代码久。
- 依赖链里全是找不到规则的三方库。
- 团队不接受“每个依赖必须显式声明”的纪律。
- 需要在 Windows 上跑复杂自定义工具链（能，但贵）。

--
Bazel 的成本是<red>纪律</red>，收益是<red>规模</red>。规模不够时，收益兑现不了。

---

# 心智模型

----

## 四个名词

| 名词 | 含义 | 例子 |
|------|------|------|
| workspace | 仓库根，含 MODULE.bazel | `~/demo` |
| package | 含 BUILD 文件的目录 | `src/` |
| target | BUILD 里声明的一个目标 | `//src:greet` |
| label | 指向 target 或文件的唯一名 | `//src:greet` |

--
一个目录只要有 BUILD 文件，就是（而且只是）一个包；<red>子目录不会自动归属父包</red>。

----

## 三个阶段

```
loading    读 BUILD / .bzl，展开成 target 图
   ↓
analysis   为每个 target 决定 action（命令 + 输入 + 输出）
   ↓
execution  执行 action，结果按内容哈希缓存
```

--
报错落在哪个阶段，决定了你该改 BUILD、改依赖，还是改代码。

----

## action 是什么

一条 action 的完整定义：

- 命令行（含编译器绝对路径）
- 输入文件（内容摘要）
- 输出文件（路径）
- 显式声明的环境变量

$$\text{ActionKey} = H(\text{command},\ \text{inputs},\ \text{outputs},\ \text{env})$$

--
<red>没有列进 action 的东西，就不会进入缓存键</red>——这是“快”的来源，也是“脏结果”的来源。

----

## 三句话总结这一章

1. BUILD 文件不是脚本，是图的一部分。
2. 依赖写全，Bazel 才敢并行、才敢复用。
3. 缓存的可信边界，等于声明的边界。

---

# 最小工程

----

## 安装

```sh
# 推荐 bazelisk：按 .bazelversion 自动切换版本
brew install bazelisk
bazel --version     # 本文示例实测于 9.1.0
```

--
务必提交 `.bazelversion`：<red>版本差异会改变语义</red>，Bazel 9 就直接删掉了 WORKSPACE。

----

## 三个文件跑起来

```
demo/
├── MODULE.bazel
├── BUILD.bazel
└── main.cc
```

```python
# MODULE.bazel：声明模块与依赖
module(name = "demo", version = "0.1.0")

bazel_dep(name = "rules_cc", version = "0.2.8")
```

----

## BUILD.bazel

```python
load("@rules_cc//cc:cc_binary.bzl", "cc_binary")

cc_binary(
    name = "hello",
    srcs = ["main.cc"],
)
```

```sh
bazel run //:hello
```

--
`//:hello` 指根包里的 `hello`；`//` 永远是仓库根，不是文件系统根。

----

## Bazel 9 的硬要求

在 Bazel 9 上直接写 `cc_binary` 而不 load，会得到：

```
Error in fail:
  This rule has been removed from Bazel.
  Please add a `load()` statement for it.
```

--
`cc_*` 已经整体迁到 `rules_cc`。旧写法 `load("@rules_cc//cc:defs.bzl", ...)` 还能用，新代码建议<red>一规则一文件</red>。

----

## 产物在哪

```sh
bazel-bin/        # 指向真实输出目录的符号链接
bazel-out/        # 按配置分目录：darwin_arm64-fastbuild / darwin_arm64-opt
bazel-testlogs/   # 每个测试的日志
```

```sh
bazel info output_base    # 真正的输出根，缓存与外部依赖都在这里
```

--
符号链接只是<red>方便</red>，不是契约：脚本里不要依赖它，用 `bazel cquery --output=files`。

----

## 命令速查

| 命令 | 作用 |
|------|------|
| `bazel build //src:app` | 构建单个目标 |
| `bazel build //...` | 构建所有目标 |
| `bazel run //src:app` | 构建并运行 |
| `bazel test //...` | 跑测试 |
| `bazel query 'deps(//src:app)'` | 查依赖图 |
| `bazel mod graph` | 看模块依赖 |
| `bazel clean --expunge` | 清空输出与缓存 |

---

# 包、依赖、可见性

----

## 一个多包工程

```
demo/
├── MODULE.bazel
├── src/BUILD.bazel      # 包 //src
├── src/greet.h
├── src/greet.cc
├── app/BUILD.bazel      # 包 //app
└── app/main.cc
```

```python
# src/BUILD.bazel
load("@rules_cc//cc:cc_library.bzl", "cc_library")

package(default_visibility = ["//visibility:public"])

cc_library(
    name = "greet",
    srcs = ["greet.cc"],
    hdrs = ["greet.h"],
)
```

----

## label 的写法

| 写法 | 含义 |
|------|------|
| `//src:greet` | 包 `src` 里的目标 `greet` |
| `//src` | 等价于 `//src:src` |
| `:greet` | 当前包里的目标 |
| `greet.h` | 当前包里的文件 |
| `@rules_cc//cc:cc_library.bzl` | 外部仓库里的文件 |
| `@//src:greet` | 主仓库的显式写法，等价于 `//src:greet` |

--
`load()` 必须写在 BUILD 文件最前面，<red>在所有规则调用之前</red>。

----

## 可见性默认是私有的

没写 `default_visibility` 时，跨包引用会失败：

```
target '//src:greet' is not visible from target '//app:main'
Recommendation: modify the visibility declaration ...
```

| 值 | 含义 |
|----|------|
| `//visibility:private` | 默认，仅本包可见 |
| `//visibility:public` | 全仓库可见 |
| `//app:__pkg__` | 只给 app 包 |
| `//app:__subpackages__` | 给 app 及其子包 |

----

## deps 与 implementation_deps

```python
cc_library(
    name = "greet",
    hdrs = ["greet.h"],                        # 对外接口
    implementation_deps = [":greet_impl"],     # 只在实现里用
)
```

- `deps`：会传递，使用者能 include 它的头文件。
- `implementation_deps`：不传递，<red>头文件里的类型不会泄漏给使用者</red>。

--
判断标准：头文件 include 了它，进 `deps`；只有 `.cc` 用，进 `implementation_deps`。

----

## 一个反模式

```python
cc_library(
    name = "everything",
    srcs = glob(["**/*.cc"]),
)
```

三个后果：

- 任何文件变化都会让这个目标重新分析。
- 包边界消失，`//...` 变成“构建整个宇宙”。
- 依赖关系不可见，无法细粒度并行。

--
<red>目录结构就是依赖结构</red>；BUILD 文件是对它的显式确认。

---

# 外部依赖：bzlmod

----

## WORKSPACE 已经是历史

- Bazel 7：bzlmod 默认开启，WORKSPACE 兼容。
- Bazel 8：WORKSPACE 默认关闭。
- Bazel 9：`--enable_workspace` 这个开关都不存在了，残留的 WORKSPACE 被<red>直接忽略</red>。

--
看到老教程里的 `http_archive` + `WORKSPACE`，先确认它对应哪个 Bazel 版本。

----

## MODULE.bazel

```python
module(name = "demo", version = "0.1.0")

bazel_dep(name = "rules_cc", version = "0.2.8")
bazel_dep(name = "googletest", version = "1.17.0")

# 本地联调：把依赖指到隔壁目录
local_path_override(
    module_name = "my_common",
    path = "../my_common",
)
```

```sh
bazel mod graph     # 看版本解析结果
bazel mod tidy      # 按实际使用补/删 bazel_dep
```

----

## 版本是“取最高”，不是“先到先得”

```
WARNING: For repository 'rules_cc', the root module requires
module version rules_cc@0.2.8, but got rules_cc@0.2.17 in the
resolved dependency graph.
```

- 每个 `bazel_dep` 声明的是<red>最低版本要求</red>，最终取所有要求中的最大值。
- 警告不是错误，但说明你写的版本和实际用的不一致。
- `MODULE.bazel.lock` 要提交，团队和 CI 才能解析到同一张图。

----

## 四种 override

| 指令 | 场景 |
|------|------|
| `archive_override` | 用 tarball 覆盖某个模块 |
| `git_override` | 用 git 分支或 commit 覆盖 |
| `single_version_override` | 只改版本，或追加 patches |
| `local_path_override` | 指向本地目录，联调内部库 |

--
override 是<red>临时止血</red>：最终要回到 registry 里的正式版本。

----

## 生态的现实

在 Bazel 9 上引用 googletest 1.17.0，`bazel test` 直接失败：

```
Error in fail:
  This rule has been removed from Bazel.
  Please add a `load()` statement for it.
```

原因：它的 BUILD 里还在用原生 `cc_library`。

--
Bazel 8 → 9 的迁移期，<red>先验证依赖库是否适配</red>，再决定升不升。

---

# 规则进阶：select、genrule、生成代码

----

## genrule：跑一条命令

```python
genrule(
    name = "notice",
    outs = ["notice.txt"],
    cmd = "echo notice-for-$(COMPILATION_MODE) > $@",
)
```

```sh
bazel build //src:notice
cat bazel-bin/src/notice.txt     # notice-for-fastbuild
```

--
`$@` 是输出文件，`$(COMPILATION_MODE)` 是预定义变量；引用输入用 <red>`$(location //x:y)`</red>，不要手写路径。

----

## select：按配置选参数

```python
config_setting(
    name = "opt_build",
    values = {"compilation_mode": "opt"},
)

cc_library(
    name = "greet_flags",
    hdrs = ["greet.h"],
    local_defines = select({
        ":opt_build": ["GREET_FAST=1"],
        "//conditions:default": ["GREET_FAST=0"],
    }),
)
```

--
`//conditions:default` 必须写，否则<red>配置匹配不到时直接分析失败</red>。

----

## 生成的头文件放哪

错误写法：把提供头文件的规则放进 `deps`：

```
gen_version rule '//src:version_hdr' is misplaced here ...
and '//src:version_hdr' does not have mandatory providers: 'CcInfo'
```

正确写法：让它提供文件，再把 label 放进 `hdrs`：

```python
cc_library(
    name = "greet_impl",
    srcs = ["greet.cc"],
    hdrs = [":version_hdr"],     # 生成的文件也算头文件
)
```

--
`deps` 要的是 <red>CcInfo</red>，`hdrs` 要的是<red>文件</red>。两者别混。

---

# 写一个自己的规则

----

## tools/gen_version.bzl

```python
def _impl(ctx):
    out = ctx.actions.declare_file(ctx.attr.header)
    text = '#pragma once\nstatic const char kVersion[] = "{}";\n'
    ctx.actions.write(
        output = out,
        content = text.format(ctx.attr.version),
    )
    return [DefaultInfo(files = depset([out]))]

gen_version = rule(
    implementation = _impl,
    attrs = {
        "header": attr.string(mandatory = True),
        "version": attr.string(mandatory = True),
    },
)
```

----

## 用起来

```python
load("//tools:gen_version.bzl", "gen_version")

gen_version(
    name = "version_hdr",
    header = "version.h",
    version = "1.2.3",
)
```

```sh
bazel build //src:version_hdr
cat bazel-bin/src/version.h
```

```
#pragma once
static const char kVersion[] = "1.2.3";
```

--
规则的价值：<red>版本号成了一个有依赖、可缓存、可查询的 action</red>，而不是 CI 脚本里的一行 sed。

----

## 一个容易踩的坑

`tools/` 里有 `.bzl`，却没有 BUILD 文件：

```
Every .bzl file must have a corresponding package,
but '//tools:gen_version.bzl' does not have one.
```

--
`.bzl` 必须属于某个包。<red>空 BUILD 文件也算 BUILD 文件</red>，建一个就好。

----

## 宏 vs 规则

| | 宏（def） | 规则（rule） |
|---|---|---|
| 执行时机 | loading，展开成多个 target | analysis，生成 action |
| 能做什么 | 拼参数、批量生成 target | 声明输入输出、跑命令、产出 provider |
| 可查询性 | 展开后只剩 target | 有独立 provider，可被依赖 |
| 适合 | 约定（命名、默认参数） | 真正的构建逻辑 |

--
宏只负责展开成 target，<red>不产生 action</red>；真正的构建语义必须落在规则里。

----

## ctx.actions 常用方法

```python
ctx.actions.write(output, content)          # 直接写文件
ctx.actions.run(...)                        # 跑可执行文件
ctx.actions.run_shell(command = "...")      # 跑 shell
ctx.actions.expand_template(...)            # 模板替换
```

--
两条纪律：<red>只声明真正用到的输入</red>，<red>不读宿主机上的东西</red>。否则缓存立刻失真。

---

# 测试

----

## 最小测试

```python
load("@rules_cc//cc:cc_test.bzl", "cc_test")

cc_test(
    name = "greet_test",
    srcs = ["greet_test.cc"],
    deps = [":greet"],
)
```

```sh
bazel test //src:greet_test
```

```
//src:greet_test      PASSED in 0.5s
Executed 1 out of 1 test: 1 test passes.
```

----

## 测试也在沙箱里

- 测试只看得见 `srcs` / `deps` / `data` 里的文件。
- 运行时读的配置、样本必须放进 `data`。
- runfiles 目录是测试的工作目录，不是仓库根。

```python
cc_test(
    name = "greet_test",
    srcs = ["greet_test.cc"],
    data = ["testdata/cases.txt"],
    deps = [":greet"],
)
```

----

## 常用开关

| 开关 | 用途 |
|------|------|
| `--test_output=errors` | 只看失败测试的输出 |
| `--test_filter=Greet.*` | 只跑匹配的用例 |
| `--runs_per_test=10` | 连跑 10 次，查偶发 |
| `--flaky_test_attempts=3` | 失败重试，治不稳定 |
| `--nocache_test_results` | 强制重跑，不读缓存 |

--
测试缓存是个特性：输入没变就不重跑。调试时记得<red>显式关掉</red>。

----

## 接 gtest

```python
# MODULE.bazel
bazel_dep(name = "googletest", version = "1.17.0")

# BUILD.bazel
cc_test(
    name = "greet_test",
    srcs = ["greet_test.cc"],
    deps = [
        ":greet",
        "@googletest//:gtest_main",
    ],
)
```

--
留意上一章的兼容性提醒：<red>先确认规则库适配了当前 Bazel</red>。

---

# 缓存：让快变成常态

----

## 四层复用

| 层 | 位置 | 命中条件 |
|----|------|----------|
| skyframe 内存 | Bazel server 进程 | 图没变 |
| 本地 action cache | `output_base` | 输入摘要没变 |
| 磁盘缓存 | `--disk_cache` | 跨 workspace 复用 |
| 远程缓存 | `--remote_cache` | 跨机器、跨 CI 复用 |

----

## 实测：clean 之后并不用重编

```sh
bazel build //src:app --disk_cache=/tmp/bzl_disk
bazel clean
bazel build //src:app --disk_cache=/tmp/bzl_disk
```

```
INFO: 16 processes: 4 disk cache hit, 12 internal.
```

--
<red>4 个编译动作全部从磁盘缓存取回</red>。这就是 CI 能“不重编”的机制。

----

## .bazelrc

```sh
common --announce_rc

# 本地磁盘缓存：反复 checkout 不再从零编译
build --disk_cache=~/.cache/bazel-disk

# 远程缓存：团队共享
build --remote_cache=grpcs://cache.example.com
build --remote_instance_name=main

# CI 上不要本地磁盘缓存，只信远程
build:ci --disk_cache=
```

```sh
bazel build //... --config=ci
```

----

## 为什么不命中

| 原因 | 例子 | 修法 |
|------|------|------|
| 非确定性输出 | `date`、随机数、UUID | 改成显式输入，或接受永不命中 |
| 绝对路径 | `-I/Users/me/...` | 用 `$(location)` 与相对路径 |
| 读环境变量 | `getenv("HOME")` | 用 `--action_env` 显式声明 |
| 未声明输入 | 从 `/etc` 读配置 | 变成 `data` 依赖 |
| 配置切换 | `-c opt` 与 `-c dbg` | 本来就不该命中 |
| 规则库升级 | `rules_cc` 版本变化 | 锁版本，接受一次失效 |

----

## 怎么定位

```sh
# 看某条 action 的完整命令行、输入、输出
bazel aquery //src:greet_impl

# 对比两次构建的缓存键
bazel aquery --output=textproto //src:greet_impl | grep -i actionkey
```

--
最可靠的办法：<red>同一份代码换台机器、清空缓存，两次 ActionKey 必须一致</red>。

---

# 从 CMake 迁过来

----

## 概念对照

| CMake | Bazel |
|-------|-------|
| `add_library(foo ...)` | `cc_library` |
| `add_executable(app ...)` | `cc_binary` |
| `target_link_libraries(app foo)` | `deps = [":foo"]` |
| `target_include_directories` | `includes` / `strip_include_prefix` |
| `add_custom_command` | `genrule` / 自定义规则 |
| `enable_testing` + `add_test` | `cc_test` |
| `find_package(OpenSSL)` | `bazel_dep` / `http_archive` |

----

## 迁移顺序

1. 先建 `MODULE.bazel`，只加 `rules_cc`。
2. 从<red>叶子库</red>开始：没有内部依赖的最好迁。
3. 每迁完一个包就跑 `bazel build //pkg:all`，别攒到最后。
4. 再迁二进制，最后迁测试。
5. 生成代码放最后：它最容易破坏封闭性。

--
完成标准不是“能编过”，而是<red>新旧产物行为一致</red>。

----

## 三个典型坑

**头文件路径**
旧工程把 `include/` 当 include root，代码里写 `#include "foo/bar.h"`；Bazel 里要 `strip_include_prefix = "include"`。

**三方库没有 BUILD**
要么 `http_archive` + 自己写 BUILD，要么找官方 rules，要么用 pkg_config 类扩展。<red>别把 find_package 的思维带进来</red>。

**顺序耦合**
旧构建里“先生成 b 再编 a”，Bazel 里必须显式建模成依赖，否则并行时随机失败。

---

# 排错手册

----

## 三条查询命令

```sh
bazel query  'deps(//src:app)'      # 依赖图，不看配置
bazel cquery 'deps(//src:app)'      # 带配置的依赖图
bazel aquery '//src:greet_impl'     # 真正要执行的 action
```

```
$ bazel query 'somepath(//src:app, //src:version_hdr)'
//src:app
//src:greet
//src:greet_impl
//src:version_hdr
```

--
`query` 答“谁依赖谁”，`cquery` 答“这个配置下依赖谁”，`aquery` 答“到底跑什么命令”。

----

## 常见报错

| 报错 | 原因 |
|------|------|
| `no such target '//x:y'` | 包内有 BUILD，但没有这个 name |
| `no such package 'x'` | 目录下没有 BUILD 文件 |
| `Every .bzl file must have ... package` | `.bzl` 所在目录缺 BUILD |
| `does not have mandatory providers: 'CcInfo'` | 生成文件放错属性 |
| `'xx.h' file not found` + sandbox | 头文件没进 `deps` / `hdrs` |
| `not visible from target` | 可见性没开 |
| `Cycle in dependency graph` | 目标互相依赖 |

----

## 三个调试开关

```sh
bazel build //src:app --verbose_failures   # 打印完整的失败命令
bazel build //src:app --sandbox_debug      # 保留沙箱目录，进去看现场
bazel build //src:app -s                   # 打印每条 action 的命令
```

--
沙箱报“文件找不到”时，<red>`--sandbox_debug` 比猜快十倍</red>。

----

## 还不行就查 Bazel 自己

```sh
bazel info                  # 输出根、执行根、当前配置
bazel info output_base      # 缓存与外部依赖所在
bazel dump --action_cache   # 缓存里到底有什么
bazel clean --expunge       # 连 server 一起清（谨慎）
```

--
`--expunge` 之后第一次构建非常慢，<red>不要当常规手段</red>。

---

# 小结

----

## 五句话

1. BUILD 是图，不是脚本；依赖写全，才敢并行和复用。
2. 包边界就是依赖边界，`visibility` 默认私有是保护而非阻碍。
3. 生成代码要建模成 action：放进 `hdrs` 或 `srcs`，别塞进 `deps`。
4. 缓存可信的前提是封闭：不读环境、不写绝对路径、不用当前时间。
5. 迁移顺序永远是<red>先叶子、后主干、最后生成代码</red>。

--

> 下一节：把 Bazel 接进 CI，用远程缓存把“编译”变成“下载”。

---

# 练习

1. 给 demo 工程补一个 `//app:tool`，用 `somepath` 证明它确实依赖 `//src:version_hdr`。
2. 故意 include 一个未声明的头文件，记录沙箱报错，再用 `--sandbox_debug` 进入沙箱看目录。
3. 给 `gen_version` 增加一个 `attr.label` 模板输入，改用 `ctx.actions.expand_template` 实现。
4. 用 `select` 让 `-c opt` 打开 `-DGREET_FAST=1`，再用 `aquery` 证明命令行真的变了。
5. 开 `--disk_cache`，`bazel clean` 后对比两次构建的 `ActionKey` 与耗时，解释差异。
6. 把一个 CMake 小工程（两库 + 一可执行 + 一个测试）迁到 Bazel，记录踩到的三个坑。

---

# 谢谢
