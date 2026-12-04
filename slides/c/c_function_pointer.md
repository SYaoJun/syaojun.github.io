title: C语言拾遗-函数指针
author:
  name: 姚军
  url: https://ics.nju.edu.cn/~jyy/
  date: 2024-07-09

departments:
  - name: 知识星球：趣用编程
    url: https://cs.nju.edu.cn/main.htm,
    img: ../img/tom.jpg

  - name: B站：我不是匠人
    url: https://cs.nju.edu.cn/main.htm,
    img: ../img/head.jpg

+++++

# C语言拾遗-函数指针

----

## 函数指针与指针函数的区别
- 函数指针是指针，指向一个函数。
- 指针函数是函数，返回值是一个指针。

```c
// 函数指针
int (*func_ptr)(int a, int b);
// 指针函数
int* func(int a, int b);
```

----


## 函数指针

1. 将函数赋值给指针
2. 把函数指针当做一种类型，创建函数指针数组。

```c
#include <stdio.h>
int (*my_func_ptr)(int a, int b);
int add(int a, int b){
    return a+b;
}
int main(){
    my_func_ptr = add;
    printf("res = %d\n", my_func_ptr(1, 2));
    return 0;
}
```

----

## typedef
- typedef 在 C 和 C++ 中用于为已存在的数据类型定义一个新的名称，以增强代码的可读性和可维护性。

```c
// 1 类型
typedef int my_int;
my_int a = 100;
// 2 数组
typedef int arr[10];
arr myArray = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10};
// 3 函数指针
typedef int (*my_func_ptr_t)(int a, int b);
my_func_ptr_t my_func_var;
```

----

## 函数指针传参
- 在调用时，指定函数内部的处理逻辑。
- 比如日志的输出方式，可以输出到控制台，也可以输出到文件。

```c
void process(int (*funcPtr)(int), int arg) {
    int result = funcPtr(arg);
    printf("Result: %d\n", result);
}

int doubleValue(int num) {
    return num * 2;
}

int main() {
    process(doubleValue, 5);
    return 0;
}
```

----

## 回调函数

- 回调函数是一种由<red>调用方</red>提供给<red>被调用方</red>的函数指针，用于在特定事件发生时执行自定义的操作。
- 翻译成人话：由你来确定具体的执行逻辑。比如排序时，指定排序规则。
```c
typedef int (*compare_func_t)(int, int);
// 升序比较函数
int ascendingCompare(int a, int b) {
    return a > b;
}

// 降序比较函数
int descendingCompare(int a, int b) {
    return a < b;
}
void bubbleSort(int arr[], int n, compare_func_t compare){}
```

----

## 函数指针与数组
- 在数组中指定不同的函数。

```c
typedef int (*my_func_ptr)(int a, int b);
int add(int a, int b){
    return a+b;
}
int subtract(int a, int b){
    return a - b;
}
#define NUM 100

my_func_ptr callback_array[NUM];

void init(){
    callback_array[0] = add;
    callback_array[1] = subtract;
}
```

----

## 函数指针与结构体
- 通过结构体，将函数指针作为成员变量，实现回调函数。
```c
typedef bool (*send_data_t)(char * data, bool is_sync);
typedef bool (*recv_data_t)(char * data);
bool tcp_send_data(char *msg_data, bool is_sync){
    return true;
}
typedef struct callback {
    send_data_t send_func;
    recv_data_t recv_func;
} callback_t;
callback_t g_call_inst;
int main(){
     g_call_inst.send_func = tcp_send_data;
    char* data = "hello";
    g_call_inst.send_func(data, true);
    return 0;
}
```

----

# 谢谢
> 希望本视频对您有帮助，如果喜欢，欢迎点赞、收藏、评论、分享！
