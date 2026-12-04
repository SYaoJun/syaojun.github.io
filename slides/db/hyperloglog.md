title: HyperLogLog 估计集合中的基数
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

# HyperLogLog 估计集合中的基数

---

## 目录

- std::bitset用法
- hyperloglog实现步骤
- Presto的稠密格式

---

## std::bitset用法
- 01串容器
```c++
#include <bitset>
bitset<16> second(177);
bitset<16> third("1110011");  //将二进制字符串初始化到对象中
a.to_ulong()  //转成32位无符号整数
a.to_ullong() // 转换为64位无符号整数，如果超出范围则报错
a.to_string() // 转换为string
```
- 位运算操作
```c++
int t = 1 << n;  // 2的n次方
int low_bit = hash & 1;  // 获取最低位
int low_four = (hash & 0xf)// 获取低四位
int high_four = (hash >> (TOTAL_BITS-4))  // 获取高四位
```
---

## hyperloglog实现步骤
1. 计算哈希值
2. 获取二进制前k位作为桶的索引index
3. 计算剩余二进制中第一个1的位置p，从1开始计数
4. 更新桶index的最大值p'
5. 根据公式计算基数
$$
sum = \sum \limits_{j=1}^{N}2 ^{-R(j)} 
$$
$$
Cardinality_{HLL} = \frac{constant * m * m} {sum}
$$
---

## Presto的稠密格式
- 计算从右边开始的连续0的数量p
- 将p转换为二进制，计算前3位和后4位的二进制值
- 如果当前p比已有的p'，如果当前p更大则更新p'，分别存储到dense_bucket_和overflow_bucket_
![dense_layout](../img/dense_layout.png)

---

## Presto的优化点
- 原来存储p需要用uint8_t，即8 bits
- Presto可以存储在4~7 bits内，节省空间

---

# 谢谢

>如果喜欢请点赞收藏投币，谢谢！

---

## 参考文档

1. [bitset用法](https://bryceustc.github.io/2020/05/04/C-bitset%E7%94%A8%E6%B3%95%E6%80%BB%E7%BB%93/)