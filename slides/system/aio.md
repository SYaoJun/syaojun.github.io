title: 实用系统编程-异步I/O
+++++

# 实用系统编程-异步I/O
> 姚军


---

## 大纲
- 非阻塞I/O
- I/O多路复用epoll
- libaio
- Boost.Asio
- promise/future(C++11)
- async/await(Rust)
- io_uring
- 协程(C++20)


---

## 关于I/O的一些问题
- 同步、异步与阻塞、非阻塞的有什么联系？
- 什么是reactor/proactor模型？
- I/O应该由专用的I/O线程执行还是由每个工作线程执行？
- 应该使用哪个I/O API(pread/pwrite/libaio/io_uring)?
- 是否需要依赖SPDK？

---

# 非阻塞I/O-需求与实现

----

## 服务端（单线程）

```c
while (true) {
    int clientSocket = accept(serverSocket, NULL, NULL);
    size_t connId = connCount++;
    echo(clientSocket, connId);
 }
```
--
- Client 1: 请求建立连接
--
- Client 1: 连接建立成功，并sleep 24h
--
- Client 2: 请求建立连接
--
- ...
--
- 旧客户端未执行完时可能会阻塞新的客户端建立连接。


----

## 服务端（多线程）

- 使用线程池，建立连接后让线程池进行调度。

```c
while (true) {
    int clientSocket = accept(serverSocket, NULL, NULL);
    size_t connId = connCount++;
    pool.schedule([clientFd, connId]{
        echo(clientSocket, connId);
    });
}
```

--
- 当连接变多之后，线程上下文切换的开销占比增加。

----

## 思考🤔
--
- 线程很好。
--
- 但不能太多。
--
- 需求：既要高并发，又要低开销。

----


## 非阻塞I/O
- 慢速系统调用（阻塞）
    - read()
    - accept()
- 当没有数据到达时，这些函数保持阻塞。
- 非阻塞I/O是一种I/O操作模式，在这种模式下，I/O操作不会使调用线程阻塞，而是立即返回。
--
- 这让我们有机会使用单线程来实现I/O的并发！


----

## 非阻塞I/O的实现

```c
static void configureAsNonblocking(int fd) {
 fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) | O_NONBLOCK);
}
```

--

- 优点
    1. **提高并发性能**：非阻塞I/O允许程序在等待I/O操作完成的同时继续执行其他任务，从而提高了系统的并发性能。
    2. **减少资源浪费**：在非阻塞I/O模式下，线程不会因为等待I/O操作而被阻塞，从而减少了资源的浪费。

----


## 非阻塞I/O-示例代码
- 同时处理两个客户端

```c
while (client1StillSending || client2StillSending) {
    if (client1StillSending) {
            client1StillSending = receiveFromFd(client1, "CLIENT 1");
        if (!client1StillSending) {
            close(client1);
        }
    }
        if (client2StillSending) {
            client2StillSending = receiveFromFd(client2, "CLIENT 2");
        if (!client2StillSending) {
            close(client2);
        }
    }
 }
```

----

## 非阻塞I/O-示例代码（续）
- 在这个示例中，我们使用`O_NONBLOCK`标志以非阻塞模式打开文件。如果没有数据可供读取，`read`函数将返回-1，并将`errno`设置为`EAGAIN`或`EWOULDBLOCK`，表示当前没有数据可供读取。

```c
static bool receiveFromFd(int fd, const char *clientName) {
    size_t numRead = read(fd, buf, sizeof(buf));
    if (numRead == 0) {
        // client closed the connection
        return false;
    } else if (numRead == -1) {
        if (errno == EAGAIN || errno == EWOULDBLOCK) {
            return true;
        } else {
            perror("read");
            return false;
            }
    }
}
```


----

## 总结

- 非阻塞的思想是异步编程的基础
- 同步约等于阻塞
- 异步约等于非阻塞

---

# 《实用系统编程》-异步I/O
> 第2讲：I/O多路复用-epoll

>> 姚军

----

## 回顾：非阻塞I/O的实现
- 设置文件描述符为非阻塞模式，可以使多个客户端同时在一个线程中处理各自的业务。

--

```c
static void configureAsNonblocking(int fd) {
 fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) | O_NONBLOCK);
}
// 读取数据时，如果数据不可用，根据错误码来判断
while(1){
    size_t numRead = read(fd, buf, sizeof(buf));
    if (errno == EAGAIN || errno == EWOULDBLOCK) {}
    else{ break;}
}
```
--
- 通过fcntl()设置I/O模式为非阻塞
- 通过errno来判断数据是否可用

----

## 非阻塞I/O存在什么问题？🤔

- 轮询开销：
    - 程序需要忙等，反复调用 read()，直到数据可用。
--
- 复杂性：
    - 非阻塞 I/O 需要处理各种错误条件和状态检查，增加了代码的复杂性。

--
- 上下文切换：
    - 非阻塞 I/O 需要频繁检查 I/O 操作状态，可能会增加上下文切换的次数。

----

# 非阻塞I/O通常与I/O多路复用技术结合实现高并发处理⭐️

----

## I/O多路复用技术
- 什么是I/O多路复用技术？
--
- 为什么要引入I/O多路复用技术？
--
- 如何使用I/O多路复用技术？


----

## 什么是I/O多路复用技术？
- select
    - 跨平台，支持Windows
- poll
    - Linux/BSD/MacOS
- epoll 
    - Linux

----
## 为什么要引入I/O多路复用技术？

- 使程序能同时处理多种独立事件。
    - 网络客户端发起连接请求
    - 用户在键盘上键入命令行
--
- 代替应用程序监控I/O是否可用。
    - 只有在一个或多个I/O事件发生后，才将控制返回给应用程序，节省CPU开销。
----

## 如何使用I/O多路复用技术-epoll？
- select在CSAPP中有详细讲解
```sh
# 查看头文件和相关函数API
man epoll
```
- 创建内核事件表
- 注册事件
- 等待事件
```c
int epoll_create(int size);
int epoll_ctl(int epfd, int op, int fd, struct epoll_event *event);
int epoll_wait(int epfd, struct epoll_event *events, int maxevents, int timeout);
```

----

## 总结：I/O多路复用的优劣
- 优点
    - 运行在单一进程上下文中的，每个逻辑流都能访问该进程的全部地址空间。

- 缺点
    - 编码复杂。
    - 不能充分利用多核处理器

----

## 下期：为什么多路复用要与非阻塞I/O结合？

- 技术交流群和公众号

<img class="float-left" src="img/group.JPG" style="height:600px;max-width:500;width:50%;" />
<img class="float-right" src="img/vx_gzh.JPG" style="height:540px;max-width:500;width:50%;"/>


---

# 《实用系统编程》-异步I/O
> 第5讲：基于glibc的异步I/O

>> 姚军

----

## 大纲
- 非阻塞I/O
- I/O多路复用-select/poll/epoll
- 基于glibc异步I/O👈👈👈
- 基于libaio的异步I/O
- Boost.Asio-C++
- promise/future(C++11)
- async/await(Rust)
- io_uring-Linux 5.1
- 协程(C++20)

----

# 理论篇

----

## 为什么需要异步I/O
- 使CPU和I/O交叠，充分利用两者提高吞吐率。

--

- 异步I/O的实现方式：发起I/O后，并不等待I/O执行结束，直接执行其他操作。
    - 过段时间后来查询I/O请求完成情况。
    - I/O请求完成后自动回调进行通知。

--

- Linux的AIO有多种实现：
    - 基于glibc的👈
    - 基于Linux内核的libaio
----

## glibc如何实现的异步I/O
- 多线程模型
--
- 在用户态维护了一个<red>请求队列</red>
--
- 用开启新的线程以<red>同步</red>的方法来处理积压在队列中的I/O请求
--
<div align=center> <img src="img/glibc_aio.png" width="400" height="350" ></div>

----

##  glibc异步I/O接口
| 函数 | 功能 | 原型 |
| --- | --- | --- |
| aio_read | 请求异步读操作 | int aio_read(struct aiocb *aiocbp); |
| aio_error | 检查异步请求的状态 | int aio_error(const struct aiocb *aiocbp); |
| aio_return| 获得完成的异步请求的返回状态| ssize_t aio_return(struct aiocb *aiocbp); |

--
- 其他API
```
aio_cancel(2)
aio_suspend(2)
aio_write(2)
aio(4)
```
----

## aiocb结构
```c
#include <aio.h>
struct aiocb {
    int             aio_fildes;     /* File descriptor */
    off_t           aio_offset;     /* File offset */
    volatile void  *aio_buf;        /* Location of buffer */
    size_t          aio_nbytes;     /* Length of transfer */
    int             aio_reqprio;    /* Request priority offset */
    struct sigevent aio_sigevent;   /* Signal number and value */
    int             aio_lio_opcode; /* Operation to be performed */
};
```
--
```c
struct aiocb cb;
memset(&cb, 0, sizeof(cb));
cb.aio_nbytes = 100;
cb.aio_fildes = fd;
cb.aio_offset = 0;
char buffer[100];
cb.aio_buf = buffer;
```

----
## glibc异步I/O
- 3种使用方式
    - 轮询
    - 信号机制
    - 回调函数

----

## glibc异步I/O-轮询
```c
int ret = aio_read(&my_aiocb);
if (ret < 0) perror("aio_read");
while (aio_error(&my_aiocb) == EINPROGRESS){continue;}
if ((ret = aio_return(&my_iocb)) > 0) {
    /* 获得异步读的返回值 */
} else {
    /* 读失败，分析errno */
}
```
--
- aio_error()返回值:
    - EINPROGRESS：说明请求尚未完成。
    - ECANCELED：说明请求被应用程序取消了。
    - -1：说明发生了错误，具体错误原因由errno记录。
    - 0： I/O请求成功完成

----

## glibc异步I/O-信号机制

```c
// 注册信号
struct sigaction sa;
sa.sa_flags = SA_SIGINFO;
sa.sa_sigaction = signal_handler;
sigaction(SIGUSR1, &sa, NULL);
// 在结构体中设置信号处理机制
aio_req.aio_sigevent.sigev_notify = SIGEV_SIGNAL;
aio_req.aio_sigevent.sigev_signo = SIGUSR1;
aio_req.aio_sigevent.sigev_value.sival_ptr = &aio_req;
// 信号处理函数
void signal_handler(int signo, siginfo_t *info, void *context) {
    struct aiocb *req = (struct aiocb *)info->si_value.sival_ptr;
    if (aio_error(req) == 0) {
        int bytes_read = aio_return(req);
        printf("Read %d bytes: %s\n", bytes_read, (char *)req->aio_buf);
    } else {perror("aio_error");}
}
```

----

## glibc异步I/O-回调函数

```c
// 注册回调函数
aio_req.aio_sigevent.sigev_notify = SIGEV_THREAD;
aio_req.aio_sigevent.sigev_notify_function = aio_completion_handler;
aio_req.aio_sigevent.sigev_notify_attributes = NULL;
aio_req.aio_sigevent.sigev_value.sival_ptr = &aio_req;
// 回调函数
void aio_completion_handler(sigval_t sigval) {
    struct aiocb *req = (struct aiocb *)sigval.sival_ptr;
    if (aio_error(req) == 0) {
        int bytes_read = aio_return(req);
        printf("Read %d bytes: %s\n", bytes_read, (char *)req->aio_buf);
    } else {
        perror("aio_error");
    }
}
```

----

# 实践篇

----

- 练习1：使用glibc异步I/O的<red>回调函数</red>读取文件


---

# 实用系统编程-异步I/O
> 第6讲：基于Linux内核的异步I/O-libaio

>> 姚军

----

## 大纲
- 非阻塞I/O
- I/O多路复用-select/poll/epoll
- 基于glibc异步I/O
- 基于libaio的异步I/O👈👈👈
- Boost.Asio-C++
- promise/future(C++11)
- async/await(Rust)
- io_uring-Linux 5.1
- 协程(C++20)

----

## 回顾：glibc AIO
- 在用户态使用多线程模型模拟异步I/O
- 提供三种方式执行I/O请求
    - 轮询
    - 信号机制
    - 回调函数
--
- 缺点：
    - glibc性能相对于libaio和io_uring不高
    - glibc有BUGS

----
## 基于libaio的异步I/O
- libaio由Linux内核实现（Linux 2.6开始）
- libaio需要以O_DIRECT方式打开文件
- Ubuntu安装libaio
```c
sudo apt-get install libaio-dev
```
--
- libaio适用场景
    - 文件系统
    - 网络编程
    - 数据库系统

----

## libaio API

- 头文件
```c
#include <linux/aio_abi.h>  
```
- 核心API
```c
// 初始化一个异步I/O上下文
int io_setup(unsigned nr_events,  aio_context_t *ctxp);
// 销毁异步I/O上下文
int io_destroy(aio_context_t ctx);
// 提交异步I/O操作
int io_submit(aio_context_t ctx,  long nr,  struct iocb *cbp[]);
// 取消I/O操作
int io_cancel(aio_context_t ctx,  struct iocb *,  struct io_event *result);
// 获取完成的异步I/O事件
int io_getevents(aio_context_t ctx, long min_nr, long nr, struct io_event *events, struct timespec *timeout);
```

----

## IO控制结构体iocb
```c
struct iocb {
    __u64   aio_data;
    __u32   PADDED(aio_key, aio_rw_flags);
    __u16   aio_lio_opcode;
    __s16   aio_reqprio;
    __u32   aio_fildes;
    __u64   aio_buf;
    __u64   aio_nbytes;
    __s64   aio_offset;
    __u64   aio_reserved2;
    __u32   aio_flags;
    __u32   aio_resfd;
};
```
--
```c
struct iocb io;   
io_prep_pread(&io, fd, buffer, BUFFER_SIZE, 0);
ret = io_submit(ctx, 1, &io);
```

----

## 如何使用libaio:一个简单的demo
```c
int main(){
    io_context_t ctx;  
    struct iocb io;    
    struct io_event events[1]; 
    int ret = io_setup(128, &ctx);  // 最大处理128个事件
    fd = open("testfile.txt", O_RDONLY|O_DIRECT);
    io_prep_pread(&io, fd, buffer, BUFFER_SIZE, 0);  
    io.data = buffer;  // 获取结果的buff
    ret = io_submit(ctx, 1, &io);
    ret = io_getevents(ctx, 1, 1, events, NULL);
    printf("Read data: %.*s\n", BUFFER_SIZE, 
            (char *)events[0].data);
    close(fd);
    io_destroy(ctx);
}
```

----

## 在数据库系统使用libaio
<div align=center> <img src="img/leanstore_libaio.png" width="600" height="350" ></div>


----

## 总结-labaio
- 优点
    - 非阻塞 I/O 提高并发性
    - 对于大文件，长I/O特别有用
--
- <red>缺点</red>
    - libaio限制了文件的打开方式必须是O_DIRECT，绕过了Page Cache，需要自己管理Page刷新时机
    - 编码和调试复杂
    - 低并发，简单I/O会导致资源过度消耗
--
- 应用
    - MySQL
    - Leanstore
    - Ceph
    - NGINX

----

## protobuf
- 序列化和反序列化更快
- 压缩后传输

----

## 为什么protobuf的序列化和反序列速度更快？相对于谁而言？


# 理论篇



----

# 实践篇

----
## 练习：实现一个shell


## 异步I/O
- Socket I/O
    - epoll + 非阻塞
- 文件 I/O
    - glibc AIO
    - libaio
--
- 既支持Socket I/O也支持文件 I/O
    - io_uring
    - Boost.Asio



# 实用系统编程-异步I/O
> 第7讲：Direct I/O

>> 姚军

----

----

## 大纲
- 第1讲：非阻塞I/O
- 第2讲：I/O多路复用-epoll
- 第3讲：epoll与非阻塞I/O
- 第4讲：select与非阻塞I/O
--
- 第5讲：基于glibc异步I/O
- 第6讲：基于libaio的异步I/O
- 第7讲：Direct I/O
- 第8讲：io_uring

----

## 回顾：基于Linux内核的AIO
- 必须使用O_DIRECT模式打开文件
- 适合大量文件读取

```c
int ret = io_setup(128, &ctx);  
fd = open("testfile.txt", O_RDONLY|O_DIRECT);
io_prep_pread(&io, fd, buffer, BUFFER_SIZE, 0);  
io.data = buffer;  
ret = io_submit(ctx, 1, &io);
ret = io_getevents(ctx, 1, 1, events, NULL);
```

----

## Page Cache
- 文件缓存：以页面为单位对文件进行缓存。
<div align=center> <img src="img/linux_io_stack.png" width="400" height="350" ></div>


----

## Buffer I/O
- 数据会先被复制到内核的缓冲区，再从内核的缓冲区复制到应用程序的用户地址空间
- 优点：
    - 减少I/O次数

- 缺点：
    - 数据在Page Cache和用户空间进行多次复制
----

## Direct I/O

- 在open()开发文件时设置O_DIRECT参数
- 对于文件的操作不经过Page Cache，应用程序和磁盘直接做数据交换
--
- 优点：
    - 自主控制数据的落盘时机
    - 通过减少内核缓冲区和用户空间的数据复制次数，降低文件读/写时所带来的CPU负载能力及内存带宽的占用率。
--
- 缺点
    - 对齐约束
    - 有的系统不支持Direct I/O
> 不经过内核缓冲区直接进行磁盘的读/写，必然会引起阻塞，因此通常Direct I/O与AIO（异步I/O）一起使用

## 对齐约束
> 不对齐，可能导致性能下降，甚至I/O执行失败。
--

- 内存缓冲区对齐。
```c
void* buffer;
posix_memalign(&buffer, 4096, buffer_size); // 以 4 KB 对齐分配缓冲区
```

--

- 文件偏移对齐。 
    - 使用 lseek() 时，偏移量应该是块大小的整数倍。
-- 
- 块设备对齐。

----

## 如何使用Direct I/O
```
#define _GNU_SOURCE    /* Obtain O_DIRECT definition from <fcntl.h> */
#include <fcntl.h>
```

--
- [demo code](https://github.com/SYaoJun/System/)

----

## 同步刷盘
- O_SYNC：在open()打开文件时，设置flags参数为O_SYNC表示每次Write调用都会等待数据和元数据落盘之后才返回给调用者。
--
- O_DSYNC：只等待数据部分写入落盘，而不会关心元数据是否还有未落盘的数据。
--
- fsync()：确保数据和元数据都被写入磁盘。
--
- fdatasync()：只确保数据被写入磁盘。
--
- fflush()：将用户空间缓冲区刷新到Page Cache，只能对stdout和stderr使用，不能对stdin使用。

----

## 总结

---

# 实用系统编程
> 第8讲：io_uring

>> 姚军

----

## io_uring原理



----

## 如何使用liburing
- 开源代码：
    - [axboe/liburing](https://github.com/axboe/liburing)
--
- 安装:ubuntu 22.04
```sh
sudo apt install liburing-dev
```
--
- [demo code](https://github.com/SYaoJun/System/)
- 编译
```c
gcc io_uring_example.c -luring
```

---

# 实用系统编程
> 第1讲：NVMe SSD

>> 姚军

---

# 实用系统编程
> 第9讲：分布式协议

>> 姚军
## 分布式系统的问题
- 网络不可靠
- 节点可能故障
- 无全局时钟

## 无全局时钟
- 多个操作执行顺序混乱
- NTP网络时间协议
- 逻辑时钟：构造一个递增的序列为事件排序
- ID回卷：分布式ID，根据机器，时间戳，随机数生成一个ID
- 网络异常：
    - 网络分区
    - 网络延迟
    - 网络拥塞
    - 节点故障
----
## CAP理论
----
## 数据一致性
- 线性一致性（强一致性）
- 因果一致性
- 最终一致性

----

## 分布式协议
- 2PC
- Paxos
    - Basic
    - multi
    - disk 
- Raft

----
## 高可用
- HA：在预定的时间内持续可用或快速恢复服务的能力
- RTO：故障后恢复到正常服务的时间。
- 心跳检测