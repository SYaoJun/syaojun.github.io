title: io_uring 与 NVMe：什么场景才能吃满硬件
+++++

# io_uring 与 NVMe
# 什么场景才能真正吃满硬件？

>> 姚军

---

# 一个反直觉的结论

----

## 同一块盘，两种引擎，结果相反

4K 随机读，队列深度 QD=1：

| 引擎 | IOPS | p99 延迟 |
|------|------|----------|
| 同步 pread | 基准 | 最低 |
| io_uring | 略低 | 略高 |

队列深度 QD=32：

| 引擎 | IOPS | p99 延迟 |
|------|------|----------|
| 同步 pread（多线程） | 受线程数限制 | 抖动大 |
| io_uring | <red>数倍提升</red> | 更稳定 |

--
io_uring 不是“更快的 IO”，是<red>“更省成本的批量提交”</red>。

---

# NVMe 的硬件特性

----

## 队列模型

- 最多 65535 个队列对（Queue Pair）。
- 每个队列深度最大 65536 条命令。
- 提交队列 SQ、完成队列 CQ 通过 doorbell 寄存器通知。

--
这意味着硬件天生支持<red>极深的并发</red>，问题是软件能不能喂饱它。

----

## 延迟量级

| 设备类型 | 随机读延迟 |
|----------|------------|
| 企业级 NVMe | 3 ~ 10 μs |
| 消费级 NVMe | 20 ~ 100 μs |
| SATA SSD | 100 ~ 500 μs |
| 机械盘 | 5 ~ 10 ms |

--
单次 IO 只要几微秒，<red>一次系统调用就可能比 IO 本身还贵</red>。

----

## 并行单元与写放大

- 闪存内部按 channel / chip / die / plane 并行。
- 写入必须先擦除，垃圾回收（GC）会产生额外写。
- 预留空间（OP）越多，GC 越从容，稳态写性能越好。

--
这解释了一个现象：<red>顺序写跑分很高，稳态随机写会掉到几分之一</red>。

----

## 4K 随机 vs 128K 顺序

| 模式 | 瓶颈 | 优化方向 |
|------|------|----------|
| 4K 随机 | IOPS、队列深度 | 提高并发、减少 syscall |
| 128K 顺序 | 带宽 | 大块传输、减少拷贝 |

--
所以“要不要上 io_uring”，先看你的负载属于哪一类。

---

# 传统 IO 路径的瓶颈

----

## 一次同步读发生了什么

1. 用户态陷入内核（syscall）。
2. 内核检查 page cache，未命中则构造块层请求。
3. 驱动把命令写入 SQ，敲 doorbell。
4. 进程睡眠等待完成。
5. 中断唤醒，数据拷贝回用户态。

--
一次 IO 至少两次上下文切换，加上一次数据拷贝。

----

## O_DIRECT 解决了什么

- 绕过 page cache，避免双份内存和拷贝。
- 但仍然是<red>一次 syscall 一次 IO</red>，无法批量提交。

----

## libaio 的局限

- 只支持 O_DIRECT，带缓冲的 IO 会退化为同步。
- `io_submit` 仍是系统调用，完成通知依赖轮询或 eventfd。
- 接口难用，错误处理复杂。

--
这就是 io_uring 出现的直接原因。

---

# io_uring 的机制

----

## 共享内存的双环

- SQ 和 CQ 通过 `mmap` 映射到用户态。
- 用户态直接写 SQE，不需要每次 syscall。
- 内核把完成结果写回 CQE，用户态直接读。

--
极端情况下（SQPOLL），提交完全不需要系统调用。

----

## 四个关键能力

| 能力 | 作用 |
|------|------|
| 批量提交 | 一次 `io_uring_submit` 提交多条命令 |
| 注册缓冲区 | 避免每次 IO 做页面锁定 |
| 注册文件 | 减少 fd 查找开销 |
| 链式操作 | 多条命令按顺序执行，如写 + fsync |

----

## 最小示例

```cpp
#include <liburing.h>

io_uring ring;
io_uring_queue_init(256, &ring, 0);

struct io_uring_sqe *sqe = io_uring_get_sqe(&ring);
io_uring_prep_read(sqe, fd, buf, 4096, offset);
io_uring_submit(&ring);

struct io_uring_cqe *cqe;
io_uring_wait_cqe(&ring, &cqe);
int ret = cqe->res;
io_uring_cqe_seen(&ring, cqe);
```

--
这是“能用”；要“吃满”，还得加上注册缓冲区和批量提交。

----

## SQPOLL 模式

```cpp
io_uring_queue_init(256, &ring, IORING_SETUP_SQPOLL);
```

- 内核线程持续轮询 SQ，用户态写入即被处理。
- 省掉 `io_uring_enter` 的开销。
- 代价：一个核被占住，且需要相应权限。

--

<red>只有 IO 足够密集时，轮询才划算。</red>低频场景用 SQPOLL 是浪费。

---

# 四种能发挥硬件特性的场景

----

## 场景一：高 QD 随机读

- 数据库索引查找、KV 点查。
- 特征：单次 4K~16K，QD 需要 32 以上。
- io_uring 优势最大：批量提交 + 深队列。

--
判断标准：<red>你的线程数 × 每线程并发是否已经打满设备 IOPS</red>。

----

## 场景二：WAL 批量写 + fsync

```cpp
// 写日志 + 刷盘，链式提交
sqe1 = io_uring_get_sqe(&ring);
io_uring_prep_write(sqe1, fd, buf, len, off);
sqe2 = io_uring_get_sqe(&ring);
io_uring_prep_fsync(sqe2, fd, IORING_FSYNC_DATASYNC);
sqe1->flags |= IOSQE_IO_LINK;   // 顺序执行
```

--
把“写 + fsync”合并成一次提交，减少往返，是 WAL 场景的常见优化。

----

## 场景三：每核一个 ring

- 每个工作线程独立 ring，避免共享 SQ 的竞争。
- 配合 `IORING_SETUP_SQ_AFF` 绑定核。
- 适合多核网关、代理、存储服务。

--

注意：多个 ring 共享同一块设备时，设备侧仍然是统一调度的，<red>ring 隔离不等于 IO 隔离</red>。

----

## 场景四：网络多路复用

- `IORING_OP_ACCEPT` 的 multishot 模式，一次提交持续接受连接。
- `IORING_OP_RECV` 的 multishot，持续收包。
- 适合高连接数的服务端。

--
这把“事件循环”从 epoll 的“通知 + 再 read”变成“直接投递读请求”。

----

## 反面场景：别硬上

| 场景 | 为什么不适合 |
|------|--------------|
| QD=1 的低延迟单次 IO | 提交开销占比高 |
| 顺序大块读且命中 page cache | 内核路径已经足够快 |
| 元数据密集（大量 open/stat） | 提升有限，复杂度高 |
| 内核版本过旧 | 功能和稳定性都不完整 |

---

# 怎么测：用数据说话

----

## fio 对比三种引擎

```bash
# io_uring
fio --name=randread --ioengine=io_uring --iodepth=32 \
    --bs=4k --rw=randread --direct=1 --filename=/dev/nvme0n1 \
    --runtime=60 --time_based

# libaio
fio --name=randread --ioengine=libaio --iodepth=32 \
    --bs=4k --rw=randread --direct=1 --filename=/dev/nvme0n1

# 同步
fio --name=randread --ioengine=psync --iodepth=1 \
    --bs=4k --rw=randread --direct=1 --filename=/dev/nvme0n1
```

--
一定要扫 QD：1、8、32、128、256，才能看出拐点。

----

## 看哪些指标

| 指标 | 含义 |
|------|------|
| IOPS | 吞吐能力 |
| p50 / p99 / p999 延迟 | 尾延迟是否可控 |
| CPU per IO | 每次 IO 消耗多少 CPU |
| 上下文切换次数 | `vmstat -w`、`pidstat -w` |

--
io_uring 的收益常常体现在<red>CPU per IO 下降</red>，而不只是 IOPS 上升。

----

## 三个容易踩的坑

1. **忘了注册缓冲区**：每次 IO 都做页面锁定，收益大打折扣。
2. **测了文件系统却没开 O_DIRECT**：page cache 把差异掩盖了。
3. **只看平均值**：尾延迟才是线上体验。

---

# 小结

----

## 四句话

1. NVMe 的硬件能力是“深队列 + 高并发”，软件要能批量喂给它。
2. io_uring 的本质是<red>共享内存提交 + 批量完成</red>，省的是 syscall 和拷贝。
3. 它在高 QD 随机 IO、批量写刷盘、多核网络服务里收益最大。
4. QD=1、顺序大块、元数据密集的场景，投入产出比很低。

--
> 下一节：把 io_uring 接进存储引擎，还要处理完成顺序、错误恢复和优雅退出。

---

# 练习

1. 用 fio 扫 QD=1/8/32/128，画出同步、libaio、io_uring 的 IOPS 曲线。
2. 写一个程序，用 io_uring 链式提交“写 4K + fsync”，对比分开提交的吞吐。
3. 注册缓冲区前后，CPU per IO 差多少？设计实验测量。
4. 为什么 SQPOLL 在低频场景反而更慢？
5. 多 ring 绑定不同核，为什么不一定能提高设备总吞吐？

---

# 谢谢
