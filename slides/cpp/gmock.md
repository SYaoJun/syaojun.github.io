title: GMock C++模拟框架
+++++


# GMock C++模拟框架


---

## 应用场景
- TDD测试驱动开发
- 只提供接口未提供实现
- 运行成本较高

----

## GMock使用流程

1. 继承被 mock 的类，定义一个新的 Mock 类
2. 使用 GMock 提供的 mock 宏，用于实现 Mock 类的方法
3. 通过上面的 Mock 类，创建一个模拟对象
4. 通过 EXPECT_CALL 宏，控制模拟方法的返回值

----

## 类的虚函数Mock
- 实际类
- Mock类
```c
// 返回值，函数名，参数，函数标签override/const
MOCK_METHOD(bool, SetName, (const std::string&), (override));
MOCK_METHOD0(SetName, void()) // 0个参数
MOCK_METHOD1(SetName, bool(std::string&)) // 1个参数
MOCK_METHOD2(SetName, bool(std::string&, int)) // 2个参数
...
```

![class relation](../img/virtual_vs_non_virtual.png)

----

## 类的非虚函数Mock
- 实际类
- 接口类
- Mock类
- 代理类

> 代理类和Mock类同时继承接口类，实际类作为代理类的成员变量。



----

## EXPECT_CALL()用法
- 期望调用次数Times(n)
- 期望返回结果Return(n)
- 期望执行动作WillOnce()
- 至少调用次数AtLeast(n)
- 执行多个动作DoAll(action1, action2, ...)
```cpp
MockFoo foo;
EXPECT_CALL(foo, SetName("Mike"))
    .Times(AtLeast(3))
    .WillOnce(Return(1))
    .WillOnce(Return(0));
    .WillRepeatedly(Return(200));
```

----

## Action：控制被调用时的行为
- 函数指针
- lambda表达式
- 类成员
```cpp
int AddFunc(int a, int b) {
    return a + b + 1;
}
EXPECT_CALL(calc, Add(_, _)).WillOnce(Invoke(AddFunc));
class AddHelper {
    public:
    int Add(int a, int b) {
        return a + b + 1;
    }
};
AddHelper helper;
EXPECT_CALL(calc, Add(_, _))
    .WillOnce(Invoke(&helper, &AddHelper::Add))
```

----

## 总结
- GMock通常被用于Mock类方法，被Mock的方法通常是虚函数
- 非虚函数的方法需要实现代理类和接口类
- WillOnce()用于设定预期的行为，通过实际调用去检测是否符合预期
- 当B是A的成员变量时，可以MockB,检测A是否调用MockB的函数接口以及调用过几次。
```bash
// 运行特定测试
ctest --gtest_filter=FooTest.Bar
// 运行DISABLED测试
ctest --gtest_also_run_disabled_tests
```



