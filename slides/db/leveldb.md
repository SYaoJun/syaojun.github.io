title: LevelDB安装教程
+++++

<style>
    .reveal h1, .reveal h2, .reveal h3, .reveal h4, .reveal h5 {
                  text-transform: none;
          }
</style>
## LevelDB安装教程

@我不是匠人

---
## 常规下载不可行
```c
git clone https://gitee.com/orig/leveldb.git 
```

---

## 解决办法
```[1-2|3-5|6-7]
# 方法一：递归下载
git clone --recursive https://gitee.com/orig/leveldb.git
# 方法二：手动下载
git clone https://gitee.com/mirrors/googletest.git
git clone https://gitee.com/mirrors/benchmark.git
# 方法三：更新子目录
git submodule update --init --recursive
```

---

## 切换tag

```shell
git tag 
git checkout -b v1.23 1.23
```
---


## 编译安装

```c[1-3|4-5]
# 编译
cmake -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=11 .. && cmake --build . 
cmake -DCMAKE_BUILD_TYPE=Debug  -DCMAKE_CXX_STANDARD=14 .. && cmake  --build . 
# 安装
make install
```
---

## 简单使用

```c
#include <assert.h>
#include <string.h>
#include <iostream>
#include "leveldb/db.h"

int main()
{
    leveldb::DB *db;
    leveldb::Options options;
    options.create_if_missing = true;
    leveldb::Status status = leveldb::DB::Open(options, "/tmp/testdb", &db);
    assert(status.ok());
    std::string k1 = "name";
    std::string v1 = "jim";
    status = db->Put(leveldb::WriteOptions(), k1, v1);
    assert(status.ok());

    status = db->Get(leveldb::ReadOptions(), k1, &v1);
    assert(status.ok());
    std::cout << "k1:" << k1 << "; v1:" << v1 << std::endl;
    delete db;
    return 0;
}
```

---

## 编译

```c
g++ -g -o test test.cpp -lleveldb -lpthread -std=c++14
```
---

## 谢谢！



