title: C/C++字符串设计与实现
author:
  name: 姚军
  url: https://ics.nju.edu.cn/~jyy/

departments:
  - name: 知识星球：趣用编程
    url: https://www.nju.edu.cn/main.htm,
    img: ../db/img_mvcc/tom.jpg

  - name: B站：我不是匠人
    url: https://cs.nju.edu.cn/main.htm,
    img: ../db/img_mvcc/head.jpg
+++++


# C/C++字符串设计与实现

---

## 目录

1. C语言风格字符串
2. C++风格字符串
3. 德国字符串
4. Redis SDS 字符串
5. PostgreSQL varlena 字符串

---

## C语言中的字符串
- <red>长度</red>: 计算字符串的长度需要遍历整个字符串。
- <red>结束标识符</red>: 用`\0`表示字符串的结束。
<hr>
<img style="margin: 0 auto;" src="../db/img_mvcc/cstring.svg" width="500px" height="500px">

--

存在的问题：

--

  1.  如果字符串本身包含`\0`，则无法正确计算长度。
  2.  如果字符串没有`\0`，则可能读取超过缓存大小的数据。

---

## C++语言 std::string
- capacity 总容量
- size 已使用大小
- ptr 字符串指针

<hr>
<img style="margin: 0 auto;" src="../db/img_mvcc/stdstring.svg" width="800px" height="500px">

----

## std::string - 短字符串优化
- 短字符串可以 <red>就地</red> 存储。
- 将capacity特定的位作为长度，其他位直接存储字符串本身。
- 省去了每次访问字符串时分配缓冲区和指针解引用的开销。

<hr>
<img style="margin: 0 auto;" src="../db/img_mvcc/stdstring_short.png" width="500px" height="500px">

---

# 我们还能做得更好吗？

----

## 观察

-  大多数字符串都很短。
> 1. ISO国家/地区代码 (USA，DEU，GBR)，3个字符
> 2. IATA机场代码 (LHR，MUC)，3个字符
> 3. 枚举 (MALE/FEMALE/NONBINARY，YES/NO/MAYBE)，通常少于10个字符
> 4. ISBN (0465062881)，10或13位数字

-  字符串通常不会经常更改。
> 1. 节省修改时加的开销。
> 2. 节省分配记录总容量`capacity`的开销。


----

## 德国字符串
- 一种数据库中常用的字符串实现方式。
- 每个字符串都由一个128位 `struct` 表示。
- 删掉了32位的`capacity`字段。
- 分成<blue>短字符串</blue>和<green>长字符串</green>两种类型。
```c
union {
		struct {
			uint32_t length;
			char prefix[4];
			char *ptr;
		} pointer;
		struct {
			uint32_t length;
			char inlined[12];
		} inlined;
	} value;
```

----

## 德国字符串-短字符串
- 小于等于12个字符。
- 直接读取，没有指针解引用。

<img style="margin: 0 auto;" src="../db/img_mvcc/shortstring.svg" width="900px" height="700px">


----

## 德国字符串-长字符串
1. 长度: 32位，字符串最大4GB。
2. 前缀: 32位，可以存储4个字符。
3. 指针: 62位，指向字符串本身。
4. 存储类型: 2位，persistent, transient, temporary。

<img style="margin: 0 auto;" src="../db/img_mvcc/longstring.svg" width="900px" height="700px">

---

# 谢谢

>希望本视频对您有所帮助，如果喜欢请点一个免费的赞！


