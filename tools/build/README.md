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

## 版本串与浏览器冒烟

版本串不再手工同步。`tools/gen_version.py` 取 `data/links.json`、`data/cats.json`、`assets/style.css`、`assets/detail.css`、`assets/app.js` 的内容哈希前十位当版本串，一次写入三处：`index.html` 的 `app.js?v=`、`assets/app.js` 的 `DATA_VER`、`sw.js` 的 `VERSION`。

不用提交号或日期，是因为那样每次 push 都会换版本，Service Worker 激活时清空全部缓存，访客次次重下 860KB 的 links.json。用内容哈希，只有数据和前端真的变了才换版本，其余时间缓存照常命中。

改过上面任何一个文件，提交前跑一次：

```
python3 tools/gen_version.py          # 写入三处
python3 tools/gen_version.py --check  # 只校验，不一致退出 1
```

漏跑的话，`.github/workflows/version-check.yml` 的最后一步版本串与内容哈希一致会报错，CI 直接红。

`tools/smoke_test.py` 是浏览器冒烟，用 Playwright 跑十项断言：首页卡片渲染、首页无脚本异常、搜索有结果、点卡片可跳转、详情页标题、详情页返回入口、详情页收藏按钮、收藏写入本地、主题切换、分类页 content-visibility 生效。本地这样跑：

```
python3 -m http.server 8979 --bind 127.0.0.1 &
python3 tools/smoke_test.py http://127.0.0.1:8979
```

每次 push 由 `.github/workflows/smoke.yml` 自动执行，失败时把截图作为构建产物留存。

## 改完数据后的固定顺序

1. 改 `data/links.json`（或 books / security）
2. `python3 tools/rebuild_static.py --missing`：补新条目的详情页、刷新分类页与 sitemap
3. 若改的是 `longdesc.json`：重跑 `gen_pages.py` 让补充介绍进入页面
4. `python3 tools/gen_version.py`：按内容哈希重算版本串，一次写入 `index.html` 的 `app.js?v=`、`assets/app.js` 的 `DATA_VER`、`sw.js` 的 `VERSION` 三处
5. 抽查详情页的 `og:url` 是否指向自身、`og:image` 是否对应分类

## 三个已经踩过的坑

**幂等陷阱**：生成脚本只能从不可变源读取，不能读自己的输出。曾有脚本读 `security.json` 后把译文写回同一文件的新字段，第二次运行时读到的是上一轮输出，46 条译文被静默清空。

**构建脚本会覆盖手写内容**：`build_split.py` 会整页重写 `security*.html`，任何手工加在该页的内容都会丢。手写内容请放在 `about.html` 这类不由脚本生成的页面。

**分类数量不会自动更新**：`rebuild_static.py` 只重建页面，`data/cats.json` 的 count 需要按 links 重算。现在已内置重算并写回；早期版本漏了这步，表现为分类页标题的数字对不上。
