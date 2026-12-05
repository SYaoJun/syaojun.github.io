---
layout: post
title: "高质量C/C++代码工具"
date: 2023-10-17
description: "视频文字版：高质量C/C++代码工具"
note_slug: cpp-coverage
---

<div class="note-source">
  <strong>视频文字版</strong> &middot;
  <a href="{{ '/teaching/cpp-coverage.html' | relative_url }}">配套幻灯片</a> &middot;
  <a href="https://www.bilibili.com/video/BV1wh4y1B7MM" target="_blank" rel="noopener">Bilibili 视频</a>
</div>

<h2>高质量C/C++代码工具</h2>

<h2>目录</h2>

<div class="note-slide">
<ol>
<li>代码覆盖率与可视化codecov</li>
<li>内存泄露检测工具asan</li>
<li>代码质量检测工具cppcheck</li>
<li>代码格式化工具clang-format</li>
<li>代码风格检查工具clang-tidy</li>
</ol>
</div>

<h2>我们为什么需要代码覆盖率？</h2>

<div class="note-slide">
<h4>高质量代码准则</h4>
<ul>
<li>没有测试过的代码肯定是错的</li>
<li>只关注代码覆盖率也是错的</li>
</ul>
</div>

<div class="note-slide">
<h4>单个文件的覆盖率</h4>
<ul>
<li>Ubuntu 22.04 LTS</li>
<li>安装lcov</li>
</ul>
<pre><code class="language-c">apt install lcov
g++ main.cpp -o main -fprofile-arcs -ftest-coverage
./main
lcov -c -d . -o main.info
genhtml -o html main.info      
</code></pre>
</div>

<div class="note-slide">
<h4>多个文件的覆盖率</h4>
<ul>
<li><code>--coverage</code>等同于编译参数<code>-fprofile-arcs -ftest-coverage</code>以及在链接时增加<code>-lgcov</code></li>
</ul>
<pre><code class="language-c">set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} --coverage")
</code></pre>
<ul>
<li>运行测试</li>
</ul>
<pre><code class="language-c">ctest
</code></pre>
</div>

<div class="note-slide">
<h4>生成测试报告</h4>
<pre><code class="language-bash">sudo apt install gcovr
gcovr -r . --html --html-details -o coverage.html
</code></pre>
</div>

<div class="note-slide">
<h4>配置GitHub流水线</h4>
<ul>
<li>创建一个名为<code>.github/workflows/coverage.yml</code>的文件</li>
<li>将CODECOV_TOKEN添加到GitHub的Secrets中</li>
</ul>
</div>

<h2>谢谢</h2>

<div class="note-slide">
<blockquote>
<p>如果喜欢请点赞收藏投币，谢谢！</p>
</blockquote>
</div>
