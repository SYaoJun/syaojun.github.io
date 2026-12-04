title: Zvec 向量数据库
+++++





<div align=center> <img src="./img/github_logo_1.svg" width="300" height="300" ></div>

# C++源码编译安装

---

## zvec 简介

- C++
- 阿里开源
- 轻量级嵌入式向量数据库
- 专为端侧设计

--



<div align=center> <img src="./img/qps-10M.4793d110.svg" width="600" height="600" ></div>

更多信息参考 [zvec官网](https://zvec.org/en/)

---

## MacOS/Linux安装命令

- 获取依赖库

```sh
git clone https://github.com/alibaba/zvec.git
git submodule update --init --recursive
```

--
- 一键编译

```sh
python3.12 -m venv xenv312
source xenv312/bin/activate
pip install -e ".[dev]"
python3 -c "import zvec; print('Success!')"
```

--

- 古法编译

```sh
cmake -B build -DBUILD_PYTHON_BINDINGS=ON -DBUILD_TOOLS=OFF
```


```
lib/_zvec.cpython-312-darwin.so
```

---

## 注意事项

--

- CMake >= 3.26

--
- 63%
- boost-1.88.0-cmake.tar.gz 库可以手动下载避免卡住

```cpp
https://github.com/boostorg/boost/releases/download/boost-1.88.0/boost-1.88.0-cmake.tar.gz
```

--

- 编译与运行单测

```sh
ninja hnsw_sparse_builder_test  
./bin/hnsw_sparse_builder_test 
```

--

```
# 单元测试
pytest python/tests/ -v
# 覆盖率
pytest python/tests/ --cov=zvec --cov-report=term-missing
```

---

## PR相关

- 代码格式化检查和修复

```sh
pip install pre-commit 
pre-commit run
```
--

- 可以通过运行单测保证没有影响功能


--

-----

### 🤔

- 欢迎在评论区留言
- 说说你对 zvec 的看法

--

-----

### 👋
- 点赞，关注，收藏。
- 全网ID：我不是匠人


