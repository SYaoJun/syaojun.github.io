title: GDB调试PostgreSQL源码
+++++

<style>
    .reveal h1, .reveal h2, .reveal h3, .reveal h4, .reveal h5 {
                  text-transform: none;
          }
</style>

<h1 style="color:purple;font-size:80px"> GDB调试PostgreSQL源码</h1>

<div align=center> <img src="head.jpg" width="150" height="150" ></div>

[@我不是匠人](https://space.bilibili.com/30639161)

---

# 大纲
- GDB常用命令
- Linux不常用命令
- PG源码解读

---
# GDB常用命令
```
gdb attach pid # 关联进程
gdb -p pid # 关联进程
set args name 18 # 设置参数
b test.c:9 # 根绝文件名称+行数 设置断点
b funcName # 根据函数名称 设置断点
info breakpoints # 查看断点
d breakNumber # 删除断点
```

---

# GDB命令
> 真的真的常用

```
r #运行
c #继续执行
q #退出
s #进入
n #下一步
p blockNum #打印数据
layout src # 显示源码
```

---
# Linux命令

```
chown yao:yao /tmp/data -R # 更改用户和组
chmod 755 /data # 更改权限
useradd yao # 增加用户
userdel yao # 删除用户
```

---
# Linux命令

```
lsblk # 查看设备
mount /dev/vdb /data # 挂载/dev/vdb磁盘到/data目录
cat /etc/os-release # 查看系统配置
ps aux | grep postgres # 查看指定进程
```

---

# GDB屏蔽信号

```
# vim ~/.gdbinit
handle SIGUSR1 noprint nostop
handle SIGUSR2 noprint nostop
set pagination off
```
---

<h1 style="color:purple;font-size:100px"> 你准备好了吗？</h1>
---
<h1 style="color:black;font-size:100px"> 进入源码的世界吧！</h1>
