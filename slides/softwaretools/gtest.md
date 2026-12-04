title: GoogleTest & Catch2
+++++

# GoogleTest & Catch2
单元测试
> 姚军 Jason@我不是匠人

---

## 今日安排
- BUG
- CMake
- Google Test
- CTest
---

# BUG

----

## 现象
--
- 正常版本
```sh
gcc -Wall -Wextra -g -c listAddStart.c   -o listAddStart.o
gcc listAddStart.o   -o listAddStart
```
--
- 加入asan
```sh
gcc -Wall -Wextra -g -fsanitize=address,leak,undefined -c listAddStart.c -o listAddStart.o
gcc -fsanitize=address listAddStart.o -o listAddStart
```
--
- 改为Clang
```sh
clang -Wall -Wextra -g -fsanitize=address,leak,undefined -c listAddStart.c   -o listAddStart.o
clang listAddStart.o   -o listAddStart
```

----

## 原因
--
- 只增加了编译参数，未正确链接相关的asan库
```sh
-fsanitize=address
```
- 在编译和链接对应的库
--
```sh
clang -Wall -Wextra -g -fsanitize=address,leak,undefined -c listAddStart.c -o listAddStart.o
clang -fsanitize=address listAddStart.o -o listAddStart
```
--
> 解BUG往往是提升技术最快的方式

---

# CMake

----

## 编译参数与链接参数
--
- 对全部目标生效
```c
add_compile_options(-fsanitize=address)
add_link_options(-fsanitize=address)
```
--
- 只对指定target生效
```c
add_executable(MyExecutable main.c)
target_compile_options(MyExecutable PRIVATE -fsanitize=address,leak,undefined)
target_link_libraries(MyExecutable PUBLIC -fsanitize=address,leak,undefined)
```

----

## 安装
- 可执行文件
- 静态库和动态库
- 头文件
- 配置文件

--
```sh
cmake --install
make install
```

----

## 编写安装命令
```c
# 安装可执行文件
install(TARGETS MyExecutable DESTINATION /bin)
# 安装库文件
install(TARGETS MyLibrary DESTINATION /lib)
# 安装头文件
install(DIRECTORY src/include DESTINATION /include)
# 安装配置文件
install(FILES myconfig.conf DESTINATION /config)
```
--
- 默认安装到/usr/local再拼接上CMakeLists.txt中设置的路径
--
- 安装到指定目录
```sh
cmake -DCMAKE_INSTALL_PREFIX=/your/path ..
cmake --install . --prefix /your/path # 不会带上/usr/local的前缀
make install DESTDIR=/your/path #会带上/usr/local的前缀
```

---

# Google Test

----
## 引入gtest
- 新手
    - 下载google test
    - 移动到当前项目
    - 设置gtest为子目录
--
- 老手
```
find_package(GTest REQUIRED)
```
--
- 用法
```
target_link_libraries(main GTest::gtest GTest::gtest_main)
```

----

## 示例
```c
#include "gtest/gtest.h"

int add(int a, int b) {
    return a + b;
}

TEST(AddFunctionTest, AddTest) {
    EXPECT_EQ(add(2, 3), 5);
    EXPECT_EQ(add(0, 0), 0);
    EXPECT_EQ(add(-1, 1), 0);
}
```
--
> 不用写Main函数
--
```
ASSERT_TRUE(A);
EXPECT_EQ(A,B);
```

----
## 夹具
- 在执行测试前和执行测试后有一些公共逻辑，类似于夹具把测试用例固定住，而避免在测试用例中重复编写
    - SetUp() 测试执行前的“构造函数”
    - TearDown() 测试执行后的“析构函数”

--
```c
class BasicKVTest : public ::testing::Test {
    void SetUp() override {}
    void TearDown() override {}
}
TEST_F(BasicKVTest, BasicKVCreate) {

}
```
----
## 执行指定测试用例
- 在用例名称前面设置DISABLED_
```c
TEST_F(BasicKVTest, DISABLED_BasicKVCreate) {

}
```
--
- 执行指定用例
```c
./my_tests --gtest_filter=MyTestSuite.TestCase1
./my_tests --gtest_filter=MyTestSuite.*
./my_tests --gtest_filter=-MyTestSuite.TestCase2
./my_tests --gtest_filter=MyTestSuite.TestCase1:AnotherTestSuite.TestCase3
```
--
- `*` 代表匹配任意字符
- `:` 代表并列。
- `-` 用于排除特定测试用例。

---

# CTest
----
## CTest
> CMake提供的用于自动化执行测试的工具
--
```
enable_testing()
```
--
- 添加到测试
```
add_test(NAME MyTestExecutable COMMAND my_tests)
gtest_add_tests(TARGET MyTestExecutable)
gtest_discover_tests(MyTestExecutable)# CMake 3.10+动态发现测试
```
--
- 运行测试

```sh
ctest # 运行全部测试
ctest -I 3 # 从索引3开始运行到结尾
ctest -R MyTest # 正则表达式
```
