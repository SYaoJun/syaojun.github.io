title: Leanstore原理解析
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

# Leanstore原理解析

---

## Leanstore简介
- C++实现
- 基于B+树
- KV存储引擎
- 支持MVCC

----
## 目录
1. B+页面格式和查询优化
2. 并发控制同步原语

----

## B+树节点优化
1. head
2. prefix
3. hints
![BTreeNode](../img/leanstore_btreenode.png)

----

## 同步原语

```c
std::atomic
std::shared_mutex
```

- 乐观锁: 获取mVersion，并在最后校验冲突。
- 悲观锁
    - 读: shared_lock
    - 写: unique_lock，获取与释放都会修改mVersion


---

# 谢谢

>如果喜欢请点赞收藏投币，谢谢！