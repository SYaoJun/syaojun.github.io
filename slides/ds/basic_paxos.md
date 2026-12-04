title: Basic Paxos算法
+++++


# Basic Paxos算法
>> 姚军


---

# 多节点如何对单个值达成共识？

----

## 前提条件
允许：

1. 允许消息丢失

2. 允许消息乱序

--

不允许：

1. 恶意消息 

----

## 达成一致有多难？
<img class="float-right" src="../img/pleaseset.jpg" width="400px" height="400px">

- 曾小贤：去吃火锅
- 关谷神奇：去看电影
- 吕小布：去酒吧
- 张伟：去打游戏
- 美嘉：去逛街


----

## 达成一致的简单办法

- 投票：遵从少数服从多数的原则。

--

</hr>
但是存在更新后数据不一致的问题：

--

A，B，C三个节点。同时进行以下操作：

- A，B: 更新了x = 101
- B，C: 更新了x = 102

如果客户端读取的是A，B，那么一个是101，一个是102，将无法确定x的值。


----

## basic paxos的基本思想
1. 多数派读写。（=> 避免单点故障）
2. 写前先读多数派。（=> 为了避免多个节点同时更新导致更新丢失）
3. 记录最后一次读取的ID，只允许这个ID做写入。（=>为了避免同时看见无人操作）

----

## 角色
1. 提议者（Proposer）
> 创建提案。（编号n，值v）

2. 接受者（Acceptor）
> 接受或者拒绝提议者提议的值。

3. 学习者（Learner） 
> 保存被接受提案的结果。

---

# basic paxos算法流程

----

## 阶段1：Prepare
- Proposer发送prepare(n)请求给所有Acceptor。
- Proposer询问所有Acceptor是否有人已经收到过提案<red>编号大于</red>的prepare(n)请求。如果没有，则承诺不再accept比当前提案编号小的提案，且返回已经accept过的<red>最大提案号</red>的提议值。否则，拒绝该提案。
- 注意：这里的accept是指阶段2的accept请求。
<hr>
<img style="margin: 0 auto;" src="../img/phase1.PNG" width="900px" height="700px">
----

## 阶段2：Accept
- 如果提议者收到来自大多数接受者对其准备请求（编号为 n）的响应，那么它会向这些接受者中的每一个发送一个编号为 n 且值为 v 的接受请求，其中 v 是响应中<red>提案编号最高</red>的提议的值，如果响应中未报告任何提议，则 v 可以是任何值。 
- 如果一个接受者收到一个编号为 n 的提议的接受请求，除非它已经对编号大于 n 的准备请求做出了响应，否则它将接受该提议。 
<hr>
<img style="margin: 0 auto;" src="../img/phase2.PNG" width="900px" height="700px">

----

## 提案者的流程
- prepare(n)请求大多数acceptor的响应
- accept(n, v)请求大多数acceptor的响应

```python
    --- Paxos Proposer --- 	
     1	proposer(v):
     2    while not decided:
     2	    choose n, unique and higher than any n seen so far
     3	    send prepare(n) to all servers including self
     4	    if prepare_ok(n, na, va) from majority:
     5	      v' = va with highest na; choose own v otherwise   
     6	      send accept(n, v') to all
     7	      if accept_ok(n) from majority:
     8	        send decided(v') to all
```

----

## 接受者的流程
```python
    --- Paxos Acceptor ---
     9	acceptor state on each node (persistent):
    10	 np     --- highest prepare seen
    11	 na, va --- highest accept seen
    12	acceptor's prepare(n) handler:
    13	 if n > np
    14	   np = n
    15	   reply prepare_ok(n, na, va)
    16   else
    17     reply prepare_reject
    18	acceptor's accept(n, v) handler:
    19	 if n >= np
    20	   np = n
    21	   na = n
    22	   va = v
    23	   reply accept_ok(n)
    24   else
    25     reply accept_reject
```

----

## 总结
1. 两轮RPC
2. 确定一个值
3. 一个值确定后不能被修改
4. 提案编号唯一且单调递增

---

# 谢谢

>希望本视频对您有所帮助，如果喜欢请点赞，谢谢！