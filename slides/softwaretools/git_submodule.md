# git submodule
如何管理代码仓中依赖的其他仓库？
> 姚军 Jason@我不是匠人

----

## 大纲
- 子模块添加
- 子模块更新
- 子模块卸载
- 总结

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

----

## 总结

- 依赖越少，项目越健壮。
- 不想使用submodule，可以使用一个专门的文件commit_id文件记录每个代码仓库的提交编号，手动维护不同仓库的版本推进。（很麻烦，不推荐）
