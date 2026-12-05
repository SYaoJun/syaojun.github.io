---
layout: post
title: "CMake与动态库"
date: 2022-11-27
description: "视频文字版：CMake与动态库"
note_slug: cpp-cmake_basic
---

<div class="note-source">
  <strong>视频文字版</strong> &middot;
  <a href="{{ '/teaching/cpp-cmake_basic.html' | relative_url }}">配套幻灯片</a> &middot;
  <a href="https://www.bilibili.com/video/BV1cD4y1v7by" target="_blank" rel="noopener">Bilibili 视频</a>
</div>

<h2>CMake与动态库</h2>

<div class="note-slide">
<div align="center"> <img src="{{ '/teaching/static/img/a8f96b59a09a2148.jpg' | relative_url }}"/></div>

<p><a href="https://space.bilibili.com/30639161">@我不是匠人</a></p>
</div>

<h2>大纲</h2>

<div class="note-slide">
<ul>
<li>CMake概述</li>
<li>动态库和静态库</li>
<li>GoogleTest</li>
</ul>
</div>

<h2>CMake概述</h2>

<div class="note-slide">
<ul>
<li>开源</li>
<li>跨平台</li>
<li>构建C++</li>
<li>简化Makefile</li>
</ul>
</div>

<div class="note-slide">
<div align="center"> </div>
</div>

<h2>快速使用</h2>

<div class="note-slide">
<pre><code class="language-cmake"># cmake至少3.16以上
cmake_minimum_required(VERSION 3.16)
# 工程名
project(cmake_study)
# 设置C++版本
set(CMAKE_CXX_STANDARD 14)
# 可执行文件
add_executable(main main.cpp)
</code></pre>
</div>

<h2>子目录嵌套</h2>

<div class="note-slide">
<pre><code class="language-cmake">add_subdirectory(libhello)
</code></pre>
</div>

<h2>动态库</h2>

<div class="note-slide">
<pre><code class="language-cmake"># 生成
add_library(hello SHARED hello.cpp hello.h)
# 使用
target_link_libraries(MY_EXE hello)
</code></pre>
</div>

<h2>静态库</h2>

<div class="note-slide">
<pre><code class="language-cmake"># 生成
add_library(world STATIC hello.cpp hello.h)
# 使用
link_libraries(world)
</code></pre>
</div>

<h2>目录结构</h2>

<div class="note-slide">
<pre><code class="language-shell">src
├── CMakeLists.txt
├── libhello
│   ├── CMakeLists.txt
│   ├── hello.cpp
│   └── hello.h
├── main.cpp
└── simple_test.cpp

</code></pre>
</div>

<h2>致谢</h2>

<div class="note-slide">
<ul>
<li>感谢大家的给我的建议！</li>
<li>求一键三连！</li>
</ul>
</div>
