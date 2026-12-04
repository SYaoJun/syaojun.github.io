title: 可扩展哈希表（索引）
author:
  name: 姚军
  url: https://ics.nju.edu.cn/~jyy/

departments:
  - name: 假老练编程研究所
    url: https://www.nju.edu.cn/main.htm,
    img: ./img/tom.jpg

  - name: B站：我不是匠人
    url: https://cs.nju.edu.cn/main.htm,
    img: ./img/head.jpg
+++++

# 可扩展哈希表（索引）

---

# 任务1：Extendible Hash Table

----

## 可扩展哈希表
- 动态哈希，创建时不用指定表的最大容量。
- 在不指定表的最大容量的前提下，实现插入和删除KV。
- 表的大小需要根据需要增量增长，但不需要缩小它。
- 需要支持检查，以查看哈希表中是否存在键并返回其相应的值。
- 需要是线程安全的。
```
src/include/container/hash/extendible_hash_table.h
src/container/hash/extendible_hash_table.cpp
```

----

## 功能API

1. Find(K, V)：如果存在对应的K，给V赋值，返回true；否则返回false。
2. Insert(K, V)：插入KV对，如果K已经存在，更新V的值，返回true；否则返回false。如果表已满，需要扩容。
3. Remove(K)：异常KV对，返回true；如果对应的K不存在返回false。
4. GetGlobalDepth()：获取全局深度。
5. GetLocalDepth(dir_index)：获取局部深度。
6. GetNumBuckets()：获取哈希表中桶的数量。

----

## 动态扩容

- 如果局部深度等于全局深度，需要扩容，自增全局深度，将directory数量翻倍。
- 自增桶的局部深度。
- 分裂桶，重分配directory指针和KV对。
- 可以使用提供的IndexOf(K)私有函数来计算给定键所指向的目录索引。

----
## 哈希函数
- 假设全局深度是X，那么哈希函数返回最低位X位。
- 当局部深度是3时，如果发生了分裂，那么局部深度需要自增到4。
- 对原来桶中的数据，重新计算哈希值，然后重新分配到新的桶中。
- 当我们要观察倒数第4位时，需要将1左移3位。1000，通过1000跟原来的key相与，如果倒数第4位是1，则放入bucket1，否则放入bucket0。

----

## 举个栗子
- directories 目录 buckets 桶
- global depth 全局深度 local depth 局部深度
<img style="margin: 0 auto;" src="./img/Basic-Structure-of-Extendible-Hashing.png" width="700px" height="700px">

----

## 注意点
1. 可能存在多次分裂才能将某个元素插到正确的桶中。
2. std::hash<K>()(key)是可能存在多个key映射到同一个数值。但是只是将这两个key放入到同一个桶中，不影响正确性。比如hello和world
哈希之后的值都是2333，那么判断2333的倒数第k位，是1还是0，都是可以的。

----

# 代码讲解
