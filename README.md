# 资源导航

精选网站、在线工具与网盘资源的导航站。纯静态，无后端，零成本部署。

在线地址：

- GitHub Pages：`https://3208259164.github.io/XuetongNavigator/`
- Cloudflare Pages：`https://<项目名>.pages.dev`

## 特点

- 4847 条资源、23 个一级分类、402 个子分类
- 每条资源一个详情页（4847 个），另有 545 个工具与专题详情页
- 22 篇隐私指南，译自 PrivacyTools.io（原文 CC0）
- 每日自动巡检，两次确认 404 才判定失效；被拦截与未连通单独标注
- 搜索支持中文、拼音全拼、首字母、网址匹配
- 图标全部本地化，图标缺失时用首字母色块兜底
- 浅色 / 深色双主题，跟随系统或手动切换
- 收藏存在浏览器本地，不需要账号
- 移动端优先，桌面端左侧分类栏 + 多列卡片
- PWA：可装到桌面，离线可看已缓存页面
- 零第三方依赖，加载即用

## 目录结构

```
index.html              首页（含无 JS 时可读的分类静态段）
404.html                404 页
offline.html            离线页
about.html              关于、收录原则与反馈
assets/style.css        样式
assets/app.js           前端逻辑
data/links.json         全部站点数据
data/cats.json          分类树与计数
data/health-lite.json   巡检结果（轻量，详情页读取；全量 health.json 只作 CI artifact，不入库）
data/topics.json        专题文章索引
data/bodies.json        详情页正文段落
icons/                  站点图标
s/                      每条资源的详情页
p/                      工具与专题详情页
a/                      隐私指南译文
c/                      分类页
og/                     分享卡片图
manifest.webmanifest    PWA 清单
sw.js                   Service Worker
sitemap.xml             站点地图
tools/                  巡检、质量审计、静态重建脚本
.github/workflows/      巡检与部署流程
```

## 本地预览

必须通过 HTTP 访问（数据用 fetch 加载，file:// 打不开）：

```bash
python3 -m http.server 8099
# 浏览器打开 http://127.0.0.1:8099
```

## 部署

### GitHub Pages

仓库 Settings → Pages → Source 选 `Deploy from a branch`，分支 `main`，目录 `/`。

### Cloudflare Pages

1. 登录 Cloudflare Dashboard → Workers & Pages → Create → Pages
2. 连接 Git 仓库，选择本仓库
3. 构建命令留空，输出目录填 `/`
4. Deploy

之后每次 push 自动重新部署。

## 分类与权重

站点按权重排序，权重高的分类排在前面，同类内按条目权重降序：

| 顺序 | 分类 | 权重 | 条数 |
|---|---|---|---|
| 1 | 推荐 | 100 | 4 |
| 2 | 马列经典 | 95 | 26 |
| 3 | 图书馆与文献 | 90 | 321 |
| 4 | 安全与开源 | 85 | 250 |
| 5 | AI 工具 | 84 | 237 |
| 6 | 学术科研 | 83 | 188 |
| 7 | 编程开发 | 82 | 257 |
| 8 | 资源搜索 | 80 | 244 |
| 9 | 网盘资源 | 78 | 66 |
| 10 | 在线工具 | 75 | 608 |
| 11 | 学习资料 | 72 | 327 |
| 12 | 素材设计 | 68 | 133 |
| 13 | 地球与宇宙 | 66 | 26 |
| 14 | 软件应用 | 65 | 412 |
| 15 | 浏览器扩展 | 64 | 37 |
| 16 | 系统与镜像 | 63 | 208 |
| 17 | 影视 | 62 | 307 |
| 18 | 动漫漫画 | 60 | 43 |
| 19 | 古籍文史 | 59 | 10 |
| 20 | 音乐音频 | 58 | 114 |
| 21 | 游戏 | 55 | 81 |
| 22 | 社区资讯 | 50 | 623 |
| 23 | 其他 | 10 | 324 |

调整顺序只要改 `data/cats.json` 里各分类的 `weight`，以及 `data/links.json` 里每条记录的 `weight`。

## 数据格式

`data/links.json`：

```json
{
  "count": 4847,
  "updated": "2026-12-25",
  "cats": ["在线工具", "..."],
  "links": [
    {
      "id": "l0020",
      "name": "123apps",
      "url": "https://123apps.com/cn",
      "desc": "在线格式转换工具",
      "cat": "在线工具",
      "sub": "格式转换",
      "icon": "icons/l0020.png",
      "py": "123apps",
      "pyi": "123apps",
      "src": ["xzjs"],
      "risk": [],
      "status": "ok"
    }
  ]
}
```

字段说明：

| 字段 | 含义 |
|---|---|
| id | 唯一编号，图标文件名与之对应 |
| py / pyi | 拼音全拼 / 首字母，供搜索用 |
| src | 数据来源标记 |
| risk | 风险标记（影视资源 / 网盘资源 / 盗版破解），仅作提示 |
| status | ok / dead，死链巡检后更新 |

## 数据来源与说明

初始数据合并自三个公开导航站的分类整理（硬核指南、全网资源大合集、小众技术工具库），按域名去重后人工归类，后续持续人工增补与清理。

本站只收录网站名称、简介与链接，不存储、不代理、不镜像任何内容，内容版权归各站点所有。如认为某条收录不妥，可在 Issues 提出，会及时处理。

巡检结果里的被拦截与未连通只表示自动检测没有通过，可能是反爬、地区限制或需要代理，不代表站点失效；只有连续两次返回 404 或 410 才标记失效。

## 许可

- 站点代码（HTML、CSS、JavaScript、tools 下的脚本）采用 MIT 许可，见 LICENSE。
- 条目整理与说明文字采用 CC BY 4.0，转载注明来源即可。
- a/ 目录下的隐私指南译文原作为 CC0，译文同样以 CC0 提供。

## 更新记录

- 2026-11-25 首次发布，995 条站点数据，16 个大类
- 2026-11-27 首页改为分类区块布局，数据请求加版本串与缓存
- 2026-11-28 专题列表页每项一句话；5 条死链清理；新增 4 个同类站点
- 2026-11-29 详情页加反馈面板与 about 页；详情页显示开源标识与巡检状态
- 2026-11-30 数据清理：删 9 条重复与失效条目，修正 40 条子分类、23 条乱码描述；新增 tools/audit_quality.py 质量审计（重复 URL/名称、分类计数、乱码、图标、巡检异常），已接入每日巡检
- 2026-12-11 新增 13 条资源（Squoosh、Ray.so、Carbon、ExplainShell、JustWatch、archive.today、Consensus、Elicit、Raindrop.io、Downdetector、Every Noise at Once、Music For Programming、Library Genesis）；子分类归一化，91 条归位，清掉采集站栏目名与两个空子类；详情页巡检提示改为可能打不开并给出原因
- 2026-12-12 新增 7 条自托管 AI 研究工具（Open Notebook、Khoj、Kotaemon、SurfSense、RAGFlow、PaperQA、GPT Researcher），描述注明需要自行部署
- 2026-12-16 数据大更新：1665 → 5511 条；随后六轮低质清理 5511 → 4849（删确认失效、网盘分享页、推广链接、生成器、空壳等）
- 2026-12-18 首页首屏改读 data/home.json 预览，全量 links.json 懒加载；「我的收藏」页内加导出/导入；关于与反馈页加论坛入口
- 2026-12-19 Anna's Archive 去重并补备用入口；新增 14 条；补 1496 个站点图标；4 个隐私云盘工具挪到「系统与镜像」
- 2026-12-21 删 8 条同站重复；清 38 个孤儿图标；图标再补 523 个（有图标 3528 / 4846）
- 2026-12-22 修复一批问题：导入收藏幽灵条目、SW 预缓存键与 data 缓存淘汰、巡检时区、死链复检判定、404/robots/beginner 绝对路径、audit_quality 改读 health-lite、CI 顺序与 skip ci、sitemap 加 lastmod、空子类过滤、路由与标题同步
  - 同批：README / about.html 的统计数字与分类表按当前数据校准
- 2026-12-23 收藏导出 / 导入支持 7 种格式（HTML、JSON、CSV、MD、OPML、XBEL 等，导入带预览）；收藏可手动添加站外链接；图标改 WebP（3529 个，体积约降到三分之一）；巡检公告只保留最新一条
- 2026-12-24 详情页新增本机编辑（名称 / 简介 / 标签 / 长介绍，存浏览器、可复制 JSON 回写）；影视分类新增 2 条；新增 tools/video-sources.json（影视聚合源订阅清单）
- 2026-12-25 补图标 1000 个（有图标 4529 / 4847，93.4%）；删 1 条死站、清 26 个空子类、717 条短简介扩写；新增 data/health-history.json 巡检历史（详情页显示「近 N 天 X/N 正常」）
- 2026-12-26 详情页编辑加「导入修改 JSON」；首页加 Service Worker 新版就绪提示条；搜索框聚焦即预取 links.json（首字不用等）；死链卡片沉底并标「已失效」；新增 feed.xml（RSS 2.0，最新收录 60 条）
- 2026-12-27 巡检状态变更时自动重建分类页 / 首页 / sitemap / feed（修掉 CI 死锁）；SW 缓存豁免改白名单（带 ?d= 的巡检文件不再长期留缓存）；首页页脚加「巡检动态」；卡片加「境外被拦 / 环境不通」角标；README / about / 侧栏数字改由 tools/gen_counts.py 注入
