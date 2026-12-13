# 页面生成脚本

这里是从项目开始积累下来的页面生成脚本。站点上的 1643 个详情页、23 个分类页、
545 个隐私专题页、22 篇指南、sitemap 都是用它们批量生成的。

## 为什么要放进仓库

这些脚本和 `data/longdesc.json` 原先只存在维护者的本地目录里。一旦换机器或目录丢失，
已生成的页面就无法复现：详情页里的补充介绍是生成时写进 HTML 的，源文件不在仓库里就补不回来。
所以脚本与长介绍源文件一起入库，保证任何一台机器都能从 `data/` 重新生成整站。

## 数据源

| 文件 | 用途 |
|---|---|
| `data/links.json` | 站点条目（1643 条），生成 s/ 详情页、c/ 分类页、首页静态段、sitemap |
| `data/longdesc.json` | 站点补充介绍（53 条 106 段），生成时写进 s/ 详情页的 `.long` 区块 |
| `data/security.json` | 隐私工具（545 条），生成 security*.html |
| `data/guides.json` / `guides_tools.json` | 指南文章，生成 guides.html 与 a/ 页面 |
| `data/books.json` | 书库，books.html 前端直接读，无需生成 |
| `data/health.json` | 巡检结果，详情页与首页读取 |

## 脚本对照

| 脚本 | 生成 |
|---|---|
| `gen_pages.py` | `s/<id>.html` 详情页（信息卡、补充介绍、同类站点、反馈） |
| `build_split.py` | `security.html` 与 9 个大类页 |
| `build_detail.py` | `p/<slug>.html` 隐私工具详情页 |
| `build_guides.py` | `guides.html` 与 `a/<slug>.html` 指南正文 |
| `make_sitemap.py` | `sitemap.xml`，扫描全站 html |
| `../rebuild_static.py` | `c/` 分类页、首页静态段、sitemap 兜底重建 |

## 路径

所有脚本都按 `__file__` 定位仓库根目录，不需要再改常量，克隆下来直接运行。

详情页只有一个生成器：`tools/build/gen_pages.py`。`rebuild_static.py --missing` 会自动调用它补缺页，
两者不要各写一套模板（旧的基础模板已停用）。

`rebuild_static.py` 直接运行：

```
python3 tools/rebuild_static.py            # 重建分类页、首页静态段、sitemap
python3 tools/rebuild_static.py --check    # 只检查不写入
python3 tools/rebuild_static.py --missing  # 给缺详情页的条目补基础页
```

## 改完数据后的固定顺序

1. 改 `data/links.json`（或 books / security）
2. `python3 tools/rebuild_static.py --missing`：补新条目的详情页、刷新分类页与 sitemap
3. 若改的是 `longdesc.json`：重跑 `gen_pages.py` 让补充介绍进入页面
4. 改 `assets/app.js` 顶部的 `DATA_VER`、`sw.js` 的 `VERSION`、`index.html` 里 `app.js?v=` 三处为同一个新版本串
5. 抽查详情页的 `og:url` 是否指向自身、`og:image` 是否对应分类

## 三个已经踩过的坑

**幂等陷阱**：生成脚本只能从不可变源读取，不能读自己的输出。曾有脚本读 `security.json` 后把译文写回同一文件的新字段，第二次运行时读到的是上一轮输出，46 条译文被静默清空。

**构建脚本会覆盖手写内容**：`build_split.py` 会整页重写 `security*.html`，任何手工加在该页的内容都会丢。手写内容请放在 `about.html` 这类不由脚本生成的页面。

**分类数量不会自动更新**：`rebuild_static.py` 只重建页面，`data/cats.json` 的 count 需要按 links 重算，否则分类页标题的数字对不上。
