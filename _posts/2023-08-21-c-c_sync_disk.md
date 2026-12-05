---
layout: post
title: "C语言读写能有什么魔法"
date: 2023-08-21
description: "视频文字版：C语言读写能有什么魔法"
note_slug: c-c_sync_disk
---

<div class="note-source">
  <strong>视频文字版</strong> &middot;
  <a href="{{ '/teaching/c-c_sync_disk.html' | relative_url }}">配套幻灯片</a> &middot;
  <a href="https://www.bilibili.com/video/BV1th4y1D7eG" target="_blank" rel="noopener">Bilibili 视频</a>
</div>

<h2>C语言读写能有什么魔法</h2>

<div class="note-slide">
<div align="center"> <img src="{{ '/teaching/static/img/a8f96b59a09a2148.jpg' | relative_url }}"/></div>

<p><a href="https://space.bilibili.com/30639161">@我不是匠人</a></p>
</div>

<h2>大纲💡</h2>

<div class="note-slide">
<ol>
<li>C语言读一行数据能有什么bug?</li>
<li>C语言写数据为什么没有持久化？</li>
<li>C++读写操作更简单还是更复杂？</li>
</ol>
</div>

<h2>编程任务：从文件或标准输入读入一行字符串，长度不定。</h2>

<h2>1.1 C语言读入一行数据🚀</h2>

<div class="note-slide">
<ul>
    <li class="fragment">scanf()无法处理<font color="red">空格</font>分割的字符串</li>
    <li class="fragment">getline()需要手动释放分配的内存</li>
    <li class="fragment">gets()不会检查目标缓冲区是否容量大小</li>
</ul>
</div>

<h2>1.2 fgets()⭐️</h2>

<div class="note-slide">
<ul>
        <li class="fragment">fgets()会将<font color="red">换行符</font>也读到目标缓冲区中</li>
        <li class="fragment">fgets()超过限定长度将最后一个位置置为<font color="red">终止字符</font></li>
        <li class="fragment">fgets()无法识别字符串中间出现\0到底是字符串结尾还是读到的数据，比如hi\0jack\0</li>
</ul>
</div>

<h2>1.3 fgets()使用样例🔥</h2>

<div class="note-slide">
<p><code>c[1-2:]
char enterWord[1024];
char *ret = fgets(enterWord, sizeof(enterWord), stdin);
if (ret != NULL) {
    enterWord[strcspn(enterWord, "\n")] = 0;
} else {
    if (feof(stdin)) {
        return 0;
    } 
}
printf("enter word = %s\n", enterWord);</code></p>
</div>

<div class="note-slide">
<h4>2.1 C语言写入数据到磁盘🦄</h4>
</div>

<div class="note-slide">
<ul>
    <li class="fragment">fwrite()只是将数据写入用户态缓冲区</li>
    <li class="fragment">write()从用户态直接写入内核态缓冲区</li>
    <li class="fragment">但是它们都不能保证数据一定会写入磁盘！</li>
</ul>
</div>

<h2>2.2 真正写入磁盘的函数fsync()/sync()</h2>

<div class="note-slide">
<ul>
<li class="fragment">fflush()保证数据刷新到内核缓冲区，不保证持久化到磁盘</li>
<li class="fragment">fsync()保证数据一定可以持久化到磁盘</li>
</ul>
</div>

<h2>3.1 C++读写基于fstream🤩</h2>

<div class="note-slide">
<pre><code class="language-c">#include &lt;iostream&gt;
#include &lt;fstream&gt;
int main() {
    std::fstream my_file_;
    std::string data;
    my_file_.open("second.txt", std::ios_base::in | std::ios_base::out | std::ios::app);
    if (my_file_.is_open()) {
        my_file_.write(data.data(), data.size());
        my_file_ &lt;&lt; "Writing in file";
        my_file_.close();
    }
}
</code></pre>
</div>

<h2>3.2 持久化函数flush()和sync()🌈</h2>

<div class="note-slide">
<ul>
    <li class="fragment">直接调用fstream中的write写入用户缓冲区</li>
    <li class="fragment">flush()和sync()都可以保证数据写入磁盘</li>
</ul>
</div>

<h2>致谢🏆</h2>

<div class="note-slide">
<ul>
<li>感谢大家的支持！</li>
<li>求一键三连！</li>
</ul>
</div>

<div class="note-slide">
<h4>设置动态库路径</h4>
<pre><code class="language-sh">export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:.
./my_program
</code></pre>
</div>

<div class="note-slide">
<pre><code class="language-sh">sudo ldconfig
</code></pre>
</div>
