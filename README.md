# DB & LLM Systems

个人学习资源导航站，整理 [CMU 15-445](https://15445.courses.cs.cmu.edu/)（Introduction to Database Systems）课程资料，按学期分类存放讲座与视频入口。

本站基于 **Jekyll** 构建，页面布局与导航由模板自动生成，讲座数据以 YAML 结构化存储，新增内容无需手写 HTML。

## 本地运行

```bash
git clone --recursive git@github.com:SYaoJun/syaojun.github.io.git
bundle install          # 首次安装依赖
bundle exec jekyll serve --livereload
```

然后访问 <http://127.0.0.1:4000>。

> 幻灯片编译器在子模块 [`SYaoJun/slides-builder`](https://github.com/SYaoJun/slides-builder) 中，
> 克隆时要带 `--recursive`；已克隆过的仓库补拉：`git submodule update --init`。

> 系统 Ruby 较旧（如 macOS 自带 2.6.x）时，`bundle install` 若遇到 gem 写入权限问题，可先执行 `bundle config set --local path vendor/bundle` 将依赖安装到项目目录。

## 项目结构

```
├── _config.yml          # 站点配置（标题、作者、collection 等）
├── _layouts/            # 页面布局（default / page / semester）
├── _includes/           # 头部、侧边栏、页脚片段
├── _data/
│   ├── semesters.yml    # 学期元数据（侧边栏与课程卡片自动生成）
│   ├── lectures.yml     # 各学期讲座列表
│   ├── i18n.yml         # 中英文案表（导航、表头、按钮等界面文字）
│   └── slides.yml       # Teaching 条目表（标题 / 领域 / Slides / Video / Blog / Code / 时间）
├── _semesters/          # 学期页面（collection，自动生成 /lectures-*.html）
├── slides/              # Teaching 的 Markdown 源文件（按主题分目录，不参与 Jekyll 构建）
├── teaching/            # 编译生成的 slides 页面与共享静态资源
├── tools/               # 站点脚本；slides-builder 子模块负责 Markdown → HTML 编译
├── assets/              # 站点样式、脚本与双语切换（i18n.js / i18n-data.js）
├── index.html           # 主页
├── about.html           # 关于课程 / FAQ
├── lectures.html        # 讲座与视频总览
├── teaching.html        # Teaching 时间线（按时间倒序）
└── category.html        # Teaching 目录（按领域分组）
```

## 维护指南

**添加一个新学期**（以 2027 秋为例）：

1. 在 `_data/semesters.yml` 追加一条元数据（`slug` 需唯一，`url` 为页面地址）：
   ```yaml
   - slug: 2027-fall
     name: 2027秋
     en: Fall 2027
     url: /lectures-2027-fall.html
     course_url: https://15445.courses.cs.cmu.edu/fall2027/
     desc: CMU 15-445/645 Fall 2027 学期课程。
   ```
2. 新建 `_semesters/2027-fall.md`：
   ```markdown
   ---
   title: 2027秋 · CMU 15-445 数据库系统
   description: CMU 15-445/645 Fall 2027 学期课程讲座与视频入口。
   slug: 2027-fall
   permalink: /lectures-2027-fall.html
   ---
   ```
3. 在 `_data/lectures.yml` 追加该学期的讲座列表。讲座条目可选 `video: { label, url }` 字段，未提供时页面渲染为「TODO」：
   ```yaml
   - slug: 2027-fall
     items:
       - num: 01
         topic: 关系模型与代数
       - num: 02
         topic: 现代 SQL
         video:
           label: 飞书文档
           url: https://example.com/
   ```

**补全已有学期的讲座/视频**：直接编辑 `_data/lectures.yml` 中对应 `slug` 下的 `items` 即可，页面会自动更新。

**导入 feynman 课件**：

```bash
uv run --with-requirements tools/requirements.txt python tools/import_feynman.py
```

脚本从本地 feynman 仓库（默认 `/Users/yaojun/feynman`，可用 `--feynman-root` 覆盖）拷贝 `SELECTION` 中列出的 Markdown 及其引用图片到 `slides/<topic>/`，为每份课件写入 `title` front matter，并重新生成 `_data/slides.yml`（扁平条目表，每条带 `domain`）。新增或调整课件时修改脚本顶部的 `SELECTION` / `TITLE_OVERRIDES` 后重跑即可。

**新增 / 更新 Teaching Slides**：

Slides 使用与 `feynman` 相同的生成方式（Reveal.js + Python-Markdown），编译器是独立仓库的子模块 `tools/slides-builder`，源文件按主题放在 `slides/`，编译后输出到 `teaching/`。

1. 编写 `slides/<topic>/<deck>.md`（如 `slides/db/mvcc.md`），也可以直接放在 `slides/<deck>.md`。分隔符与 feynman 一致：
   - `---`：新的横向幻灯片（章节）
   - `----`：当前章节内的纵向幻灯片
   - `--`：fragment，逐步显示
   - `++++`：auto-animate 分步
   - `+++++`：front matter 与正文的分隔线

   文件开头可写 `title`、`author`、`departments`（含图片）、`bilibili`，参考 `slides/cmu-15445-lec01.md`：
   ```yaml
   title: Relational Model & Algebra
   author:
     name: 姚军
     url: https://space.bilibili.com/30639161
   departments:
     - name: B站：我不是匠人
       url: https://space.bilibili.com/30639161
       img: ./img/head.jpg
   bilibili: https://www.bilibili.com/video/BV...
   ```
2. 编译（Python 3.10+，推荐 uv）：
   ```bash
   uv run --with-requirements tools/slides-builder/requirements.txt python tools/slides-builder/build_slides.py
   # 只编译单个文件
   uv run --with-requirements tools/slides-builder/requirements.txt python tools/slides-builder/build_slides.py slides/db/mvcc.md
   ```
   输出为 `teaching/<topic>-<deck>.html`（顶层文件输出为 `teaching/<deck>.html`），Reveal / KaTeX 等共享资源位于 `teaching/static/`。全量编译会自动清理不再对应任何 Markdown 的旧页面与未引用图片。
3. 在 `_data/slides.yml` 追加一条记录（导入脚本会自动完成）：
   ```yaml
   - title: "CMU 15-445/645 · Lecture 01: Relational Model & Algebra"
     domain: Database Systems
     slides: /teaching/db-cmu-15445-lec01.html
     video: https://www.bilibili.com/video/BV...
     blog: /2026/10/09/git-submodule-guide.html
     code: https://github.com/SYaoJun/example
     date: "2022-08-30"
   ```
   `slides.yml` 是一张扁平表：`domain` 决定 `/category.html` 里的分组，`date` 决定 `/teaching.html` 的倒序位置。
   `date` 建议写 `YYYY-MM-DD`（按字符串排序），也可以写 `2022 Fall` 这类标签；留空时详情列显示横线，并排在时间线末尾。
   `code` 填写示例代码仓库或示例目录，站内路径与 `https://` 外链都支持；`video` / `blog` / `code` 留空时显示为横线。

**生成视频文字版（Blog）**：

`video` 非空的条目可以生成逐页文字版文章：

```bash
uv run --with-requirements tools/requirements.txt python tools/build_notes.py
# 只查看将生成哪些文件
uv run --with-requirements tools/requirements.txt python tools/build_notes.py --dry-run
```

脚本读取 `_data/slides.yml`，把对应 `slides/<topic>/<deck>.md` 按幻灯片顺序展开为文章，写入 `_posts/<视频发布日期>-<slug>.md`（同时出现在 `/blogs.html`），并把文章地址回填到该条目的 `blog` 字段；图片复用 `teaching/static/img/`，无需额外拷贝。新增或调整视频后重跑即可。

> `slides/` 与 `tools/` 已在 `_config.yml` 中排除，不会进入站点；`teaching/` 下的 HTML 与 static 是构建产物，需要一并提交，GitHub Pages 才能直接访问。

## 中英双语

站点默认中文，右上角语言按钮（EN / 中文）可切到英文；选择存在 `localStorage`（key 为 `site-lang`），
刷新后保持，也可以用 <https://syaojun.github.io/?lang=en> 直接指定。

三层机制：

| 场景 | 写法 | 例子 |
|---|---|---|
| 界面短文案 | `data-i18n="key"`，文字从 `_data/i18n.yml` 取 | 导航、表头、按钮、空状态 |
| 含标签的短文案 | `data-i18n-html="key"` | 首页个人简介（内含 `<span>`） |
| 长篇正文 | `<div data-lang-block="zh">…</div><div data-lang-block="en">…</div>` 两套并存 | `about.html`、学期页标题与描述 |

切换逻辑在 `assets/i18n.js`：它先读 `?lang=`、再读 `localStorage`，在 `<head>` 里就把 `<html data-lang>` 定下来，
避免两套正文同时闪出；`data-lang-block` 的显隐规则在 `assets/style.css` 与 `_includes/head.html`（关键样式内联）各有一份，改时同步。

**新增文案**：在 `_data/i18n.yml` 加 `key: {zh: 中文, en: English}`，模板里写 `<span data-i18n="key">中文</span>`；
行内默认值写中文，未启用 JS 时也能正常阅读。

**已知范围**：文章正文（`_posts/`）与课件标题仍只有中文；课件要双语时在 `_data/slides.yml` 加 `title_en` 字段，
`teaching.html` / `category.html` 已支持按语言显示。

## 部署

- **GitHub Pages**：推送到仓库后，在仓库 Settings → Pages 中开启即可。若部署到项目页（`username.github.io/仓库名/`），需把 `_config.yml` 中的 `baseurl` 改为 `"/仓库名"`。
- **本地静态托管**：`bundle exec jekyll build` 生成的 `_site/` 目录可直接部署到任意静态托管平台。
