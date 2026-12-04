title: C++ Unit Test
+++++


<style>
    .reveal h1, .reveal h2, .reveal h3, .reveal h4, .reveal h5 {
                  text-transform: none;
          }
</style>
# C++ Unit Test
[@我不是匠人](https://space.bilibili.com/30639161)
<!-- <div align=center> </div> -->



<!-- [YouTube@我不是匠人](https://space.bilibili.com/30639161) -->

---


## 为什么我们还需要另外一个测试框架？

---

### Catch2跟已有的测试框架有什么不同？

- Google Test
- Boost Test
- CppUnit
- Cute


---

## 关键特性⭐️
----------
1. 只需<font color=red>一个</font>头文件就能运行
2. 只有<font color=Blue>一个</font>断言宏家族
3. 支持性能测试benchmark
4. 支持BDD行为驱动开发

---
## 快速使用💡
-------
- 引入头文件catch.hpp

```c
#define CATCH_CONFIG_MAIN
#include "catch.hpp"
int add_(int a, int b) {
    return a+b;
}
TEST_CASE("add 3 and 4 is 7(success)", "anything"){
    REQUIRE(add_(3, 4)==7);
}
```

---

## 编译与运行🚀
------

```
g++ first.cpp catch.hpp -std=c++14
```
- <p align="left">运行</p>

```
$ ./a.out
[1/1] (100%): add 3 and 4 is 7(success)                                         
===============================================================================
All tests passed (1 assertion in 1 test case)
```


---

## REQUIRE宏家族🤩
- REQUIRE
- REQUIRE_FALSE
- REQUIRE_THAT
- REQUIRE_NO_FAIL
- REQUIRE_THROWS


---

## REQUIRE vs CHECK🎃
--------


- 相同点：
    - 都能判断表达式
- 不同点：
    - REQUIRE：断言失败，中止测试。
    - CHECK：断言失败，继续执行。


---
## Benchmark🌈
-------

```c
#include <catch2/benchmark/catch_benchmark.hpp>
#include <catch2/catch_test_macros.hpp>
#include <catch2/generators/catch_generators.hpp>
TEST_CASE("Fibonacci") {
    BENCHMARK("Fibonacci 35") {
            return Fibonacci(35);
        };
}
```

---
## BDD行为驱动开发🎉
---------
- Behavior-Driven Development
- GIVEN-WHEN-THEN style
- 高质量。使用自然语言编写，考虑业务价值和用户功能，稳定，可测试和可扩展的代码
---

## Catch2 v3.x🦄
---------
- 将单个头文件拆分成多个头文件
- 编译为一个<font color=purple>静态库</font>
- C++14是最低要求

---

## v3.x 快速使用🔥
----------

- Install Catch2

```
cd Catch2 && mkdir build && cd build
cmake -DCMAKE_INSTALL_PREFIX=/your/install/path ..
make -j 8
make install
```
---
## v3.x结合CMake🔥
-------

- 引入头文件
- 引入静态库

```cmake
include_directories(/Users/yaojun/MyInstall/catch_install/include)
FIND_LIBRARY(CATCH2_LIBS Catch2 /Users/yaojun/MyInstall/catch_install/lib NO_DEFAULT_PATH)
FIND_LIBRARY(CATCH2MAIN_LIBS Catch2Main /Users/yaojun/MyInstall/catch_install/lib NO_DEFAULT_PATH)
add_executable(catch_v3 hello.cpp)
target_link_libraries(catch_v3 ${CATCH2_LIBS} ${CATCH2MAIN_LIBS})
```

---

## v3.x Unit Test🔥
---------
- 头文件改了

```c
#include <catch2/catch_test_macros.hpp>
static int Factorial( int number ) {
return number <= 1 ? 1      : Factorial( number - 1 ) * number;  // pass
}
TEST_CASE( "Factorial of 0 is 1 (fail)", "[single-file]" ) {
    REQUIRE( Factorial(0) == 1 );
}
```
---

## 致谢🏆

- 感谢大家的支持！
- 求一键三连！
<!-- - 知识星球
<center class="half">
    
</center> -->