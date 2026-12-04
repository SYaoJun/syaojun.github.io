title: GCC & Make & Makefile & Ninja
+++++

# GCC & Make & Makefile & Ninja
编译
> 姚军 Jason@我不是匠人

---
## 大纲
- GCC
    - 编译流程
    - 常用参数
    - 静态库与动态库
- Make
    - 并行执行
- Makefile
    - 宏变量
    - 内置变量
    - 隐式规则
    - 伪目标
- Ninja
    - 查看依赖项

---

# GCC
> 目标：掌握生成二进制、静态库、动态库和常用参数的含义

----

## GCC 编译器

> C/C++是高级语言，计算机只能识别机器代码，GCC就是起转换的功能 

--

- GCC不同版本在不同Linux发行版本的支持

| Linux发行版 | GCC版本 |
|-------------|----------|
| Ubuntu 20.04 | 9.3.0    |
| <red>Ubuntu 22.04</red> | 11.2.0   |
| Ubuntu 24.04 | 13.2.0   |
| CentOS 7     | 4.8.5    |
| CentOS 8     | 8.3.1    |


----

## GCC版本与C++版本的关系
- <red>**GCC 11**</red>: C++20, C++23 (部分支持)
- **GCC 12**: C++20, C++23
- **GCC 13**: C++20, C++23, C++26 (实验性)
--

Ubuntu安装GCC
```sh
sudo apt udpate -y
sudo apt install gcc -y 
# 安装多个开发工具，包括gcc，g++，make等
sudo apt install build-essential -y 
```

----

## GCC生成二进制
- 格式

```sh
gcc [flags] [infile(s)]
```
--
- 以下是一个简单的 GCC 编译示例：
```sh
gcc -o hello hello.c
```
> 这条命令将 hello.c 源文件编译成名为 hello 的可执行文件。

----

## 从源文件到二进制的过程

- **预处理（Preprocessing）**：
    - 使用预处理器（如`cpp`）处理源文件中的宏定义、头文件包含和条件编译指令。
    - 生成扩展名为`.i`的中间文件。
<div align=center> <img src="img/c2elf.png" width="350" height="250" ></div>

----
## 从源文件到二进制的过程-2
- **编译（Compilation）**：
    - 将预处理后的文件转换为汇编代码。
    - 生成扩展名为`.s`的<red>汇编文件</red>。
--
- **汇编（Assembly）**：
    - 将汇编代码转换为机器码。
    - 生成扩展名为`.o`的<red>目标文件</red>。
--
- **链接（Linking）**：
    - 将多个目标文件和库文件链接成一个可执行文件。
    - 生成最终的二进制文件（如`a.out`）。


----

## 编译参数

每个步骤都可以通过相应的GCC命令来完成，例如：
```sh
gcc -E source.c -o source.i   # 预处理
# 生成汇编代码
gcc -S source.i -o source.s   # 编译
# 执行汇编，生成对象库（机器码）
gcc -c source.s -o source.o   # 汇编
gcc source.o -o executable    # 链接
```

----

## GCC其他参数

- `-O0`：不进行优化（默认）。
- `-O1`：进行基本优化。
- `-O2`：进行更高级的优化，不会进行空间换时间的优化。
- `-O3`：进行最高级别的优化，包括空间换时间的优化。

--

- `-g`：生成调试信息。
- `-Wall`：启用所有常见的警告。
- `-Werror`：将所有警告视为错误。

----

## GCC其他参数-2

- `-std=c89`：使用ANSI C标准（C89）。
- `-std=c99`：使用C99标准。
- `-std=c11`：使用C11标准。

--

- `-I<dir>`：添加头文件搜索路径。
- `-L<dir>`：添加库文件搜索路径。
- `-l<name>`：链接库文件。

----

## 链接静态库与动态库
> 生成库文件方便其他程序直接使用而不用再实现一遍
> 无论是静态库文件还是动态库文件，都是由目标文件.o创建的
- 静态库
```sh
# 静态库libhello.a
gcc main.c -L. -lhello

```
--
- 动态库
```sh
# 动态库libhello.so
gcc main.c -L. -lhello
```
> 动态库的头文件通常在编译阶段指定-I/local/include

----

## 静态库与动态库
- <red>**静态库**</red>：命名方式为lib开头加上自定义的静态库名，然后以.a结尾。静态库实际上是一组目标文件的集合，在链接阶段与调用的程序生成可执行文件。
    - 优点：代码加载速度快，发布程序时，不需要提供对应的库；
    - 缺点：可执行文件体积大，同时如果静态库有修改，调用的程序需要重新编译，而编译的耗时比较久。

--

- <red>**动态库**</red>：命名方式为lib开头加上自定义的动态库名，然后以.so结尾。动态库首先生成与位置无关的目标文件，然后在运行时加载到内存。
    - 优点：动态库可以共享，节省了系统资源，动态库进行修改后，无需重新编译。
    - 缺点：加载速度比静态链接慢，发布程序时，需要单独提供动态库。

----

## GCC与G++的区别
- GCC和G++都可以用来编译.c和.cpp代码，只是默认处理机制略有差异
- 编译阶段，G++会调用GCC，对于C++代码，两者是等价的。但是因为GCC不能自动和C++程序使用的库链接，所以通常用g++来完成链接
- GCC会把.c结尾的程序视为C程序，而G++视为C++程序
- 通常GCC编译C代码，G++编译C++代码；混合使用可以，但新手容易出错

---
# Make
> 目标：掌握常用命令和并行执行
----
## 常用命令
> 根据依赖关系来执行命令
```sh
# 执行当前目录下的Makefile中的规则
make
# 执行当前目录下特定文件的规则
make -f user_makefile
# 执行目标规则
make target
# 清理文件
make clean
# 执行默认规则
make default
# 执行所有规则
make all
# 启用8核并行编译
make -j 8
# 自动识别系统的核数，并启用并行编译
make -j `nproc`
```

---
# Makefile
> 目标：编写自动化编译脚本管理C/C++文件

----

## Makefile简介
>用来配置make命令的文件，通过模块化命令，减少命令的重复执行

--
- 格式
```sh
target: dependencies 
<tab> commands
```
> 在Makefile中定义一个规则就如同在C语言中定义一个函数

----

## 常见规则
```makefile
hello: hello.c
    gcc -o hello hello.c
```
--
> hello文件不存在，或者hello.c发生过更新，则运行下面的命令
--
- 增加更多编译参数
```makefile
hello: hello.c
    gcc -o hello hello.c -Wall -g -std=gnu99 
```
- 无依赖
```makefile
output_dir:
    mkdir output_dir
```
--
> -g：调试

> -Wall: 启用所有警告

> -std=gnu99: 使用C99标准
----

## 宏变量
> 有的变量具有特殊含义
```makefile
CC = gcc
CXX = g++
# C编译参数
CFLAGS = -Wall -g
# C++编译参数
CXXFLAGS = -Wall -g
# 链接参数
LDFLAGS = -L/local/lib -ladd
```
--
- 使用变量
```makefile
$(CXX)
```
----

## 内置变量


- $@ 目标
- $< 第一个依赖
- $^ 所有依赖

--

```makefile
hello%: hello%.c
    $(CC) $(CFLAGS) -o $@ $<
```
----

## 隐式规则
> 不用显式指定编译规则，Makefile自动调用隐式规则编译

```makefile
my_program: main.o utils.o
    gcc -o $@ $^
```
--
> 隐式规则: 自动将所有.c转换为了.o
----

## 模式匹配
```makefile
%.o: %.c
    gcc -c $< -o $@
```
> %可以匹配任意非空字符串


----

## 伪目标

- 目标：正常的target
--
- 伪目标：.PHONY，不生成真实文件名的目标。为了防止有一个真实的文件名叫做clean和all，这样执行make all时，对应的命令就不会执行，因为文件未做修改。
--

- 默认目标: default
- 所有目标: all
--
- 示例
```makefile
.PHONY: clean
clean:  
    rm -rf *.o
```
----
## 内置函数
| 函数 | 功能 |
|-------------|----------|
| $(wildcard *.c) | 获取所有 .c 文件   |
|$(patsubst %.c,%.o,file.c)	|将文件扩展名从 .c 替换为 .o|
|$(addprefix path/, file)	|在文件名前加上路径前缀|
--
- 示例
```makefile
SRCS = $(wildcard *.c)
OBJS = $(patsubst %.c,%.o,$(SRCS))
```
----
## 其他
> Makefile可以用来管理任何源文件，不限于C/C++。
--
```makefile
Main: Main.java
    java --version;
    javac Main.java;
    java Main;
```
--
- 多个命令同一行用分号分割
```
doit:
    cd home/hello;pwd
```
----
## makefile 模版
```makefile
CXX=g++  
CXXFLAGS=-c –Wall 
LDFLAGS = -L/hello/lib -ladd
OBJECTS = main.o hello.o factorial.o 

default: program
all: program 

program: $(OBJECTS) 
    $(CXX) $(OBJECTS) -o prog 
%.o: %.cpp  
    $(CXX) $(CXXFLAGS) $<  
    
.PHONY: run clean
clean:  
    rm -rf *.o
run: program
    ./program
```
---

# Ninja
> 目标：掌握使用Ninja编译程序和查看目标文件依赖项

----

## Ninja简介
> 一个专注于速度的小型构建系统

> 大多数场景下比make快，但是大多数代码未适配ninja



--
- 安装

```sh
sudo apt install ninja-build
sudo apt install generate-ninja
```
--
- 查看版本
```sh
ninja --version
```

> ninja默认开启多核并行编译，无需手动指定。

----

## Ninja用法
- 通常配合其他构建工具使用，如CMake、Meson等
--
- 结合CMake使用

```sh
# 使用Ninja编译，注意Ninja首字母要大写
cmake -S . -B build -G Ninja
# 手动编译Ninja，这里是首字母小写
cd build && ninja
# 查看目标列表
ninja -t targets
# 清理构建
ninja -t clean
```
----
## 依赖关系图

```sh
# 编译目标文件
ninja buffer_pool_manager_test
# 查看依赖关系图
ninja -t browse --port=8000 --no-browser test/buffer_pool_manager_test
# 输出到文件
ninja -t graph test/buffer_pool_manager_test | dot -Tpng -o graph.png
# 查看编译过程
ninja -t query test/buffer_pool_manager_test
```

---

# 参考

----
- CMU15-213
- CS107
- CS110
