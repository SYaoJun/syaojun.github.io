title: 高质量C/C++代码工具
author:
  name: 姚军
  url: https://ics.nju.edu.cn/~jyy/

departments:
  - name: 知识星球：趣用编程
    url: https://www.nju.edu.cn/main.htm,
    img: ../img/tom.jpg

  - name: B站：我不是匠人
    url: https://cs.nju.edu.cn/main.htm,
    img: ../img/head.jpg
+++++

# 高质量C/C++代码工具

---

## 目录
1. 代码覆盖率与可视化codecov
2. 内存泄露检测工具asan
3. 代码质量检测工具cppcheck
4. 代码格式化工具clang-format
5. 代码风格检查工具clang-tidy


---

# 我们为什么需要代码覆盖率？

----

## 高质量代码准则
- 没有测试过的代码肯定是错的
- 只关注代码覆盖率也是错的


----

## 单个文件的覆盖率
- Ubuntu 22.04 LTS
- 安装lcov
```c
apt install lcov
g++ main.cpp -o main -fprofile-arcs -ftest-coverage
./main
lcov -c -d . -o main.info
genhtml -o html main.info      
```

----

## 多个文件的覆盖率
- `--coverage`等同于编译参数`-fprofile-arcs -ftest-coverage`以及在链接时增加`-lgcov`
```c
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} --coverage")
```
- 运行测试
```c
ctest
```

----

## 生成测试报告

```bash
sudo apt install gcovr
gcovr -r . --html --html-details -o coverage.html
```

----

## 配置GitHub流水线

- 创建一个名为`.github/workflows/coverage.yml`的文件
- 将CODECOV_TOKEN添加到GitHub的Secrets中

---

# 谢谢

>如果喜欢请点赞收藏投币，谢谢！