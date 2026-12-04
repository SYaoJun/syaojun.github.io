title: Git
+++++

# Git
版本管理
> 姚军 Jason@我不是匠人

---

## 大纲
- git remote
- git cherry-pick
- git submodule
- git patch
- git reflog
- git reset
- git log -p


----

## git remote

```sh
git remote -v
git remote add origin https://
git remote remove origin
```

----

## 同时推送到github和gitee
```
git remote add origin <url1>
git remote set-url --add origin <url2>
git remote set-url --add origin <url3>
# 删除
git remote set-url --delete <name> <url>
# 推送
git push
```

----

## 检查签名状态
```sh
git log --show-signature
```
--
```sh
gpg: Signature made Mon 01 Jan 2024 12:34:56 CST
gpg:                using RSA key ABCD1234EF567890
gpg: Good signature from "Your Name <your@email.com>" [ultimate]
```

----

## 检查当前分支的最新提交是否已签名
```sh
git log --pretty=format:"%h %G? %aN: %s" -n 10
```
--
%G? 表示签名状态：
    - G：有效的签名（Good）
    - B：错误的签名（Bad）
    - U：无法验证的签名（Unknown）
    - N：未签名（None）

----

## git submodule

```sh
# 递归更新子模块
git submodule update --init --recursive
# 添加子模块
git submodule add <submodule_url>
git submodule add https://gitee.com/syaojun/sub.git 3rdparty/sub
# 更新子模块
git submodule update --remote
# 删除子模块
git submodule deinit project-sub-1
git rm project-sub-1

```