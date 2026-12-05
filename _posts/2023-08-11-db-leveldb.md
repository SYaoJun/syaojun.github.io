---
layout: post
title: "LevelDB安装教程"
date: 2023-08-11
description: "视频文字版：LevelDB安装教程"
note_slug: db-leveldb
---

<div class="note-source">
  <strong>视频文字版</strong> &middot;
  <a href="{{ '/teaching/db-leveldb.html' | relative_url }}">配套幻灯片</a> &middot;
  <a href="https://www.bilibili.com/video/BV16h4y1D7Bt" target="_blank" rel="noopener">Bilibili 视频</a>
</div>

<h2>LevelDB安装教程</h2>

<div class="note-slide">
<p>@我不是匠人</p>
</div>

<h2>常规下载不可行</h2>

<div class="note-slide">
<pre><code class="language-c">git clone https://gitee.com/orig/leveldb.git 
</code></pre>
</div>

<h2>解决办法</h2>

<div class="note-slide">
<h4>解决办法</h4>
<p>```[1-2|3-5|6-7]</p>
<h3>方法一：递归下载</h3>
<p>git clone --recursive https://gitee.com/orig/leveldb.git</p>
<h3>方法二：手动下载</h3>
<p>git clone https://gitee.com/mirrors/googletest.git
git clone https://gitee.com/mirrors/benchmark.git</p>
<h3>方法三：更新子目录</h3>
<p>git submodule update --init --recursive
```</p>
</div>

<h2>切换tag</h2>

<div class="note-slide">
<pre><code class="language-shell">git tag 
git checkout -b v1.23 1.23
</code></pre>
</div>

<h2>编译安装</h2>

<div class="note-slide">
<h4>编译安装</h4>
<p>```c[1-3|4-5]</p>
<h3>编译</h3>
<p>cmake -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=11 .. &amp;&amp; cmake --build . 
cmake -DCMAKE_BUILD_TYPE=Debug  -DCMAKE_CXX_STANDARD=14 .. &amp;&amp; cmake  --build . </p>
<h3>安装</h3>
<p>make install
```</p>
</div>

<h2>简单使用</h2>

<div class="note-slide">
<pre><code class="language-c">#include &lt;assert.h&gt;
#include &lt;string.h&gt;
#include &lt;iostream&gt;
#include "leveldb/db.h"

int main()
{
    leveldb::DB *db;
    leveldb::Options options;
    options.create_if_missing = true;
    leveldb::Status status = leveldb::DB::Open(options, "/tmp/testdb", &amp;db);
    assert(status.ok());
    std::string k1 = "name";
    std::string v1 = "jim";
    status = db-&gt;Put(leveldb::WriteOptions(), k1, v1);
    assert(status.ok());

    status = db-&gt;Get(leveldb::ReadOptions(), k1, &amp;v1);
    assert(status.ok());
    std::cout &lt;&lt; "k1:" &lt;&lt; k1 &lt;&lt; "; v1:" &lt;&lt; v1 &lt;&lt; std::endl;
    delete db;
    return 0;
}
</code></pre>
</div>

<h2>编译</h2>

<div class="note-slide">
<pre><code class="language-c">g++ -g -o test test.cpp -lleveldb -lpthread -std=c++14
</code></pre>
</div>

<h2>谢谢！</h2>
