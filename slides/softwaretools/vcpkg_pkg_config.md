title: C/C++ 包管理：vcpkg 与 pkg-config
+++++

# C/C++包管理工具
vcpkg & pkg-config

> 姚军 Jason@我不是匠人


---
## 大纲
- vcpkg
- pkg-config

---

# 1. vcpkg

----

## 为什么要学习vcpkg?
- 开源项目必备
- 社区活跃
- 库更新及时
--
- 向其他编程语言的包管理工具看齐
    - Java: maven、gradle
    - Python: pip
    - Rust: cargo
    - Go: go mod
    - Node.js: npm

----
## 安装 vcpkg
```sh
git clone https://github.com/microsoft/vcpkg.git
cd vcpkg
./bootstrap-vcpkg.sh
# 查看安装的库
vcpkg list
# 查看版本
vcpkg --version
```

--

- 注意
    - 一定要用git安装，因为可能会有用baseline的参数，约束vcpkg的版本

   
----

## 使用 vcpkg 安装三方库


```sh
vcpkg install opencv
vcpkg install boost
vcpkg install zstd
# 搜索
vcpkg search opencv
# 列表
vcpkg list
# 移除
vcpkg remove opencv
```


----

## vcpkg 与 CMake 集成 


```sh
VCPKG_ROOT=/path/to/your_vcpkg/
cmake .. -DCMAKE_TOOLCHAIN_FILE=/opt/vcpkg/scripts/buildsystems/vcpkg.cmake
cmake -B build -S . -DCMAKE_TOOLCHAIN_FILE=/path/to/vcpkg/scripts/buildsystems/vcpkg.cmake
```
--
- cmake关联vcpkg

```
-DCMAKE_TOOLCHAIN_FILE=$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake
```

----

### 示例项目

以下是一个简单的 CMake 项目示例，展示了如何使用 `vcpkg` 安装的库：

```cmake
cmake_minimum_required(VERSION 3.10)
project(MyProject)

find_package(Boost REQUIRED)

add_executable(MyProject main.cpp)
target_link_libraries(MyProject Boost::Boost)
```
----
在 `main.cpp` 中，您可以使用 `boost` 库：

```cpp
#include <boost/algorithm/string.hpp>
#include <iostream>

int main() {
    std::string s = "Boost Libraries";
    boost::to_upper(s);
    std::cout << s << std::endl;
    return 0;
}
```
----
## vcpkg.json
- 依赖项
```json
{
  "dependencies": [
    "gflags",
    "rocksdb",
    "gtest",
    "rapidjson",
  ],
  "builtin-baseline": "4a2c30139309a6e4690ce929df33e85a1706a0e2"
}
```
--
- builtin-baseline本地下载的vcpkg的一个commit_id为了保证依赖项的复现。
--
- 安装
```
vcpkg install
```
---

# 2. pkg-config

----

## 为什么要学pkg-config
- 并不是所有的库都包含或维护 CMake 配置文件。libunwind 可能没有 CMake 配置文件，这样就无法使用 find_package 直接导入。因此，你需要使用其他工具如 pkg-config 来查找和配置这些库。
- 维护使用pkg-config管理的项目
--
```
find_package(PkgConfig)
pkg_check_modules(libunwind REQUIRED IMPORTED_TARGET GLOBAL libunwind)
```
----

## 安装
```sh
# 安装
apt install pkg-config -y
# 查看版本
pkg-config --version
2.3.0
# 查看当前pkg-config已经识别的库
pkg-config --list-all
# 更多功能
pkg-config -h
```

----
## 用法
- 查看库的相关信息
    - --cflags 会返回编译时的标志（例如头文件路径）。
    - --libs 会返回链接时的标志（例如库文件路径）。
--

```sh
pkg-config --cflags --libs glib-2.0
pkg-config --cflags --libs openssl
pkg-config --cflags --libs libzmq
pkg-config --cflags --libs sqlite3
pkg-config --cflags --libs zlib
```
- 检查库是否存在
```sh
# 如果库存在，命令会成功返回，不输出任何信息；
# 如果不存在，会输出错误。
pkg-config --exists libzmq
```
----
## 编译
```sh
gcc -o my_program my_program.c $(pkg-config --cflags --libs glib-2.0)
```
- 增加查找库的路径
    - 默认在/usr/lib/pkconfig/路径下查找
```sh
export PKG_CONFIG_PATH=$PKG_CONFIG_PATH:/usr/local/lib/pkgconfig/
```

----
## gcc运行时搜索目录
- 加上-Wl,-rpath选项的作用就是指定程序运行时的库搜索目录，是一个链接选项，生效于设置的环境变量之前(LD_LIBRARY_PATH)
--
- 共享库
```sh
gcc add.c -fPIC -shared -o libadd.so
gcc -c -o main.o main.c
gcc main.o -L. -ladd -o app
```
--
- 报错
```
./app: error while loading shared libraries: libadd.so: cannot open shared object file: No such file or directory

```
- 改成
--
```sh

gcc -Wl,-rpath=`pwd` main.o -L. -ladd -o app
ldd app
```


----

## 自己的库让pkg-config管理
- pkg-config使用*.pc管理库，自定义库必须包括以下五个字段。

- 示例
```
// mylib.pc
Name: mylib
Description: mylib for test
Version: 1.0
Cflags:-I/XXX/mylib/include
Libs:-L/XXX/mylib/lib –lmylib
```