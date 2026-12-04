title: C++后台面经【原始真解篇】
+++++

<style>
    .reveal h1, .reveal h2, .reveal h3, .reveal h4, .reveal h5 {
                  text-transform: none;
          }
</style>

## C++后台面经<font color=red>【原始真解篇】</font>


<font color=black>@我不是匠人</font>

<font color=purple>2024-06-21</font>


---

## 如何在C++中调用C实现的代码？

----

## C/C++中什么场景会用到extern？

---

## 这么简单谁不会啊？




----

## function.h

```c
#ifndef MYAPP_FUNCTIONS_H
#define MYAPP_FUNCTIONS_H

int add(int x, int y);

#endif
```

----

## function.c
```c
#include "function.h"

int add(int x, int y) {
    return x + y;
}
```

----

## main.cpp
```cpp
#include <iostream>

#include "function.h"


int main()
{
    std::cout << add(1, 2) << std::endl;

    return 0;
}
```

----

## 编译
```bash
g++ main.cpp function.c
# 生成动态库
gcc -shared -fPIC -o libfunc.so function.c  function.h
# 链接动态库
g++ main.cpp -L. libfunc.so
```

---

## 出错啦！

----

## Name Mangling 命名修饰
1. C语言函数不能重载，所以编译时直接使用函数名做唯一标识。
2. C++语言函数可以重载，所以C++编译器需要使用另外一种机制来区分重载的函数。两种不同的命名方式，导致C++链接时无法找到C语言实现的函数。

----

## C代码提供的接口

```c
#ifdef __cplusplus
extern "C" {
#endif

int add(int x, int y);

#ifdef __cplusplus
}
#endif
```

----

## extern "C"
通过extern "C"{}来告诉编译器，这里面是C语言的代码。

```c
extern "C"{
    #include "function.h"
}
```

----

## 路径问题

```bash
export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:.
```

---

## 感谢

希望大家多多点赞，多多转发。