title: C++11 条件变量
author:
  name: 姚军
  url: https://ics.nju.edu.cn/~jyy/

departments:
  - name: 知识星球：趣用编程
    url: https://www.nju.edu.cn/main.htm,
    img: ./img/tom.jpg

  - name: B站：我不是匠人
    url: https://cs.nju.edu.cn/main.htm,
    img: ./img/head.jpg
+++++

# C++11 条件变量

> 从面试题到 futex：wait / notify 的语义、正确写法与翻车现场

----

## Overview

本次课回答的问题

+ **Q1** (Why): 为什么需要条件变量？忙等到底错在哪？
+ **Q2** (What): `wait` 的语义是什么？为什么必须配锁？
+ **Q3** (How): 怎么写对，又怎么在面试里答对？

<hr>

主要内容

+ 语义与三条铁律
+ 生产者-消费者 / 阻塞队列 / 交替打印
+ 十种工程翻车写法
+ futex 层的实现原理与一个教学版实现
+ C++20 之后的替代品

---

# 从忙等到条件变量

----

## 先看一段"能跑但有病"的代码

```cpp
std::atomic<bool> ready{false};
int data = 0;

void worker() {
    while (!ready.load()) { /* 自旋空转 */ }
    use(data);
}
```

- 逻辑上没错，但你用一整个 CPU 核在"等"
- 自旋次数、等待时长、线程数，三者一乘就是灾难

----

## 忙等错在哪

--
- **CPU 空转**：等待越久浪费越多，机器看起来"很忙"，其实什么也没干
--
- **不可让出**：线程被钉在 CPU 上，同核的其他线程只能排队
--
- **优先级反转**：低优先级线程占着核自旋，高优先级线程永远等不到
--
- **靠运气正确**：`atomic` 救了内存序，换成普通 `bool` 就是未定义行为
--
- 操作系统早就给了答案：**睡在一个队列上，事件发生时被叫醒**

----

## 同步原语的分工

| 原语 | 有"记忆"吗 | 典型用途 |
| --- | --- | --- |
| 互斥量 mutex | 有（锁的状态） | 保护临界区 |
| 条件变量 condvar | **无** | 等某个条件成立 |
| 信号量 semaphore | 有（计数） | 资源配额、事件通知 |

<hr>

- 条件变量**不保存任何状态**：通知时没人等，通知就丢了
- 所以"条件"必须由你自己的变量记录，并用同一把锁保护
- 这句话是后面所有 bug 的总根源

---

# 条件变量的语义

----

## 只有三个动作

```cpp
#include <condition_variable>
#include <mutex>

std::mutex mtx;
std::condition_variable cv;

void waiter() {
    std::unique_lock<std::mutex> lk(mtx);
    cv.wait(lk, [] { return /* 条件 */; });   // 不成立就睡
    // 走到这里：持有锁，且条件成立
}

void notifier() {
    { std::lock_guard<std::mutex> lk(mtx); /* 改状态 */ }
    cv.notify_one();                          // 叫醒一个
}
```

- `wait` / `notify_one` / `notify_all`，就这么多
- 没有 `try_wait`、没有"查一下条件成不成立"，故意不给

----

## wait 到底做了什么

`cv.wait(lk)` 等价于下面三步，**三步之间的原子性由内核保证**：

1. `lk.unlock()` —— 释放用户锁
2. 把当前线程挂到 cv 的等待队列，睡眠
3. 被唤醒后 `lk.lock()` —— 重新拿回锁

<hr>

- 第 1、2 步之间不允许任何通知"挤进去"，否则线程就永久睡死
- 用户态做不到"解锁 + 睡眠"的原子性，所以必须有 `futex` 兜底
- 返回前一定会重新持有锁 → 醒来第一件事是**检查条件**，而不是直接干活

----

## 为什么参数是 unique_lock

```cpp
std::unique_lock<std::mutex> lk(mtx);
cv.wait(lk);          // OK

std::lock_guard<std::mutex> g(mtx);
// cv.wait(g);        // 编译不过：wait 需要能反复加解锁
```

--
- `wait` 要在等待期间解锁、醒来后加锁，只有 `unique_lock` 能提供
- `lock_guard` 的生命周期和锁绑定，做不到"中途松手"
- cv 不拥有锁，锁由调用者给：库没法替你决定该保护哪个状态
- 附加要求：`lk` 必须已经持有锁，且同一个 cv 的所有等待者用**同一把** mutex，否则 UB

----

## 谓词版本 = while 循环

标准库的谓词重载没有任何魔法，就是这么展开的：

```cpp
template <class Predicate>
void wait(std::unique_lock<std::mutex>& lk, Predicate pred) {
    while (!pred()) {
        wait(lk);        // 醒来后重新检查，不满足就继续睡
    }
}
```

<hr>

- 谓词**始终在持锁状态下被调用**（等待前一次、醒来后一次）
- 所以要记住：`wait(lk)` 返回不代表条件成立，`wait(lk, pred)` 返回才成立

----

## 三条铁律

1. **同一个条件**的所有等待者和修改者，必须用**同一把锁**保护
2. **检查条件**必须在循环里（`while` 或谓词版本），因为存在虚假唤醒
3. **修改条件**必须在锁内，`notify` 放锁内锁外都行

<hr>

- 违反 1：数据竞争 + 丢失唤醒（下面有完整翻车案例）
- 违反 2：醒来发现条件不成立，读到空队列、空指针
- 违反 3：编译器把谓词提到循环外，或者通知早于状态可见

---

# 正确用法

----

## 阻塞队列：标准模板

```cpp
template <typename T>
class BlockingQueue {
public:
    void push(T value) {
        {
            std::lock_guard<std::mutex> lk(mtx_);
            queue_.push(std::move(value));
        }                          // 先解锁
        not_empty_.notify_one();    // 再通知
    }

    T pop() {
        std::unique_lock<std::mutex> lk(mtx_);
        not_empty_.wait(lk, [this] { return !queue_.empty(); });
        T value = std::move(queue_.front());
        queue_.pop();
        return value;               // lk 析构自动解锁
    }

private:
    std::mutex mtx_;
    std::condition_variable not_empty_;
    std::queue<T> queue_;
};
```

- 注意 `return` 前**不要**手动 `notify`，`lk` 析构解锁更安全

----

## 有界队列：一个条件一个 cv

```cpp
void push(T value) {
    std::unique_lock<std::mutex> lk(mtx_);
    not_full_.wait(lk, [this] { return queue_.size() < cap_; });
    queue_.push(std::move(value));
    lk.unlock();
    not_empty_.notify_one();
}

T pop() {
    std::unique_lock<std::mutex> lk(mtx_);
    not_empty_.wait(lk, [this] { return !queue_.empty(); });
    T value = std::move(queue_.front());
    queue_.pop();
    lk.unlock();
    not_full_.notify_one();
    return value;
}
```

--
- **两个条件、两个 cv**：共用一个 cv 配 `notify_one`，很可能唤醒"等错方向"的线程
- 对称地看：push 只可能让 not_empty 成立，pop 只可能让 not_full 成立，各通知各的

----

## 优雅关闭：别让线程睡死在出口

```cpp
class Worker {
public:
    void run() {
        while (true) {
            std::unique_lock<std::mutex> lk(mtx_);
            cv_.wait(lk, [this] { return stop_ || !tasks_.empty(); });
            if (stop_ && tasks_.empty()) return;       // 退出条件
            auto task = std::move(tasks_.front());
            tasks_.pop();
            lk.unlock();                               // 干活不持锁
            task();
        }
    }

    void stop() {
        { std::lock_guard<std::mutex> lk(mtx_); stop_ = true; }
        cv_.notify_all();
    }

    ~Worker() {
        stop();
        if (th_.joinable()) th_.join();   // 先 join，再析构成员
    }

private:
    std::mutex mtx_;
    std::condition_variable cv_;
    std::queue<std::function<void()>> tasks_;
    bool stop_{false};
    std::thread th_;
};
```

- 析构顺序：**置停止标志 → 广播 → join → 成员析构**，反了就是 UB

---

# 面试高频

----

## Q1：为什么 wait 必须和 mutex 一起用？

--
因为条件变量**没有记忆**：它只负责"睡"和"叫醒"，不记录"条件是否成立"。

--
条件是你自己的变量（`queue_`、`ready_`、`stop_`），必须用锁保护：

--
- 读条件要加锁，否则是数据竞争
- "读条件"和"进入睡眠"必须原子完成，否则中间插进一次 `notify` 就永久睡死

--
所以接口设计成"你把锁交给我"，`wait` 才有机会做**持锁检查 + 原子解锁并睡眠**。

----

## Q2：为什么必须用 while / 谓词？

--
三个互相独立的原因：

1. **虚假唤醒**：标准明确允许 `wait` 在没有通知时返回
2. **通知被抢**：`notify_all` 唤醒 10 个消费者，只有 1 个真拿到数据，另外 9 个必须回去睡
3. **条件会变回去**：从醒来到拿到锁之间，别的线程可能又把队列清空了

--
```cpp
// ✗ 教科书级错误
if (queue_.empty()) cv.wait(lk);
auto item = queue_.front();   // 队列可能还是空的
```

--

- 谓词版本 `wait(lk, pred)` 一次解决上面三个问题

----

## Q3：notify 该不该持锁？

```cpp
// A：锁内通知
{
    std::lock_guard<std::mutex> lk(mtx);
    ready_ = true;
    cv.notify_one();      // 被唤醒者醒来立刻抢锁 → 大概率抢不到，再睡一次
}

// B：锁外通知
{
    std::lock_guard<std::mutex> lk(mtx);
    ready_ = true;
}
cv.notify_one();          // 醒来就能拿到锁
```

--
- **正确性**：两者都对，前提是状态在锁内改、谓词在锁内读
- **性能**：锁外通知减少"醒来又睡"的抖动，是推荐写法
- 老版本 glibc 在持锁 notify 时用 requeue 直接把锁转交（wait morphing），所以"持锁更快"的说法来自那里
- 锁外通知的唯一注意点：`cv` 本身还得活着（别让对象在这两步之间析构）

----

## Q4：notify_one 唤醒的是哪一个？

--
- 标准**不做任何保证**，只说"唤醒某一个等待者"
- glibc 的实现偏向最早进入等待的那一组，但这不是契约
- 为什么不规定 FIFO？维护严格队列代价高，而且对正确性毫无帮助

--
推论：

--
- 不能依赖"先等的先被唤醒"来实现公平性、优先级
- 需要"精确唤醒某一类等待者" → 用多个 cv，而不是在一个 cv 上堆条件
- `notify_one` 时没人等 → 什么也不发生，通知直接蒸发（因为没有记忆）

----

## Q5：条件变量 vs 信号量 vs 事件

| | 有记忆 | 能等"任意条件" |
| --- | --- | --- |
| mutex | 是 | 否 |
| condvar | 否 | 是（谓词随便写） |
| semaphore | 是（计数） | 否（只能等计数） |
| latch / barrier | 是 | 否 |

--
- "先通知、后等待"也能正常工作 → 需要**有记忆** → 选信号量 / latch
- 条件由多个变量组合而成 → 选条件变量
- 想两者兼得：cv + 一个 `bool`，让 `bool` 充当记忆

----

## Q6：能不能用 atomic + 自旋代替？

--
- 等待时间 < 一次上下文切换（约 1~5 μs）→ 自旋更快
- 等待时间不可控 → 自旋烧 CPU，线程一多直接把机器拖死

--
C++20 给了折中方案：`std::atomic<T>::wait / notify_*`

```cpp
std::atomic<int> state{0};

// 等待方
state.wait(0);            // 值仍是 0 就睡；内核 futex 实现，无锁、无 cv

// 通知方
state.store(1);
state.notify_all();
```

--
- 本质就是把 futex 暴露给你：**一个原子量就是一个只有单个条件的条件变量**
- 但 `atomic::wait` 也可能虚假返回，仍需 `while` 重新检查

----

## 手写题：三线程交替打印 ABC

```cpp
std::mutex mtx;
std::condition_variable cv;
int turn = 0;                        // 0->A, 1->B, 2->C

void print(int id) {
    for (int i = 0; i < 10; ++i) {
        std::unique_lock<std::mutex> lk(mtx);
        cv.wait(lk, [&] { return turn == id; });
        std::cout << "ABC"[id];
        turn = (turn + 1) % 3;
        cv.notify_all();             // 不知道"下一个"是谁，只能全叫
    }
}

int main() {
    std::thread t[3];
    for (int i = 0; i < 3; ++i) t[i] = std::thread(print, i);
    for (auto& th : t) th.join();
}
```

--
- 一个 cv + 一个整型条件；`while` 保证没轮到的继续睡；`notify_all` 保证不会叫错人

----

## 手写题：用条件变量实现一次性事件

```cpp
class OnceEvent {
public:
    void set() {
        {
            std::lock_guard<std::mutex> lk(mtx_);
            set_ = true;              // 先落地"记忆"
        }
        cv_.notify_all();
    }

    void wait() {
        std::unique_lock<std::mutex> lk(mtx_);
        cv_.wait(lk, [this] { return set_; });
    }

private:
    std::mutex mtx_;
    std::condition_variable cv_;
    bool set_{false};
};
```

--
- 这就是 `std::latch(1)` / `std::promise` 的雏形
- 关键：真正"记住"事件的是 `set_`，不是 cv；所以晚到的等待者也能立刻通过

---

# 工程里的翻车写法

----

## 翻车现场速查

| 症状 | 常见根因 |
| --- | --- |
| 偶发永久卡死，概率随机器负载变化 | 丢失唤醒 / `notify_one` 叫错人 |
| 偶发空指针、越界、读到半成品 | `if` 代替 `while`，虚假唤醒 |
| 退出时崩溃、纯虚函数调用 | cv 还有等待者就被析构 |
| 单核好好的，多核偶发 | 条件和等待不在同一把锁下 |
| CPU 占用忽高忽低 | 混入自旋，或者惊群 |
| 定时任务提前/延后醒来 | 超时用了系统时钟 |

----

## 错误 1：用 if 代替 while

```cpp
// ✗ 错
std::unique_lock<std::mutex> lk(mtx);
if (queue_.empty()) {
    cv.wait(lk);              // 醒来后不再检查
}
auto item = queue_.front();   // 队列可能还是空的
```

--
- 虚假唤醒：标准允许 `wait` 莫名返回
- `notify_all` 惊群：10 个消费者被叫醒，只有 1 个抢到唯一元素

```cpp
// ✓ 对
cv.wait(lk, [this] { return !queue_.empty(); });
```

----

## 错误 2：检查和等待不在同一把锁下

```cpp
bool ready = false;               // 没有被锁保护的普通 bool
std::mutex mtx;
std::condition_variable cv;

void produce() {
    { std::lock_guard<std::mutex> lk(mtx); ready = true; }
    cv.notify_one();
}

void consume() {                  // ✗
    if (!ready) {                 // ① 无锁读，读到 false
        std::unique_lock<std::mutex> lk(mtx);
        cv.wait(lk);              // ② 通知在 ① 和 ② 之间发出 → 永久睡死
    }
    use();
}
```

--
- 这就是**丢失唤醒**：通知没有记忆，错过就是错过
- 正解：把"检查 + 等待"合并成 `cv.wait(lk, pred)`，在锁内一次完成

----

## 错误 3：notify 早于 wait

```cpp
// ✗ 启动握手时最经典的一处
std::thread t(worker);
cv.notify_one();          // worker 还没走到 wait → 通知蒸发
```

--
- 症状：概率性挂起，机器越快越容易复现（主线程跑得更快）
- 根因还是那句：条件变量没有记忆

```cpp
// ✓ 让状态先落地，状态就是"记忆"
{
    std::lock_guard<std::mutex> lk(mtx);
    started_ = true;
}
std::thread t(worker);    // 线程起来后必然看到 started_
```

--
- 或者反过来：让新线程自己在锁内先检查一次条件（`wait(lk, pred)` 天然如此）

----

## 错误 4：一个 cv 配 notify_one，唤醒错人

```cpp
std::condition_variable cv;    // ✗ 两个条件共用一个 cv
// 线程 A: cv.wait(lk, [] { return can_read;  });
// 线程 B: cv.wait(lk, [] { return can_write; });
cv.notify_one();               // 叫醒 A，但此刻该醒的是 B
```

--
- A 醒来发现条件不成立，回去睡；B 永远收不到通知 → **永久阻塞**
- 通知被"用掉"了，而且用错了人，这就是最阴的一类死锁
- 规则：**一个 cv 只等一个条件**；公共条件（如 `stop_`）对所有 cv 广播

----

## 错误 5：状态没在锁内修改

```cpp
// ✗
queue_.push(x);          // 改共享状态不加锁
cv.notify_one();         // 等待方在锁内读到的可能是半成品
```

--
- 数据竞争是 UB：`-O2` 下谓词可能被提出循环，永远为假
- `notify` 本身不需要锁，但**它通知的那个状态**必须受锁保护
- 记住分工：**锁管状态，cv 管时机**，两者缺一不可

----

## 错误 6：析构时还有线程在等

```cpp
// ✗
~Pool() { /* mtx_ 和 cv_ 直接析构 */ }
// 此时 worker 还阻塞在 cv_.wait(lk) 上 → UB
```

--
- 标准原文：若有线程阻塞在该 cv 上，析构行为未定义
- 正确顺序：**置停止标志 → notify_all → join → 再析构成员**
- 这也是"静态对象析构阶段崩溃"和"退出时卡住"的高发区

----

## 错误 7：超时等待用错时钟

```cpp
// ✗ 系统时间被 NTP 或用户调整后，超时行为会变得诡异
cv.wait_until(lk, std::chrono::system_clock::now() + 1s);

// ✓ 单调时钟
cv.wait_for(lk, 1s);                                   // 内部用 steady_clock
cv.wait_until(lk, std::chrono::steady_clock::now() + 1s);
```

--
- 无谓词版本还要自己防虚假唤醒 → 超时 + 谓词一起写：

```cpp
if (!cv.wait_until(lk, steady_clock::now() + 1s, pred)) {
    // 真超时
}
```

----

## 错误 8：持锁做重活

```cpp
// ✗ 醒来第一件事就是抢这把锁，锁却被占着做 IO
{
    std::lock_guard<std::mutex> lk(mtx);
    auto data = read_file();   // 几毫秒
    cv.notify_all();           // 所有等待者在这几毫秒里干等
}
```

--
- `wait` 返回前必须重新加锁 → 持锁时长会被放大到每个等待者的延迟上
- 原则：锁内只碰内存；IO、日志、回调、虚函数一律挪到锁外
- 同理，`notify_all` 唤醒 1000 个线程去抢同一个锁，是另一种形式的自残

----

## 错误 9：condition_variable_any 的隐式代价

```cpp
std::condition_variable      cv1;   // 只能配 std::mutex
std::condition_variable_any  cv2;   // 可配任意 BasicLockable（如 shared_mutex）
```

--
- `_any` 要为"任意锁"实现原子解锁+等待，内部多一层互斥量 + `shared_ptr`
- 不是不能用，而是：**能用 `condition_variable` 就别用 `_any`**
- 混用（同一个 cv 上等不同的 mutex）直接 UB

----

## 错误 10：把 notify 当成"投递消息"

```cpp
void submit(Task t) {           // ✗ 顺序反了
    cv_.notify_one();           // 先通知
    { std::lock_guard<std::mutex> lk(mtx_); tasks_.push(t); }   // 后改状态
}
```

--
- 通知只是一个"踢一脚"的动作，不携带任何信息
- 顺序永远反过来：**先改状态（锁内），再通知（锁外）**
- 如果确实需要"消息不丢"，那本来就该用队列或信号量，而不是裸 cv

---

# 实现原理

----

## 用户态解决不了的那个窗口

```text
waiter  :  unlock(mtx)  ------?------  sleep(cv)
notifier:                  notify(cv)              <- 恰好落在这里
```

--
- 只要 `unlock` 和 `sleep` 是两条独立指令，这个窗口就存在
- 窗口一旦被通知命中，就是**丢失唤醒**
- 用户态没有"解锁并睡眠"的原子指令 → 必须进内核，由内核在**同一把锁**下完成"检查 + 挂队"

```cpp
// futex 的语义：值仍等于 expected 才睡，否则立刻返回 EAGAIN
syscall(SYS_futex, &word, FUTEX_WAIT, expected, nullptr, nullptr, 0);
```

----

## futex 三件套

| 操作 | 语义 |
| --- | --- |
| `FUTEX_WAIT(addr, val)` | `*addr == val` 才睡，否则立刻 `EAGAIN` 返回 |
| `FUTEX_WAKE(addr, n)` | 唤醒至多 n 个睡在 addr 上的线程 |
| `FUTEX_REQUEUE` | 把等待者从一个地址搬到另一个地址，省掉"唤醒后再睡" |

--
- **compare-and-sleep** 是消除丢失唤醒的关键：
  - 通知先到 → 值变了 → `FUTEX_WAIT` 立刻返回，压根不睡
  - 通知后到 → 已经登记在等待队列 → 被 `FUTEX_WAKE` 叫醒
- 没有这个原子语义，任何用户态状态机都补不上这个洞

----

## pthread_cond_t 里有什么

```c
struct __pthread_cond_s {
    __atomic_wide_counter __wseq;      // 等待者取号
    __atomic_wide_counter __g1_start;  // 老组起始序号
    unsigned int __g_refs[2];          // 各组引用计数
    unsigned int __g_size[2];          // 各组等待者数量
    unsigned int __g1_orig_size;
    unsigned int __wrefs;              // 整体引用计数
    unsigned int __g_signals[2];       // 每组的 futex 字
};
```

--
- **没有 mutex 字段**：用户锁由调用者传入，cv 内部只维护等待队列
- `__g_signals[2]`：等待者按序号分成两组，每组一个 futex 字 → 一次 signal 只碰一个地址
- `__wrefs`：让 signal 在"无人等待"时走快速路径，也用于销毁时的安全检查

----

## pthread_cond_wait 做了什么

```text
1. 取号：seq = 当前等待序号
2. 释放用户 mutex        __pthread_mutex_unlock_usercnt()
3. 循环：
     g = (seq >> 1) & 1                     // 属于哪一组
     if (已收到属于我的 signal) 直接跳出      // 不进内核
     futex_wait(&__g_signals[g], 期望值)     // 睡
4. 重新获取用户 mutex    __pthread_mutex_cond_lock()
```

--
- 第 2、3 步之间仍有窗口，但窗口被 `seq` 的**比较语义**堵住了
- "已经发生过的 signal"表现为编号对不上 → `wait` 直接返回，不进内核
- 这就是"通知哪怕早到一纳秒也不会丢"的底层原因

----

## pthread_cond_signal 做了什么

```text
1. 快速路径：__wrefs 显示没人等 → 直接返回（不加锁、不进内核）
2. 给最老的一组 __g_signals[g1] 加一个"信号"
3. futex_wake(&__g_signals[g1], 1)      // 只叫醒一个
```

--
- **分组**的意义：signal 只 wake 一个 futex 字，避免所有等待者一起醒的惊群
- 老实现（glibc ≤ 2.24）在持锁 notify 时用 `FUTEX_REQUEUE` 把等待者直接搬进 mutex 队列，即 **wait morphing**
- 新实现（2.25+）改用"两组 + 序号"：signal 不会被刚到的等待者"抢走"
- 结论：**别依赖实现的优化，统一写"锁内改状态、锁外 notify"最稳**

----

## 一个 50 行的教学实现

```cpp
class CondVar {
public:
    void wait(std::unique_lock<std::mutex>& lk) {
        std::uint32_t seq = seq_.load(std::memory_order_relaxed);  // 持锁读
        lk.unlock();
        while (true) {
            // 值仍是 seq → 期间没有通知 → 睡；否则立刻返回
            int rc = futex_wait(&seq_, seq);
            if (rc == 0 || errno == EAGAIN) break;
            if (errno == EINTR) continue;                // 被信号打断
        }
        lk.lock();
    }

    void notify_one() {
        seq_.fetch_add(1, std::memory_order_release);
        futex_wake(&seq_, 1);
    }

    void notify_all() {
        seq_.fetch_add(1, std::memory_order_release);
        futex_wake(&seq_, INT_MAX);
    }

private:
    static int futex_wait(std::atomic<std::uint32_t>* addr, std::uint32_t expected) {
        return syscall(SYS_futex, reinterpret_cast<std::uint32_t*>(addr),
                       FUTEX_WAIT_PRIVATE, expected, nullptr, nullptr, 0);
    }
    static int futex_wake(std::atomic<std::uint32_t>* addr, int n) {
        return syscall(SYS_futex, reinterpret_cast<std::uint32_t*>(addr),
                       FUTEX_WAKE_PRIVATE, n, nullptr, nullptr, 0);
    }
    std::atomic<std::uint32_t> seq_{0};
};
```

--
- 正确性靠两点：`seq` 在**持锁**时读取；`notify` 的加一与 `futex_wait` 的比较作用于同一个字
- 缺陷：只有一个 futex 字 → `notify_all` 惊群，`notify_one` 可能唤醒"还没睡熟"的线程
- 这正是 glibc 要引入"分组 + 序号"的原因

----

## 一次唤醒要多少钱

| 路径 | 大致开销 |
| --- | --- |
| 无竞争 `wait`（signal 已到） | 几十 ns，不进内核 |
| 真正进入睡眠 | ~1–5 μs（系统调用 + 调度） |
| `notify` 唤醒一个 | ~1–5 μs，被唤醒者还要抢锁 |
| `notify_all` 唤醒 N 个 | O(N)，N 大时抖动明显 |

--
- 高频小任务（< 1 μs）用 cv 是负优化 → 自旋、批量合并、`atomic::wait`
- `notify_all` 在 1000 线程场景下是灾难 → 拆 cv 或分组唤醒
- 最好的优化永远是：**攒一批，通知一次**

---

# C++20 之后

----

## 标准库给的新玩具

```cpp
// 1. 等一个原子量：最轻量的"条件变量"
std::atomic<int> state{0};
state.wait(0);                       // 睡到 state != 0
state.store(1);
state.notify_all();

// 2. 计数信号量：有记忆，适合资源配额
std::counting_semaphore<8> slots{8};
slots.acquire();
slots.release();

// 3. 一次性闸门：等 N 个线程就位
std::latch done{3};
done.count_down();
done.wait();

// 4. 可复用栅栏：阶段性同步
std::barrier sync{n};
sync.arrive_and_wait();
```

--
- 它们**不是** `condition_variable` 的替代品，而是把常见场景做成了专用原语
- 底层大多还是 futex / cv，但接口更窄 → 更不容易写错

----

## 什么时候还要用 cv

| 场景 | 推荐 |
| --- | --- |
| 等一个布尔值/计数值 | `atomic::wait` |
| 有界队列、任务池 | `condition_variable` + 谓词 |
| 等 N 个任务完成一次 | `latch` |
| 流水线阶段同步（可复用） | `barrier` |
| 资源配额、限流 | `counting_semaphore` |
| 条件由多个变量组合 | `condition_variable` |

--
- 判断标准：**条件能不能写成一个原子量的比较？** 能 → `atomic::wait`；不能 → cv

---

# 总结

----

## 一张纸的 checklist

+ 一个 cv 只服务**一个**条件，条件多了就拆
+ 条件读写和 `wait` 用**同一把锁**
+ 永远用 `wait(lk, pred)`，永远不用裸 `if`
+ 顺序固定：**锁内改状态 → 锁外 notify**
+ 退出路径统一走 `stop_` 标志 + `notify_all` + `join`
+ 超时用 `steady_clock`
+ 锁内只碰内存，IO / 回调一律挪出去
+ 想知道"为什么必须这样"，回到一句：**cv 没有记忆，锁提供原子性，futex 提供原子睡眠**

----

## 面试答题模板

--
**"用一句话解释条件变量"**

--
> 条件变量是"在锁的保护下，把检查条件和阻塞睡眠合成为一个原子操作"的同步原语；
> 它自己不记录任何状态，所以条件必须由调用者的变量和锁来表达。

--
**"为什么 wait 要传锁"** → 为了原子地"解锁 + 挂入等待队列"，堵住丢失唤醒的窗口。

--
**"为什么必须 while"** → 虚假唤醒、通知被抢、条件会变回去，三重原因。

--
**"notify 要不要持锁"** → 正确性无关；性能上推荐锁内改状态、锁外通知。

---

# 谢谢

> 希望本视频对您有所帮助，如果喜欢请点赞，谢谢！
