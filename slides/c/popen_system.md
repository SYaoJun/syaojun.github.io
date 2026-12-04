title: system()、popen() 与进程创建
author:
  name: 姚军
  date: 2024-09-22
  url: https://ics.nju.edu.cn/~jyy/

departments:
  - name: 知识星球：趣用编程
    url: https://www.nju.edu.cn/main.htm,
    img: ../img/zsxq.png

  - name: 公众号：我不是匠人
    url: https://cs.nju.edu.cn/main.htm,
    img: ../img/gzh.png
+++++

# 计算机系统编程
> C代码中执行shell命令

---

## 目录
- system()
- popen()
- fork()
- exec()
- pipe()

---

## system()
- system()函数是C语言中一个非常常用的函数，它用于执行一个shell命令。

```c
int main(int argc, char *argv[]) {
    int status = system("ls -l");
    if(status != -1){
        puts("execute success");
    }else{
        puts("execute failed");
    }
    return 0;
}
```

---

## popen()

- 该函数用于创建一个管道，通过管道可以执行一个shell命令。
- 该函数返回一个文件指针，该文件指针指向管道的读端。

```c
// 主进程结果写入管道给子进程
FILE *fp = popen("ls -l", "w");
// 主进程读取子进程的结果
FILE *fp = popen("ls -l", "r");
```
---

## fork() + exec() + pipe()
- 当需要执行更详细的实现，就要手动实现这些函数之间的调用关系。

```c
pipe(myPipe);
pid = fork();
if (pid == 0) {
  // child process
} else {
  // parent process
} 
```
---
## 总结
- system()直接执行shell命令
- popen()通过管道执行，可进行读写。
- 更丰富的父子进程交互需要使用fork()和exec()函数实现。
