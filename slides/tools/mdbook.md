title: mdBook-制作自己的电子书
+++++


# mdBook-制作自己的电子书
> 姚军

> 2024-07-08

---

## 目录

1. [安装](#安装)
2. [部署](#部署)


---

## 简介
- mdBook是一个用Rust编写的静态网站生成器，它使用Markdown文件作为输入，并生成一个漂亮的HTML网站。
- 开源代码在GitHub上：https://github.com/rust-lang/mdBook
- 官方文档：https://rust-lang.github.io/mdBook/

---

# 如何本地运行mdBook

---

## 安装

```sh
# 安装mdbook
cargo install mdbook
# 查看版本
mdbook --version
# 初始化
mdbook init mybook
# 启动服务
mdbook serve
# 生成静态页面
mdbook build
# 本地运行
mdbook serve --open
``` 

----

## 建议
- 运行时在summary.md中添加目录，可以自动创建该文件。

---

# 如何将mdbook发布到github

----

## 部署
1. 直接将静态文件book发布到github的gh-pages分支。
2. 通过github action自动构建并发布。

> [推荐用模版](https://github.com/lzzsG/mdBook-pages-template)


---

# 谢谢

>希望本工具能提高您的工作效率