title: CMake新手快速入门
author:
  name: 姚军
  url: https://ics.nju.edu.cn/~jyy/

departments:
  - name: 知识星球：趣用编程
    url: https://www.nju.edu.cn/main.htm,
    img: ../img/tom.jpg

  - name: B站：我不是匠人
    url: https://cs.nju.edu.cn/main.htm,
    img: ../img/head.jpg
+++++


# CMake新手快速入门

----

## 目录

1. 生成二进制文件 add_executable
2. 设置宏 -DKey=Value
3. 生成静态库与动态库 add_library
4. 引入三方库 find_package
5. 其他命令
---

# 生成二进制文件

----

## CMake-Hello World

- CMake固定文件名称CMakeLists.txt
- 查看版本号
```bash
cmake --version
```
- 最简单的CMakeLists.txt
```cmake
cmake_minimum_required(VERSION 3.16)
project(cmake_study)
set(CMAKE_CXX_STANDARD 14)
add_executable(main main.cpp)
```

----

## 构建与编译
- 常用构建系统：
    - Makefile
    - Ninja: 编译速度很快的工具
```
# 查看可用的构建系统
cmake --help 
cmake -S . -B build
# 通用编译命令
cmake --build build
# 使用Ninja编译，注意Ninja首字母要大写
cmake -S . -B build -G Ninja
# 手动编译Ninja，这里是首字母小写
cd build && ninja
```
----

## 添加子目录

```
add_subdirectory(hello)
```

----
## 设置源代码
```cmake
AUX_SOURCE_DIRECTORY(src SRC_FILES)
```
---


# 给宏设置设置值

----
## 指定编译模式
- 常见的编译模式有：
  - Debug: 包含调试信息，不进行优化
  - Release: 不包含调试信息，进行优化
  - RelWithDebInfo: 包含调试信息，并进行优化
  - MinSizeRel: 尽可能减小生成文件的大小

```bash
# 设置默认编译模式
set(CMAKE_BUILD_TYPE Debug)
# 构建时设置编译模式
cmake -S . -B build -DCMAKE_BUILD_TYPE=Debug -DUSE_PQ=ON

```
- CMake默认编译的模式既不是Debug也不是Release。

----

## 设置参数默认值
- CMake变量对大小写不敏感，但是建议使用大写。

```cmake
option(USE_PQ "Enable USE_PQ macro" OFF)
if (USE_PQ)
    add_compile_definitions(USE_PQ)
endif()
```

---

# 引入三方库

----

## 引入头文件目录 target_include_directories

- 使用 include_directories 时，包含目录设置是全局的，会影响该目录下的所有目标。
- 使用 target_include_directories 时，可以为每个目标设置包含目录，并且可以指定这些目录的作用范围（PRIVATE、PUBLIC、INTERFACE），从而更灵活地管理依赖关系。

```cmake
include_directories(src/include)
target_include_directories(main PRIVATE src/include)
```

----

## 查找库

```cmake
find_library(LIBS  lz4 /usr/local/lib)
```

---- 

## 引入依赖链接库 target_link_libraries

- 注意：尽量用target_link_libraries，而不要用link_libraries，因为前者限制对目标文件生效，后者对所有文件生效。
```cmake
target_link_libraries(main PRIVATE ${LIBS})
link_libraries(${LIBS})
```

----

## find_package

- REQUIRED 没找到会报错
```cmake
# 引入线程库
find_package(Threads REQUIRED)
# 引入google test测试库
find_package(GTest REQUIRED)
  target_link_libraries(gtest_test GTest::gtest GTest::gtest_main)
```
----

## FetchContent
- 运行时源码编译依赖包
```cmake
 include(FetchContent)
 FetchContent_Declare(
         googletest
         GIT_REPOSITORY https://github.com/google/googletest.git
         GIT_TAG v1.14.0
)
FetchContent_MakeAvailable(googletest)
add_executable(gtest_test gtest_test.cpp)
target_link_libraries(gtest_test gtest_main)
```

---

# 生成库

----

## 生成静态库
- 会生成libhello.a

```c
add_library(world STATIC hello.cpp hello.h)
```
----

## 生成动态库
- 会生成libhello.so
```cmake
add_library(hello SHARED hello.cpp hello.h)
```

----

## 生成对象库
- 对象库非常适合在多个目标间共享编译结果，避免重复编译，提高构建效率。
- 对象库不生成最终的库文件（例如 .a 或 .so），而是生成目标文件（.o 或 .obj）。

```cmake
add_library(my_object_lib OBJECT src/my_lib.cpp)
add_library(my_static_lib STATIC $<TARGET_OBJECTS:my_object_lib>)
add_library(my_shared_lib SHARED $<TARGET_OBJECTS:my_object_lib>)
add_executable(my_executable src/main.cpp $<TARGET_OBJECTS:my_object_lib>)
```

---

# 其他命令

----

## 设置输出路径
```cmake
# static library
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY ${CMAKE_CURRENT_LIST_DIR}/lib)
# shared library
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY  ${CMAKE_CURRENT_LIST_DIR}/bin)
# executable file
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_CURRENT_LIST_DIR}/bin)
# install directory
set(CMAKE_INSTALL_PREFIX ${PROJECT_SOURCE_DIR}/install)
```

----

## find_path用法
- 查找一个头文件
```cmake
find_path(LZ4_INCLUDE_DIR lz4.h /opt/homebrew/Cellar/lz4/1.9.4/include ${CMAKE_SOURCE_DIR}/ModuleMode)
```

----

## foreach
```cmake
file(GLOB_RECURSE SRC_FILES "${PROJECT_SOURCE_DIR}/src/*.cpp")
foreach (test_source ${SRC_FILES})
    get_filename_component(test_filename ${test_source} NAME)
    string(REPLACE ".cpp" "" test_name ${test_filename})
    message(STATUS, "exec = ${test_name}")
    add_executable(${test_name} EXCLUDE_FROM_ALL ${test_source})
endforeach ()
```

---

# 谢谢

>希望本视频对您有所帮助，如果喜欢请点赞，谢谢！