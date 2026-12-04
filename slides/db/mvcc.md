title: 多版本并发控制MVCC
author:
  name: 姚军
  url: https://github.com/SYaoJun

departments:
  - name: 知识星球：趣用编程
    url: https://github.com/SYaoJun
    img: ../img/tom.jpg

  - name: B站：我不是匠人
    url: https://github.com/SYaoJun
    img: ../img/head.jpg
+++++

# 多版本并发控制MVCC

---

# 任务#1：时间戳Timestamps

----

## 任务说明
- 在bustub中，每个事务会被分配两个时间戳：<font color=red>读时间戳</font>和<font color=red>提交时间戳</font>。
- 在本任务中，我们需要在事务管理器中实现时间戳是如何正确分配的。
- 当一个事务开始，它会被分配一个读时间戳，它是最近一次提交的事务的时间戳。
- 当事务提交时，它会被分配一个<font color=red>单调递增</font>的提交时间戳。
- 读时间戳决定了事务可以读取哪些数据，提交时间戳决定了事务序列化的顺序。

----

## 读时间戳-举个栗子🌰
- 在堆表中有4个元组，版本链<font color=red>**由新指向旧**</font>。
- 我们有一个事务，读时间戳是3，在这个例子中它可以看到A3, B3, C2, 和 D3。 
- 我们有一个事务，读时间戳是2，在这个例子中它可以看到A2, B1, C2。
- 图片中的ts都是提交时间戳。
<img style="margin: 0 auto;" src="../img/1-1-ts.png" width="600px" height="700px">
```c
if(read_ts >= commit_ts){ can see;}
```

----

## 提交时间戳-举个栗子🌰

- 提交时间戳是一个逻辑计数器，每次事务提交时自增1。
- 当DBMS修改数据库中的元组时，它将使用事务的提交时间戳。 
- 例如，D3元组是由一个提交时间戳为3的事务编写的。
<img style="margin: 0 auto;" src="../img/1-1-ts.png" width="600px" height="700px">

----

## 水位线watermark🌊

- 水位线是所有正在进行的事务中最小的读时间戳。
- 计算水位线最简单的方法是迭代事务映射中的所有事务，并在所有正在进行的事务中找到最小的读值。
- 然而，这种简单的策略并不有效。
- 在本任务中，您将需要实现至少`O(log N)`时间复杂度的算法来计算系统中读时间戳的水位线。
- 参考
    1. `watermark.h`
    2. `watermark.cpp`

----

## 测试代码
-  测试文件`test/txn/txn_timestamp_test.cpp`。
-  主要实现添加事务，更新事务，移除事务后，计算水位线。

----

## 功能代码
- 实现Watermark类中的函数。
- 将read_ts加入有序集合multiset，因为值可能重复，并且该集合查找时间复杂度是`O(logn)`。
- 从有序集合中获取最小值（set.begin()），即为水位线。

```c
auto AddTxn(timestamp_t read_ts) -> void;
auto RemoveTxn(timestamp_t read_ts) -> void;
auto UpdateCommitTs(timestamp_t commit_ts) -> void;
auto GetWatermark() -> timestamp_t;
```

---

# 任务#2: 存储格式和顺序扫描

----

## 任务说明
BusTub 将事务数据存储在三个地方：表堆、事务管理器和每个事务内部。表堆总是包含最新的数据，事务管理器的“页面版本信息”存储指向下一个修改的指针，在每个事务内部，我们以称为撤销日志（undo log）的格式存储事务修改的元组。要检索给定读取时间戳的元组，你需要（1）获取所有在给定时间戳之后发生的修改（即撤销日志），以及（2）将这些修改应用（“撤销”撤销日志）到元组的最新版本，以恢复元组的过去版本。

这类似于我们在课堂上讨论的增量表存储模型，不同之处在于没有物理的“增量表”来存储增量记录。相反，这些记录存储在每个事务的私有空间中，不会持久化到磁盘上，从而简化实现并提高效率。

----

## 元组重建
在此任务中，你需要实现元组重建算法。你需要实现 ReconstructTuple 函数。该函数定义在 execution_common.cpp 中。在整个项目中，你会发现系统中的不同组件可以共享某些功能，你可以在 execution_common.cpp 中定义这些函数。

ReconstructTuple 函数接收一个存储在表堆中的基础元组和基础元数据，以及按添加到系统的时间递减顺序排列的undo log列表。以下是重建元组的示例。


----

## TupleReconstructTest
- 重建元组时，我们需要知道原来：
1. 元组的信息
2. 元组的元信息
3. 元组的格式
4. undo logs
- 把一个元组从D恢复到A，遍历每个undo log的操作，每次增量地撤回一个undo log，直到恢复到A。
- 一个record就是一个undo log
- 什么时候base的delete和非delete会影响重构呢？如果base tuple是deleted，那么它在重构时，就没有字段的默认值。
- 重构时的坑：当只修改了部分字段时，只会通过modified_fields_中的布尔值来指示哪些修改了，但是tuple只给出了修改过的值。
- 如果遇到中间的undo log是deleted，那么应该如何恢复。
- 这里的base tuple是最开始的tuple吗？版本链上跟的undo log都是新加入的信息吗？
- ReconstructTuple这个函数是把base tuple变成最新的

----



----

## undo log 1
- base tuple就是tuple的最新版本
- base tuple始终包含完整的数据。而撤销日志仅包含被操作更改的列。
- 你还需要通过检查撤销日志和表堆中的 is_delete 标志来处理元组被删除的情况。
- ReconstructTuple 函数将始终应用提供给函数的所有修改，而无需查看元数据或撤销日志中的时间戳。
- 它不需要访问除函数参数列表中提供的数据之外的数据。

<img style="margin: 0 auto;" src="../img/2-2-undo-log.png" width="900px" height="700px">

----

## undo log 2
- 撤销日志包含部分更新。modified_fields 是一个与表模式长度相同的布尔向量。
- 如果某个字段被设置为 true，则表示该字段已更新。
- 元组字段包含部分元组。要从元组中检索值，你可能需要根据表模式和已修改字段构造元组的部分模式。时间戳是此撤销日志对应的读取时间戳。我们还存储了指向下一个撤销日志的链接，如果这是链中的最后一个撤销日志，TxnId 将被设置为 INVALID_TXN。同样，你不需要在 ReconstructTuple 中检查时间戳字段和上一个版本字段。

----

## undo log 样例


<img style="margin: 0 auto;" src="../img/2-4-undo-log-format.png" width="600px" height="700px">

----

## 顺序扫描 Sequential Scan

- 在这个任务中，你需要重新编写你在project#3中的顺序扫描执行器，以支持基于事务的读取时间戳从**过去检索数据**。
- 顺序扫描执行器扫描table heap，根据事务的读取时间戳检索undo log，然后重建将用作执行器输出的原始tuple。
- 在MVCC顺序扫描执行器中，你需要处理以下三种情况：

- 堆表中的元组是最新的数据。你可以通过比较表堆元组元数据中的时间戳和事务的读取时间戳来知道这一点。
- 在这种情况下，顺序扫描执行器可以直接返回元组，或者如果元组已被删除，则跳过该元组。




----

## 顺序扫描-2

- 堆表中的元组包含当前事务的修改。在BusTub中，有效的<font color=red>commit timestamp</font>范围是从0到TXN_START_ID - 1。
- 如果堆表中的时间戳的最高位设置为1，这意味着元组被事务修改并且该事务尚未提交。
- 我们称这个时间戳为“事务临时时间戳”，它是由TXN_START_ID + txn_human_readable_id = txn_id计算得出的。
- BusTub中的第一个事务ID是TXN_START_ID。这是一个很大的数字，很难解释，因此我们可以通过去除最高位生成一个可读的ID。


----

## 顺序扫描-可见性

- 在下面的例子中，我们将使用txnX，其中X是可读ID。
- 例如，如果当前事务的txn_human_readable_id=3，并且它扫描到一个带有时间戳TXN_START_ID + 3的基础元组，那么这个元组是被该事务修改的，应该直接返回给用户。
- 否则，事务应该恢复该元组的过去版本并返回给用户。

> 注意：一个事务的txn_human_readable_id可能与read_ts不相等。

----

## 顺序扫描(read_ts=3)

- 表堆中的元组是（1）由另一个未提交的事务修改的，或（2）比事务读取时间戳更新的。
- 在这种情况下，你需要迭代版本链以收集读取时间戳之后的所有undo logs，并恢复元组的过去版本。

- 为了让我们的说明更容易理解，下面例子中的TXN_START_ID将是1000。因此，1009表示元组包含txn9的未提交更新。

接下来，让我们看一下以下示例，我们遍历版本链以收集撤销日志并构建用户请求的元组。

Txn9 尚未提交且读取时间戳为3。
txn9 对表进行顺序扫描的结果将是：(A, 9)、(B, 9)、(C, 2)、(D, 9)。对于 (A, 9)，因为表堆包含 txn9 的未提交更新，我们可以直接将其发送给父执行器。对于 (C, 2)，由于读取时间戳为3，我们可以知道表堆包含了一个较晚的更新，因此我们需要遍历版本链以恢复一个较旧的版本。

----

## 顺序扫描(read_ts=4)

<img style="margin: 0 auto;" src="../img/2-3-seqscan.png" width="800px" height="800px">

- 考虑另一个读取时间戳为4的事务。该事务的顺序扫描结果将是：(A, 3)、(B, 3)、(C, 4)。对于 (A, 3) 和 (B, 3)，表堆包含一个挂起的更新，因此我们需要遍历版本链以获取时间戳4之前/等于的最后一次更新。由于第一个撤销日志的时间戳为3，这表明时间戳4之前的最后一次更新是在时间戳3，我们只需要检索那个即可。(C, 4) 是读取时间戳4的最新更新。(D, 9) 是由另一个事务的挂起更新，并且它还没有版本链，因此我们不需要将其返回给用户。


----

## 顺序扫描-5


要从表堆中检索到第一个撤销日志的链接，你可以使用事务管理器中的 GetUndoLink 函数。还有一个名为 GetVersionLink 的函数，它返回有关版本链接的更多信息，这将在任务4.2开始时很有用。

- 与测试用例相比，这个示例是简化的。
- 在实现顺序扫描执行器时，你还需要考虑空数据和除整数以外的数据类型。

- 我们的测试用例将手动设置一些事务和表堆内容，这样你就不需要实现插入执行器来测试你的顺序扫描实现。
- 在这一点上，你应该通过 TxnScanTest 中的所有测试用例。

----

## ScanTest
- 测试文件：`test/txn/txn_scan_test.cpp`
- 搞清楚undo log的格式和prev link的格式，知道如何调用这两个类来记录历史版本。
- 现在的问题是这样的 seq-scan
- 插入了3个tuple，删除了一个tuple，但是是标记删除，所以seq-scan时能够拿到4个tuple，这4个tuple其实只有两个tuple是有效的，但是如何把另外两个排除掉是一个问题。
- 通过seq-scan的图片，大概推测出，当有历史tuple时，用read_ts来标记旧的，用temp_txn来标记新的。
---

# 任务#3: MVCC Executors

----

## 插入执行器-任务描述

- 你可以简单地在表堆中创建一个新元组。
- 你需要为该元组正确设置元组元数据。table heap中的时间戳应设置为<font color=red>事务临时时间戳</font>，如task 2.2所述。
- 你不需要修改版本链接，并且该元组的下一个版本链接应为 nullopt，这表示该元组没有以前的版本。
- 你还应将 RID 添加到写入集。



----

## 插入执行器-示例
- 下图说明了`txn9`将 (D, 3) 插入表中的示例。
> ts=1009是临时时间戳, 表示txn9未提交，且该事务分配的ID是9。
> 事务ID和提交时间戳不一定相等？

<img style="margin: 0 auto;" src="../img/3-1-insert.png" width="900px" height="800px">


----

## 插入执行器-更新元组与版本链

- 在起始代码中，我们提供了 UpdateTupleInPlace 和 UpdateUndoLink/UpdateVersionLink 函数，分别用于更新表堆中的元组和版本链接。
- 这些函数将执行原子比较和更新操作，你需要提供一个check函数。以下是这两个函数的伪代码：
```c
UpdateVersionLink(rid, new_version_link, check_function) {
  take the table heap lock / version link lock
  retrieve the data from table heap / version link
  call user-provided check function, if check failed, return false
  update the data and return true
}
```

- 在这一点上，所有测试用例都是单线程的，因此你可以简单地传递一个 nullptr 作为检查参数以跳过检查。
从任务 4.2 开始，当多个线程同时更新一个元组及其元数据/版本链接时，你可能需要实现检查逻辑以检测写写冲突。

----

## 插入执行器-测试代码
- 测试文件：`test/txn/txn_executor_test.cpp`
```c
make txn_executor_test -j 8
./test/txn/txn_executor_test
```
- InsertTest
- InsertDeleteTest

----

## 插入执行器-注意点
1. 当一个元组正在被另一个元组修改时，只要没有提交，这个元组始终都能看到旧的值。
2. 难点是，当我们修改一个元组后，但是没有提交前，这个过程中我们需要去保留多个版本。
3. 什么时候会有提交时的写写冲突呢？
4. 当我们drop from table的时候，在堆表和系统表中的数据也删除了吗？如果我们查询一个已经删除的表，那么这些历史版本的数据存放在什么位置。
5. 搞清楚delete时的逻辑，以及seq-scan时，有没有通过版本链来判断可见性。



----

## 调试

----

## 3.2 提交-任务描述
一次只允许一个事务进入 `Commit` 函数，并且您应在事务管理器中使用 `commit_mutex_` 来确保这一点。在这个任务中，您需要在事务管理器中扩展 `Commit` 的实现，加入提交逻辑。您应当：

1. 获取提交互斥锁。
2. 获取提交时间戳（但不增加最后提交的时间戳，因为提交时间戳的内容在提交完成之前是不稳定的）。
3. 遍历此事务更改的所有元组（使用写集合），将基本元组的时间戳设置为提交时间戳。您需要在所有修改执行器（插入、更新、删除）中维护写集合。
4. 将事务设置为已提交状态，并更新事务的提交时间戳。
5. 更新最后提交的时间戳。

您应该已经在任务1中实现了上述大部分逻辑，并且需要添加遍历表的逻辑。 

----

## committed

<img style="margin: 0 auto;" src="../img/3-2-commit.png" width="600px" height="700px">


----

## 更新-原理1
1. 添加新undo log，链接旧的undo logs
2. 更新txn_mgr中的指向
3. 更新table heap中的内容
<hr>
<img style="margin: 0 auto;" src="../img/3-3-update.png" width="900px" height="700px">

----

## 更新-原理2
1. 每个更新操作最多一个undo log
2. 修改的字段，只增不减，多次修改取并集。
<hr>
<img style="margin: 0 auto;" src="../img/3-3-update-2.png" width="900px" height="700px">

----

## 删除-原理

- 左边第1列：table heap中的tuple
- 左边第3列及以后：undo log，历史版本的修改前的值

<hr>

<img style="margin: 0 auto;" src="../img/3-3-delete.png" width="800px" height="800px">


----

## 删除-写写冲突
1. tuple的时间戳是临时事务，且不是自己，有冲突，放弃删除。
2. tuple的时间戳是是提交事务，但是比自己的读时间戳还要大，说明是在自己事务发起后被提交的，有冲突，放弃删除。
3. tuple的时间戳是临时事务，且是自己，无冲突。

----

##  垃圾回收-原理

--

- 目标: 清理无效的undo log

--

- 如何判断undo log是否无效？

--

- txn1可以被gc，而txn2不可以被gc 

--

<img style="margin: 0 auto;" src="../img/3-4-garbage-collection.png" width="800px" height="800px">

----

## 垃圾回收-步骤

- 遍历所有tuple，遍历tuple的历史版本链
- 找到第一个undo_log.ts <= watermark的位置，之后的undo log都不再需要
- 对于还在undo log中被占用的事务，用一个哈希表标记一下
- GC时，对于不在哈希表中的事务且属于，committed或者aborted的事务，从事务表中删掉就完成了GC

---

# 任务#4: Primary Key Index

----

## Index Scan
在此时，你不需要实现 MVCC 索引扫描执行器。这是针对任务 4.2 及以上的内容。我们的测试用例将使用范围查询而不是相等查询，以避免调用顺序扫描到索引扫描规则，这样在你实现任务 4.1 时，顺序扫描将不会转换为索引扫描。

----


## mvcc
只依赖mvcc是无法做到可串行化的。
