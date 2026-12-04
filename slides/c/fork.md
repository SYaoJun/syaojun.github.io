title: fork() 的常见误解
+++++

# 面试官😓：
# 你们老师就是这样教的fork()？
<div align=center> <img src="img/fork_panda.jpg" width="300" height="300" ></div>


---


<div align=center> <img src="img/fork_question.png" width="700" height="700" ></div>


---

## 改写代码

--

```c
fork();
printf("Hello\n");
fork();
printf("Hello\n");
```

--

- 如何直观地分析进程数量和行为呢？

--

<div align=center> <img src="img/fork_your_meanning.jpg" width="300" height="300" ></div>

---

## 进程图

--

- 横线表示一个进程的生命线

--

- 遇到fork()就分叉出一个新进程


--


<div align=center> <img src="img/fork_graph.png" width="450" height="450" ></div>




---

# 你的答案是什么?


---

## 因为题目描述有问题！

--

- Hello<red>最多</red>打印几次?

--

- Hello<red>最少</red>打印几次?



---



## 缓存与刷新
--

- 由于fork()时，父进程还未刷新，而子进程又拷贝了父进程的缓冲区，所以出现了多次打印。

--

- fflush()可以强制刷新缓冲区。

--

- setvbuf()可以设置无缓冲。

--

```
setvbuf(stdout, NULL, _IONBF, 0);
setbuf(stdout, NULL);
fflush(stdout);  // 刷新缓冲区
```

---

# 扩展

- 下面的代码最多打印多少个G?

--

<div align=center> <img src="img/fork_2024.png" width="800" height="800" ></div>

---

## 其他

```bash
export LD_PRELOAD=/usr/lib/coreutils/libstdbuf.so
export _STDBUF_O=0
```

---

# 什么情况下会产生SIGPIPE?

- 往已经关闭的管道中写入数据。
--

- 向没有打开读端的管道写入数据

--

- 向已经关闭的管道或套接字写入数据：如果一个进程向一个已经关闭的管道或套接字写入数据，系统会产生 SIGPIPE 信号。