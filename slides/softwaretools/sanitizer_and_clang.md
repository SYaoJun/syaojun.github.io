title: gdb & valgrind & clang & sanitizer
+++++


<style>
table {
    width: 50%;
    text-align: left; /* 表格整体左对齐 */
    border-collapse: collapse;
}

th, td {
    text-align: left; /* 表格单元格内容左对齐 */
    padding: 8px; /* 添加内边距 */
    border: 1px solid #ddd; /* 可选：添加边框 */
}
</style>


# gdb & valgrind & clang & sanitizer
调试
> 姚军 Jason@我不是匠人

---

## 今日安排
- 回顾：
    - GCC
    - Makefile
- 新知：
    - gdb
    - valgrind
    - clang
    - sanitizer
- 实战
    - sorter
    - testSet
- 问答
---
# 回顾
----
## 参考答案
--
- GCC
```sh
gcc a3.o pipeline.o -L/local/courses/csse2310/lib \ 
-lcsse2310a3 -o uqfindexec
```
--
- Makefile
```makefile
CC = gcc 
CFLAGS = -Wall -std=gnu99 -I/local/courses/csse2310/include 
LDFLAGS = -L/local/courses/csse2310/lib -lcsse2310a3 
all: file_exec 
debug: CFLAGS += -g 
debug: file_exec 
file_exec: file_exec.o 
```

---
# gdb
----
## 常用命令
```
# 进入窗口
layout src
# 退出窗口
ctrl + x + a 
tui disable
# 带参数的调试
gdb --args ./main arg1 arg2
# 另一个方式
gdb ./main
set args arg1 arg2
# 挂到进程上
gdb attach pid
```
---

# valgrind

----

## 用法
> 配合调试信息一起使用
```sh
valgrind ./test 
# 更详细的内存泄露信息
valgrind --leak-check=full ./test
# 查看未初始化的值
valgrind --track-origins=yes ./test
```
--
- 无内存泄露时
```
All heap blocks were freed -- no leaks are possible
```
---
# Clang

----
## Clang 简介
- Clang是用于替代GCC的另一个编译器
--
- 特点
    - 更快的编译速度
    - 更清晰的错误信息
--
- LLVM

<div align=center> <img src="img/llvm.png" width="800" height="600" ></div>

----
## Clang 安装 
- macOS
```sh
brew install llvm
```
--
- Ubuntu
```sh
sudo apt-get install clang
```
--
- 查看版本
```sh
clang --version
```



----
# Sanitizer
----
## Sanitizer 简介
> Sanitizer是Clang提供的一组工具，用于检测运行时错误。

- ASAN：检测无效的内存访问
- TSAN：检测多线程数据竞争
- MSAN：检测使用未初始化内存
- UBSAN：检测各种未定义行为
- LSAN：检测内存泄露
--
|工具|性能下降|
|----|----|
|ASAN| 2x|
|MSAN| 3x|
|TSAN| 5x-15x|

----

## Sanitizer 用法
> MSAN和ASAN和LSAN不兼容，为了确保内存安全需要多次运行Sanitizer
--
```sh
asan: CFLAGS += -fsanitize=address,leak,undefined
asan: all

msan: CFLAGS += -fsanitize=memory,undefined -fsanitize-memory-track-origins
msan: all

nosan: all
```
--
```
-fsanitize=thread
```
--
- 注意:`-fsanitize=address` 通常也会包含内存泄漏检测，但 `-fsanitize=leak` 可以单独使用来只检测泄漏。

---
# 实战

