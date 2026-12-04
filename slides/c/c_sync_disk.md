title: C语言读写能有什么魔法
+++++

<style>
    .reveal h1, .reveal h2, .reveal h3, .reveal h4, .reveal h5 {
                  text-transform: none;
          }
</style>
## C语言读写能有什么魔法

<div align=center> <img src="head.jpg" width="150" height="150" ></div>

[@我不是匠人](https://space.bilibili.com/30639161)

---

## 大纲💡
1. C语言读一行数据能有什么bug?
2. C语言写数据为什么没有持久化？
3. C++读写操作更简单还是更复杂？

---

## 编程任务：从文件或标准输入读入一行字符串，长度不定。

---

## 1.1 C语言读入一行数据🚀
----------------

<ul>
    <li class="fragment">scanf()无法处理<font color=red>空格</font>分割的字符串</li>
    <li class="fragment">getline()需要手动释放分配的内存</li>
    <li class="fragment">gets()不会检查目标缓冲区是否容量大小</li>
</ul>

---

## 1.2 `fgets()`⭐️

------------

<ul>
        <li class="fragment">fgets()会将<font color=red>换行符</font>也读到目标缓冲区中</li>
        <li class="fragment">fgets()超过限定长度将最后一个位置置为<font color=red>终止字符</font></li>
        <li class="fragment">fgets()无法识别字符串中间出现\0到底是字符串结尾还是读到的数据，比如hi\0jack\0</li>
</ul>


---

## 1.3 `fgets()`使用样例🔥

```c[1-2:]
char enterWord[1024];
char *ret = fgets(enterWord, sizeof(enterWord), stdin);
if (ret != NULL) {
    enterWord[strcspn(enterWord, "\n")] = 0;
} else {
    if (feof(stdin)) {
        return 0;
    } 
}
printf("enter word = %s\n", enterWord);
```

----

## 2.1 C语言写入数据到磁盘🦄

-----------------------

<ul>
    <li class="fragment">fwrite()只是将数据写入用户态缓冲区</li>
    <li class="fragment">write()从用户态直接写入内核态缓冲区</li>
    <li class="fragment">但是它们都不能保证数据一定会写入磁盘！</li>
</ul>

---

## 2.2 真正写入磁盘的函数`fsync()/sync()`
-----------
<ul>
<li class="fragment">fflush()保证数据刷新到内核缓冲区，不保证持久化到磁盘</li>
<li class="fragment">fsync()保证数据一定可以持久化到磁盘</li>
</ul>

---


## 3.1 C++读写基于fstream🤩

```c
#include <iostream>
#include <fstream>
int main() {
    std::fstream my_file_;
    std::string data;
    my_file_.open("second.txt", std::ios_base::in | std::ios_base::out | std::ios::app);
    if (my_file_.is_open()) {
        my_file_.write(data.data(), data.size());
        my_file_ << "Writing in file";
        my_file_.close();
    }
}
```


---

## 3.2 持久化函数flush()和sync()🌈

------

<ul>
    <li class="fragment">直接调用fstream中的write写入用户缓冲区</li>
    <li class="fragment">flush()和sync()都可以保证数据写入磁盘</li>
</ul>

---

## 致谢🏆

- 感谢大家的支持！
- 求一键三连！

----
## 设置动态库路径
```sh
export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:.
./my_program
```
--

```sh
sudo ldconfig
```