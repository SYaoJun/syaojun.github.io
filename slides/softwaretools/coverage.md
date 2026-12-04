title: 代码质量
+++++

# 代码质量
coverage & clang-format & clang-tidy 

> 姚军 Jason@我不是匠人

---

## 大纲
- gcov
- lcov
- llvm-cov


----

## 1. gcov

GCov是GCC编译器自带的覆盖率测试工具。它可以生成详细的覆盖率报告，帮助开发者找出未被测试覆盖的代码。

--
- 使用示例

```sh
# 编译代码时添加覆盖率选项
gcc -fprofile-arcs -ftest-coverage -o my_program my_program.c

# 运行程序
./my_program

# 生成覆盖率报告，注意这里是my_program.c，而不是my_program
gcov my_program.c
```

----

## 2. lcov

LCOV是GCov的图形前端工具，可以生成HTML格式的覆盖率报告，便于查看和分析。
--

- 使用示例

```sh
# 安装LCOV
sudo apt-get install lcov

# 生成覆盖率数据，用于替代gcov，需要先执行./my_program
lcov --capture --directory . --output-file coverage.info

# 生成HTML报告
genhtml coverage.info --output-directory out
```

----

## 3. llvm-cov

LLVM提供了llvm-cov工具，用于分析由Clang编译器生成的覆盖率数据。它支持多种格式的覆盖率报告。
--
- 使用示例

```sh
# 编译代码时添加覆盖率选项
clang -fprofile-instr-generate -fcoverage-mapping -o my_program my_program.c

# 运行程序
LLVM_PROFILE_FILE="my_program.profraw" ./my_program

# 生成覆盖率报告
llvm-profdata merge -sparse my_program.profraw -o my_program.profdata
llvm-cov show ./my_program -instr-profile=my_program.profdata
# 将生成报告保存为html
llvm-cov show ./my_program -instr-profile=my_program.profdata -format="html" > coverage.html
```

---

# clang-format
----
## clang-format快速入门

clang-format是一个自动化代码格式化工具，支持多种编程语言。它可以根据配置文件中的规则自动调整代码格式，提高代码的一致性和可读性。
--
- 使用示例

```sh
# 安装clang-format
sudo apt-get install clang-format

# 使用当前目录中的.clang-format配置文件格式化单个文件
clang-format -i my_program.c 

# 格式化整个项目
find . -name '*.c' -o -name '*.h' | xargs clang-format -i
```
----

## 配置文件

clang-format使用`.clang-format`配置文件来定义格式化规则。以下是一个简单的配置示例：

```yaml
BasedOnStyle: Google
DerivePointerAlignment: false
PointerAlignment: Right
ColumnLimit: 100
IndentWidth: 4
UseTab: Never
BreakBeforeBraces: Attach
```

---

# clang-tidy

----
## clang-tidy快速入门

clang-tidy是一个用于C/C++代码的静态分析工具，能够检测代码中的潜在问题并提供修复建议。它集成了多种检查器，帮助开发者提高代码质量。
--
- 使用示例

```sh
# 安装clang-tidy
sudo apt-get install clang-tidy

# 分析单个文件
clang-tidy my_program.c -- -I/path/to/include

# 分析整个项目
run-clang-tidy
```
----

## 配置文件

clang-tidy使用`.clang-tidy`配置文件来定义检查规则。以下是一个简单的配置示例：

```yaml
Checks: '*, -clang-analyzer-*'
WarningsAsErrors: '*'
HeaderFilterRegex: '.*'
AnalyzeTemporaryDtors: false
FormatStyle: none
```
