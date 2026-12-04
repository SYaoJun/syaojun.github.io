title: CMake
+++++

# CMake
构建工具
> 姚军 Jason@我不是匠人

---

# 回顾：Sanitizer

---

# CMake

----

## 大纲
- hello word
- 变量与函数
- 生成库
- 导入三方库
- 单元测试
- 安装与导出

----
## hello world
```cmake
# cmake至少3.16以上
cmake_minimum_required(VERSION 3.16)
# 工程名
project(cmake_study)
# 设置C++版本
set(CMAKE_CXX_STANDARD 14)
# 可执行文件
add_executable(main main.cpp)
```

----

## 设置Sanitizer
```c
if(ENABLE_ASAN)
  set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -fsanitize=address,leak,undefined")
  message(STATUS "You turned on ASAN")
endif()

if(ENABLE_TSAN)
  set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -fsanitize=thread")
  message(STATUS "You turned on TSAN")
endif()

if(ENABLE_MSAN)
  set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -fsanitize=memory,undefined -fsanitize-memory-track-origins")
  message(STATUS "You turned on MSAN")
endif()
```

----

## 设置覆盖率

```c
if(ENABLE_COVERAGE)
  set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} --coverage")
endif()
```

----

# 编译数据库 compilation database
- A compilation database is a database for compile options. It records which compile options are used to build the files in a project. 
--
- To generate a JSON compilation database with CMake, enable the CMAKE_EXPORT_COMPILE_COMMANDS option (requires CMake = 2.8.5)
--
```sh
# 用于生成compilation database
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
```
- 生成 compile_commands.json 后，你可以在构建目录中使用这个文件来配置各种代码分析工具。
--

```
clang-tidy src/main.cpp -p build
```
- 其中 -p build 参数指定 compile_commands.json 文件的位置。这样 clang-tidy 就能准确地知道如何编译该文件。