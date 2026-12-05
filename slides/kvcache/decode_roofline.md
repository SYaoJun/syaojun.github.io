title: 为什么 GPU 99% 的时间在等内存
+++++

# 为什么 GPU 99% 的时间在等内存

## 大模型 decode 的算术强度账本

>> 姚军

---

# 一个对不上的数

----

## 现象

A100 80GB 跑 LLaMA-2-7B，FP16，batch = 1：

| 指标 | 数值 |
|------|------|
| `nvidia-smi` GPU 利用率 | 100% |
| 显存占用 | ~14 GB |
| 输出速度 | 30~40 token/s |
| 算力峰值 | 312 TFLOPS |

--

如果算力真的用满了，一个 token 只需要：

\[ \frac{2 \times 7 \times 10^9}{312 \times 10^{12}} \approx 45\ \mu s \]

也就是 **22000 token/s**。

实际是 30 token/s。<red>差了 700 倍。</red>

----

## 利用率 100% 到底在说什么

`nvidia-smi` 的「GPU 利用率」定义是：

> 在采样周期内，**至少有一个 kernel 在运行**的时间占比。

它不告诉你：

- 这个 kernel 在算什么
- SM 里的执行单元有没有活干
- 流水线在等什么

--

<red>「忙」和「有用」是两件事。</red>

一个 `cudaMemcpy` 也能让利用率显示 100%。

---

# 先建立一把尺子

----

## Roofline：两个上限，取小的那个

任何 kernel 的性能，被两条线夹住：

\[ \text{性能} \le \min \left( \text{算力峰值},\ \text{带宽} \times \text{算术强度} \right) \]

其中：

\[ \text{算术强度} = \frac{\text{FLOPs}}{\text{Bytes}} \]

--

- 算术强度低 → 卡在带宽上（memory-bound）
- 算术强度高 → 卡在算力上（compute-bound）

两者相等的那一点，叫 **平衡点**。

----

## 三张卡的平衡点

\[ \text{平衡点} = \frac{\text{算力峰值}}{\text{带宽}} \]

| GPU | FP16 算力 | 显存带宽 | 平衡点 |
|-----|-----------|----------|--------|
| A100 80GB | 312 TFLOPS | 2039 GB/s | **153 FLOP/byte** |
| H100 SXM | 989 TFLOPS | 3350 GB/s | **295 FLOP/byte** |
| RTX 4090 | 165 TFLOPS | 1008 GB/s | **164 FLOP/byte** |

--

记住这几个数。后面所有的账，都是拿实际算术强度去和它们比。

---

# 算 decode 这笔账

----

## 一个 token 要做多少计算

前向传播的浮点运算量，经验公式：

\[ \text{FLOPs} \approx 2 \times P \]

- 乘加算 2 次运算
- 7B 模型 ≈ **14 GFLOPs** / token

--

这个数字很稳，不同模型结构差异在 20% 以内。

----

## 一个 token 要搬多少数据

FP16 下，每个参数 2 字节：

\[ \text{Bytes} = P \times 2 = 7 \times 10^9 \times 2 = 14\ \text{GB} \]

--

关键点：**decode 每生成一个 token，都要把全部权重从显存读进 SM 一遍。**

权重没有任何复用机会——因为一次只算一个 token。

----

## 算算术强度

\[ \text{AI} = \frac{14 \times 10^9}{14 \times 10^9} = 1\ \text{FLOP/byte} \]

对比 A100 的平衡点 153：

\[ \frac{1}{153} \approx 0.65\% \]

--

<red>decode 阶段的算术强度，只有平衡点的 0.65%。</red>

GPU 不是在算，是在**搬**。

----

## 换算成时间

每生成一个 token，至少要读完 14 GB 权重：

\[ \frac{14\ \text{GB}}{2039\ \text{GB/s}} \approx 6.9\ \text{ms} \]

理论上限：

\[ \frac{1}{6.9\ \text{ms}} \approx 145\ \text{token/s} \]

--

实际 30~40 token/s。

剩下的 3~4 倍差距来自：KV cache 读取、kernel launch、采样、Python 开销。**但量级由带宽决定，这个结论不会变。**

---

# Prefill 和 Decode 是两个世界

----

## 一个矩阵，一个向量

| | Prefill | Decode |
|---|---------|--------|
| 输入 | $n$ 个 token | 1 个 token |
| 核心运算 | GEMM（矩阵×矩阵） | GEMV（矩阵×向量） |
| 算术强度 | $\approx n$ | **1** |
| 瓶颈 | 算力 | **带宽** |
| GPU 感受 | 干活 | 等饭 |

--

prefill 处理 1000 个 token 时，算术强度约 1000，远超平衡点 153，**算力打满**。

decode 处理 1 个 token 时，算术强度 1，**带宽打满，算力闲着**。

----

## 这个差异带来的所有后果

- 为什么首 token 延迟（TTFT）和后续 token 延迟（TPOT）要分开看
- 为什么 PD 分离部署有意义（两种负载该用不同硬件）
- 为什么 chunked prefill 是个折衷（把 prefill 切碎，混进 decode 的 batch）
- 为什么「吞吐」和「延迟」在这次优化里经常对立

<red>不理解 prefill/decode 的本质差异，上面每一个概念都只能死记。</red>

---

# Batch 能救多少

----

## Batch 提高算术强度的原理

batch = $b$ 时，权重读一次，算 $b$ 个 token：

\[ \text{AI}(b) = \frac{2Pb}{2P} = b\ \text{FLOP/byte} \]

--

算术强度随 batch **线性增长**。

要让 A100 达到平衡点：

\[ b \approx 153 \]

----

## 但显存不答应

batch 增大，KV cache 同步增大：

\[ \text{KV}(b) = b \times \text{seq} \times 2 \times L \times H \times D \times 2\ \text{bytes} \]

以 7B 模型（32 层、32 头、128 维、FP16）为例，**每个 token 的 KV cache 是 512 KB**：

| 上下文长度 | batch=1 | batch=32 |
|-----------|---------|----------|
| 4K | 2 GB | 64 GB |
| 8K | 4 GB | 128 GB |
| 32K | 16 GB | 512 GB |

--

<red>A100 的 80 GB，在 8K 上下文下最多只能开 batch ≈ 16。</red>

----

## 所以真实区间是这样

| batch | 算术强度 | 状态 | 显存瓶颈 |
|-------|---------|------|---------|
| 1 | 1 | 带宽饥饿 | 无 |
| 16 | 16 | 仍然带宽瓶颈 | KV 4~64 GB |
| 153 | 153 | 刚好到平衡点 | 基本放不下 |

--

这就是为什么：

- **batching 是最大的吞吐杠杆**，但收益会被 KV cache 吃掉
- **KV cache 压缩/淘汰**不是锦上添花，是让 batch 能加上去的**前置条件**

---

# 所有优化，都是这一个公式的变形

----

## 一张总表

优化手段的本质，只做三件事之一：

1. 减少 Bytes
2. 增加复用（等效提高 batch）
3. 换一条更高的带宽曲线

| 手段 | 动了哪一项 | 机理 |
|------|-----------|------|
| FP16 → INT8 | Bytes ↓ 2× | 权重量化 |
| FP16 → FP8 | Bytes ↓ 2× | 同上，精度更好 |
| KV cache 量化 | 每 token KV ↓ 2~4× | 见 K8 |
| KV cache 淘汰 | 每 token KV ↓ 5~10× | 见 K6 |
| GQA / MQA | KV 头数 ↓ 4~8× | 结构性削减 |
| MLA | 压到 latent 空间 | 见 K9 |
| Continuous batching | 复用 ↑ | 见 K10 |
| 投机解码 | 复用 ↑ ≈ k 倍 | 一次验证 k 个 draft |
| PD 分离 | 换硬件曲线 | prefill 用算力卡，decode 用带宽卡 |
| PagedAttention | 复用 ↑（省显存） | 见 K3 |

--

<red>不要背这些优化。记住那个公式，每一项自己就能推出来。</red>

----

## 投机解码为什么有效

一次前向验证 $k$ 个 draft token：

- 权重读 **1 次**
- 计算量 × $k$
- 有效算术强度 ≈ $k$

--

所以接受率越高、$k$ 越大，收益越大。

代价：draft 模型的开销 + 被拒绝的浪费。

<red>它本质上就是「用一次权重读取，赌多个 token 的算力」。</red>

---

# 怎么实测验证

----

## 用 ncu 拿到真实的字节数

```bash
ncu --metrics \
  dram__bytes_read.sum,\
  dram__bytes_write.sum,\
  sm__throughput.avg.pct_of_peak_sustained_elapsed,\
  gpu__dram_throughput.avg.pct_of_peak_sustained_elapsed \
  -k regex:gemv \
  python bench.py
```

- `dram__bytes_read.sum`：实际从 HBM 读了多少字节
- `sm__throughput`：计算单元的实际占用
- `gpu__dram_throughput`：带宽的实际占用

--

判断方法极简：

- `dram_throughput` 接近 100%，`sm_throughput` 很低 → memory-bound，确认
- 两者都低 → 有别的瓶颈（kernel launch、同步、Python）

----

## 一个 20 行的对照实验

```python
import torch, time
from transformers import AutoModelForCausalLM, AutoTokenizer

tok = AutoTokenizer.from_pretrained("Qwen/Qwen2.5-7B-Instruct")
m = AutoModelForCausalLM.from_pretrained(
        "Qwen/Qwen2.5-7B-Instruct",
        torch_dtype=torch.float16, device_map="cuda")

ids = tok("hello", return_tensors="pt").input_ids.cuda()

for bs in (1, 8, 32):
    inp = ids.repeat(bs, 1)
    torch.cuda.synchronize(); t = time.time()
    m.generate(inp, max_new_tokens=128, do_sample=False)
    torch.cuda.synchronize()
    dt = time.time() - t
    print(f"batch={bs:3d}  {128*bs/dt:8.1f} tok/s  "
          f"{128*bs/dt/bs:6.1f} tok/s/seq")
```

--

关键观察：**batch 从 1 涨到 32，总吞吐涨，但每条序列的速度基本不变**。

这就是 memory-bound 的指纹——共享了一次权重读取。

---

# 三个常见误读

----

## 误读一：GPU 利用率 100% 说明算力用满

错。它只说明有 kernel 在跑。

要看 `sm__throughput`（计算单元占用）和 `gpu__dram_throughput`（带宽占用）。

--

decode 的典型读数：**带宽 85%，算力 3%**。

<red>你不是在训练，你是在用 312 TFLOPS 的卡做内存搬运。</red>

----

## 误读二：token/s 会随 batch 线性增长

只在算术强度远低于平衡点时成立。

一旦 AI 超过平衡点，继续加 batch 收益迅速衰减，最后被算力卡住。

--

而且真实瓶颈会先变成 **KV cache 的显存**，而不是算力。

----

## 误读三：「算力过剩」和「带宽不够」只能选一个

它们同时成立，而且是同一件事的两面。

| 场景 | 结论 |
|------|------|
| 训练 | 算力不够，带宽够用 |
| Prefill | 算力不够，带宽够用 |
| **Decode（小 batch）** | **带宽不够，算力大量闲置** |

--

<red>同一个 GPU，「算力过剩」和「算力不足」在不同阶段同时存在。</red>

这也是 PD 分离部署的根本理由。

---

# 小结

----

## 四句话

1. **decode 的算术强度约等于 1 FLOP/byte**，是 A100 平衡点（153）的 0.65%。
2. **带宽决定 token/s 的量级**，剩下的差距来自 KV cache、launch、采样开销。
3. **batch 线性提高算术强度**，但要到 153 才到平衡点，而 KV cache 先把显存放满了。
4. **所有推理优化，都在减少 Bytes、增加复用、换带宽曲线这三件事里。**

--

<red>先用 Roofline 算一遍，再决定优化什么。顺序反了就是在猜。</red>

----

## 和后面几期的关系

| 期次 | 在解决公式里的哪一项 |
|------|---------------------|
| K3 PagedAttention | 复用（省显存 → 能加 batch） |
| K5 Prefix Cache | 复用（跳过重复 prefill） |
| K6 KV 淘汰 | 减少 Bytes |
| K8 KV 量化 | 减少 Bytes |
| K10 Continuous Batching | 复用 |
| K11 PD 分离 | 换硬件曲线 |

--

<red>这一期是地基。后面每一期，都是同一个公式的具体解法。</red>

---

# 练习

----

## 动手

1. 用手上任意一个开源模型，算出它的「每 token 权重字节数」和理论 token/s 上限，再和实测比。
2. 修改上面的脚本，把 batch 从 1 扫到 64，画出「总吞吐」和「单序列速度」两条曲线。
3. 用 `ncu` 抓一次 decode 的 kernel，确认 `dram_throughput` 和 `sm_throughput` 的比值。

## 思考

4. 为什么 7B 模型在 8K 上下文时，KV cache 的读取量可能超过权重？算出临界点。
5. 如果 H100 的带宽只提升 1.6 倍，但算力提升 3.2 倍，decode 的瓶颈会变松还是变紧？

----

## 参考资料

- Williams, Waterman, Patterson. *Roofline: An Insightful Visual Performance Model*. CACM 2009.
- NVIDIA A100 / H100 Tensor Core GPU Architecture Whitepaper.
- Pope et al. *Efficiently Scaling Transformer Inference*. MLSys 2023.
- vLLM / TensorRT-LLM 官方性能文档中的实测曲线。

--

<red>下一期：PagedAttention 到底解决的是分页，还是预留？</red>
