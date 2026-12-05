---
layout: post
title: "CMake新手快速入门"
date: 2024-07-18
description: "视频文字版：CMake新手快速入门"
note_slug: cpp-cmake_start
---

<div class="note-source">
  <strong>视频文字版</strong> &middot;
  <a href="{{ '/teaching/cpp-cmake_start.html' | relative_url }}">配套幻灯片</a> &middot;
  <a href="https://www.bilibili.com/video/BV1wx4y147wX" target="_blank" rel="noopener">Bilibili 视频</a>
</div>

<h2>CMake新手快速入门</h2>

<div class="note-slide">
<h4>目录</h4>
<ol>
<li>生成二进制文件 add_executable</li>
<li>设置宏 -DKey=Value</li>
<li>生成静态库与动态库 add_library</li>
<li>引入三方库 find_package</li>
<li>其他命令</li>
</ol>
</div>

<h2>生成二进制文件</h2>

<div class="note-slide">
<h4>CMake-Hello World</h4>
<ul>
<li>CMake固定文件名称CMakeLists.txt</li>
<li>查看版本号</li>
</ul>
<pre><code class="language-bash">cmake --version
</code></pre>
<ul>
<li>最简单的CMakeLists.txt</li>
</ul>
<pre><code class="language-cmake">cmake_minimum_required(VERSION 3.16)
project(cmake_study)
set(CMAKE_CXX_STANDARD 14)
add_executable(main main.cpp)
</code></pre>
</div>

<div class="note-slide">
<h4>构建与编译</h4>
<ul>
<li>常用构建系统：<ul>
<li>Makefile</li>
<li>Ninja: 编译速度很快的工具</li>
</ul>
</li>
</ul>
<pre><code># 查看可用的构建系统
cmake --help 
cmake -S . -B build
# 通用编译命令
cmake --build build
# 使用Ninja编译，注意Ninja首字母要大写
cmake -S . -B build -G Ninja
# 手动编译Ninja，这里是首字母小写
cd build &amp;&amp; ninja
</code></pre>
</div>

<div class="note-slide">
<h4>添加子目录</h4>
<pre><code>add_subdirectory(hello)
</code></pre>
</div>

<div class="note-slide">
<h4>设置源代码</h4>
<pre><code class="language-cmake">AUX_SOURCE_DIRECTORY(src SRC_FILES)
</code></pre>
</div>

<h2>给宏设置设置值</h2>

<div class="note-slide">
<h4>指定编译模式</h4>
<ul>
<li>常见的编译模式有：</li>
<li>Debug: 包含调试信息，不进行优化</li>
<li>Release: 不包含调试信息，进行优化</li>
<li>RelWithDebInfo: 包含调试信息，并进行优化</li>
<li>MinSizeRel: 尽可能减小生成文件的大小</li>
</ul>
<pre><code class="language-bash"># 设置默认编译模式
set(CMAKE_BUILD_TYPE Debug)
# 构建时设置编译模式
cmake -S . -B build -DCMAKE_BUILD_TYPE=Debug -DUSE_PQ=ON

</code></pre>
<ul>
<li>CMake默认编译的模式既不是Debug也不是Release。</li>
</ul>
</div>

<div class="note-slide">
<h4>设置参数默认值</h4>
<ul>
<li>CMake变量对大小写不敏感，但是建议使用大写。</li>
</ul>
<pre><code class="language-cmake">option(USE_PQ "Enable USE_PQ macro" OFF)
if (USE_PQ)
    add_compile_definitions(USE_PQ)
endif()
</code></pre>
</div>

<h2>引入三方库</h2>

<div class="note-slide">
<h4>引入头文件目录 target_include_directories</h4>
<ul>
<li>使用 include_directories 时，包含目录设置是全局的，会影响该目录下的所有目标。</li>
<li>使用 target_include_directories 时，可以为每个目标设置包含目录，并且可以指定这些目录的作用范围（PRIVATE、PUBLIC、INTERFACE），从而更灵活地管理依赖关系。</li>
</ul>
<pre><code class="language-cmake">include_directories(src/include)
target_include_directories(main PRIVATE src/include)
</code></pre>
</div>

<div class="note-slide">
<h4>查找库</h4>
<pre><code class="language-cmake">find_library(LIBS  lz4 /usr/local/lib)
</code></pre>
</div>

<div class="note-slide">
<h4>引入依赖链接库 target_link_libraries</h4>
<ul>
<li>注意：尽量用target_link_libraries，而不要用link_libraries，因为前者限制对目标文件生效，后者对所有文件生效。</li>
</ul>
<pre><code class="language-cmake">target_link_libraries(main PRIVATE ${LIBS})
link_libraries(${LIBS})
</code></pre>
</div>

<div class="note-slide">
<h4>find_package</h4>
<ul>
<li>REQUIRED 没找到会报错</li>
</ul>
<pre><code class="language-cmake"># 引入线程库
find_package(Threads REQUIRED)
# 引入google test测试库
find_package(GTest REQUIRED)
  target_link_libraries(gtest_test GTest::gtest GTest::gtest_main)
</code></pre>
</div>

<div class="note-slide">
<h4>FetchContent</h4>
<ul>
<li>运行时源码编译依赖包</li>
</ul>
<pre><code class="language-cmake"> include(FetchContent)
 FetchContent_Declare(
         googletest
         GIT_REPOSITORY https://github.com/google/googletest.git
         GIT_TAG v1.14.0
)
FetchContent_MakeAvailable(googletest)
add_executable(gtest_test gtest_test.cpp)
target_link_libraries(gtest_test gtest_main)
</code></pre>
</div>

<h2>生成库</h2>

<div class="note-slide">
<h4>生成静态库</h4>
<ul>
<li>会生成libhello.a</li>
</ul>
<pre><code class="language-c">add_library(world STATIC hello.cpp hello.h)
</code></pre>
</div>

<div class="note-slide">
<h4>生成动态库</h4>
<ul>
<li>会生成libhello.so</li>
</ul>
<pre><code class="language-cmake">add_library(hello SHARED hello.cpp hello.h)
</code></pre>
</div>

<div class="note-slide">
<h4>生成对象库</h4>
<ul>
<li>对象库非常适合在多个目标间共享编译结果，避免重复编译，提高构建效率。</li>
<li>对象库不生成最终的库文件（例如 .a 或 .so），而是生成目标文件（.o 或 .obj）。</li>
</ul>
<pre><code class="language-cmake">add_library(my_object_lib OBJECT src/my_lib.cpp)
add_library(my_static_lib STATIC $&lt;TARGET_OBJECTS:my_object_lib&gt;)
add_library(my_shared_lib SHARED $&lt;TARGET_OBJECTS:my_object_lib&gt;)
add_executable(my_executable src/main.cpp $&lt;TARGET_OBJECTS:my_object_lib&gt;)
</code></pre>
</div>

<h2>其他命令</h2>

<div class="note-slide">
<h4>设置输出路径</h4>
<pre><code class="language-cmake"># static library
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY ${CMAKE_CURRENT_LIST_DIR}/lib)
# shared library
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY  ${CMAKE_CURRENT_LIST_DIR}/bin)
# executable file
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_CURRENT_LIST_DIR}/bin)
# install directory
set(CMAKE_INSTALL_PREFIX ${PROJECT_SOURCE_DIR}/install)
</code></pre>
</div>

<div class="note-slide">
<h4>find_path用法</h4>
<ul>
<li>查找一个头文件</li>
</ul>
<pre><code class="language-cmake">find_path(LZ4_INCLUDE_DIR lz4.h /opt/homebrew/Cellar/lz4/1.9.4/include ${CMAKE_SOURCE_DIR}/ModuleMode)
</code></pre>
</div>

<div class="note-slide">
<h4>foreach</h4>
<pre><code class="language-cmake">file(GLOB_RECURSE SRC_FILES "${PROJECT_SOURCE_DIR}/src/*.cpp")
foreach (test_source ${SRC_FILES})
    get_filename_component(test_filename ${test_source} NAME)
    string(REPLACE ".cpp" "" test_name ${test_filename})
    message(STATUS, "exec = ${test_name}")
    add_executable(${test_name} EXCLUDE_FROM_ALL ${test_source})
endforeach ()
</code></pre>
</div>

<h2>谢谢</h2>

<div class="note-slide">
<blockquote>
<p>希望本视频对您有所帮助，如果喜欢请点赞，谢谢！</p>
</blockquote>
</div>
