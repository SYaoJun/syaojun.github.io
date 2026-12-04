title: 性能分析
+++++

# 性能分析
perf

> 姚军 Jason@我不是匠人


---

# perf

----
## 安装
```
# ubuntu
sudo apt-get install -y linux-tools-common linux-tools-generic linux-tools-`uname -r`
# 查看版本
$ perf --version
perf version 5.4.44
```
----
## 基本用法

```sh
# 程序执行结束就停止，显示主函数中的调用耗时
perf record ./main
# -g 参数用于启用调用图（call graph）记录功能
perf record -g ./main
# 读取当前目录下的perf.data进行分析，可以通过-i file指定文件名
perf report
# 查看性能统计信息
perf stat ./main
# 分析缓存命中率
perf stat -e cache-misses,cache-references ./main
```
--
- 在查看report时，可以通过e展开，c收拢。

----
## 火焰图🔥
- 安装开源库
```sh
git clone --depth 1 https://github.com/brendangregg/FlameGraph.git
# 安装perl
yum install -y perl
# Ubuntu
apt install  -y perl
```
- 生成火焰图
```sh
# 把perf.data拷贝到FlameGraph同级目录
perf script -i perf.data &> perf.unfold
./FlameGraph/stackcollapse-perf.pl perf.unfold &> perf.folded
./FlameGraph/flamegraph.pl perf.folded > perf.svg
```
---

# gperftools

----



## 安装 


```sh
sudo apt-get install google-perftools libgoogle-perftools-dev
```

----

## 编译代码


```sh
g++ -O2 -o main main.cpp -lprofiler
```

----

## 使用 `gperftools` 进行性能分析


```sh
CPUPROFILE=main.prof ./main

pprof --text ./main main.prof

pprof --dot ./main main.prof > main.dot
dot -Tpng main.dot > main.png
```
