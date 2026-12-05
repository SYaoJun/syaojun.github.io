---
layout: post
title: "system()、popen() 与进程创建"
date: 2024-12-23
description: "视频文字版：system()、popen() 与进程创建"
note_slug: c-popen_system
---

<div class="note-source">
  <strong>视频文字版</strong> &middot;
  <a href="{{ '/teaching/c-popen_system.html' | relative_url }}">配套幻灯片</a> &middot;
  <a href="https://www.bilibili.com/video/BV1u6CVYKEyq" target="_blank" rel="noopener">Bilibili 视频</a>
</div>

<h2>计算机系统编程</h2>

<div class="note-slide">
<blockquote>
<p>C代码中执行shell命令</p>
</blockquote>
</div>

<h2>目录</h2>

<div class="note-slide">
<ul>
<li>system()</li>
<li>popen()</li>
<li>fork()</li>
<li>exec()</li>
<li>pipe()</li>
</ul>
</div>

<h2>system()</h2>

<div class="note-slide">
<ul>
<li>system()函数是C语言中一个非常常用的函数，它用于执行一个shell命令。</li>
</ul>
<pre><code class="language-c">int main(int argc, char *argv[]) {
    int status = system("ls -l");
    if(status != -1){
        puts("execute success");
    }else{
        puts("execute failed");
    }
    return 0;
}
</code></pre>
</div>

<h2>popen()</h2>

<div class="note-slide">
<ul>
<li>该函数用于创建一个管道，通过管道可以执行一个shell命令。</li>
<li>该函数返回一个文件指针，该文件指针指向管道的读端。</li>
</ul>
<pre><code class="language-c">// 主进程结果写入管道给子进程
FILE *fp = popen("ls -l", "w");
// 主进程读取子进程的结果
FILE *fp = popen("ls -l", "r");
</code></pre>
</div>

<h2>fork() + exec() + pipe()</h2>

<div class="note-slide">
<ul>
<li>当需要执行更详细的实现，就要手动实现这些函数之间的调用关系。</li>
</ul>
<pre><code class="language-c">pipe(myPipe);
pid = fork();
if (pid == 0) {
  // child process
} else {
  // parent process
} 
</code></pre>
</div>

<h2>总结</h2>

<div class="note-slide">
<ul>
<li>system()直接执行shell命令</li>
<li>popen()通过管道执行，可进行读写。</li>
<li>更丰富的父子进程交互需要使用fork()和exec()函数实现。</li>
</ul>
</div>
