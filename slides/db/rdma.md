title: 可编程网络RDMA
+++++



# 可编程网络RDMA


> 姚军

> libevent@yeah.net

---

## DMA

- 直接内存访问

---

## 零拷贝

---

# RDMA
--------------
- 远程直接内存访问（Remote Direct Memory Access）
- 一种智能网卡与软件架构优化的技术

---

# 优势
---------------
1. Zero-Copy
2. Kernel bypass
3. No CPU involvement


---

# 实现方式
- infiniBand
- RoCE
- iWarp

---

# 区别
---------------

|  名称   | 成本  | 性能  |
|  ----  | ----  | ----  |
| infiniBand  | 高 |好|
| RoCE  | 中 |中|
| iWarp  | 差 |差|