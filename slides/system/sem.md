title: 实用系统编程-信号与系统调用
+++++

# 实用系统编程
> 系统调用

---

## 关键问题
- CTRL+C有什么用？
- CTRL+D表示什么？

----

## 操作如何将资源虚拟化？
- CPU
- 内存
- 磁盘
- 网络


----

## 关键问题
- 内存是什么？是一个字节数组。


## 信号
- API
    - sem_init()
    - sem_post()
    - sem_wait()

---

## 什么是内核？
- 管理资源（内存，CPU，磁盘）
- 给应用提供调用的接口

## OS
- 微内核(Micro kernel)：ChCore
- 宏内核（monolithic kernel）：Linux

## ChCore
- Arm
> 重复造轮子：能否实现一个操作系统是基于RISC-V

---

## 系统调用
- write()/read()不是系统调用，而是libc的wrapper。

----
## 执行系统调用：中断
- interrupt vector: syscall
- syscall table: sys_read()/sys_write()

----

## 执行系统调用：指令
- syscall on assembly code
- directly go to syscall table


## ABI: Applications Binary Interface
- 给操作系统和编译器的接口

## 本周的任务
- 编程练习题