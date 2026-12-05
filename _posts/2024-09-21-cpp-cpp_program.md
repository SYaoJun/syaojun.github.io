---
layout: post
title: "《C++程序设计原理与实践》第2版"
date: 2024-09-21
description: "视频文字版：《C++程序设计原理与实践》第2版"
note_slug: cpp-cpp_program
---

<div class="note-source">
  <strong>视频文字版</strong> &middot;
  <a href="{{ '/teaching/cpp-cpp_program.html' | relative_url }}">配套幻灯片</a> &middot;
  <a href="https://www.bilibili.com/video/BV1JKt6euE6G" target="_blank" rel="noopener">Bilibili 视频</a>
</div>

<h2>《C++程序设计原理与实践》第2版</h2>

<div class="note-slide">
<blockquote>
<p>第27章：C++调用C 和 C调用C++</p>
</blockquote>
</div>

<h2>图书</h2>

<div class="note-slide">
<p><img class="float-left" src="{{ '/teaching/static/img/e6fff9fcc06f12ac.jpg' | relative_url }}" style="height:640px;max-width:900;width:50%;"/></p>
<p><img class="float-right" src="{{ '/teaching/static/img/d886f27d1843eda9.jpg' | relative_url }}" style="height:640px;max-width:900;width:50%;"/></p>
</div>

<h2>1. C++中调用C函数</h2>

<div class="note-slide">
<p><img class="float-right" src="{{ '/teaching/static/img/5e4ba2837e4df679.jpg' | relative_url }}" style="height:640px;max-width:900;width:50%;"/></p>
<ul>
<li>C语言函数命名方式跟C++不同</li>
<li>当需要在C++中调用C函数时，需要使用extern "C"{}包裹C函数声明，否则C++编译器会报错</li>
<li>本质上，extern "C"的意思就是告诉编译器使用C连接器的约定</li>
</ul>
</div>

<div class="note-slide">
<h4>C++调C: 一种更优雅的写法</h4>
<ul>
<li>在实现C头文件时主动对C++提供兼容</li>
<li>C++调用时无感知</li>
</ul>
<pre><code class="language-c">#ifdef __cplusplus
extern "C" {
#endif

int add(int x, int y);

#ifdef __cplusplus
}
#endif
</code></pre>
</div>

<h2>2. C中调用C++函数</h2>

<div class="note-slide">
<p><img class="float-right" src="{{ '/teaching/static/img/c1b427c5c68735af.jpg' | relative_url }}" style="height:640px;max-width:900;width:50%;"/>
- 你可以将C++库封装成C接口，使得C代码可以调用C++类和方法。关键在于使用extern "C"来防止名称修饰，并使用C结构体来包装C++类的实例。</p>
</div>

<div class="note-slide">
<h4>代码实现</h4>
<ul>
<li>提供一个把C++类实例包裹成C接口的函数</li>
</ul>
<pre><code class="language-c">#ifdef __cplusplus
extern "C" {
#endif

typedef struct MyClassWrapper MyClassWrapper;

MyClassWrapper* MyClass_create();
int MyClass_add(MyClassWrapper* wrapper, int a, int b);
void MyClass_destroy(MyClassWrapper* wrapper);

#ifdef __cplusplus
}
#endif
</code></pre>
</div>

<h2>总结</h2>

<div class="note-slide">
<ul>
<li>主要用extern "C" 来解决C++与C互相调用函数时名称修饰的问题。 </li>
</ul>
</div>
