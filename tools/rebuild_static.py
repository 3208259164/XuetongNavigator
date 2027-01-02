#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""数据改动后，把「由数据决定的页面」重新生成一遍，避免数据与页面打架。

覆盖三类产物：
  1. c/*.html        分类页（标题里的条数、卡片列表、其他分类入口）
  2. index.html      首页 <!--STATIC_START--> 段（无 JS 时可见的静态卡片，每类前 8 条）
  3. sitemap.xml     /s/ 与 /c/ 的 URL 集合

不改动的：s/*.html 详情页（含人工撰写的长文，除非用 --missing 给缺页的条目补基础页）

用法：
  python3 tools/rebuild_static.py              # 重建分类页 + 首页静态段 + sitemap
  python3 tools/rebuild_static.py --check      # 只检查不一致，不写文件（退出码 1 表示有差异）
  python3 tools/rebuild_static.py --missing    # 额外为没有详情页的条目生成基础页
"""
import json
import os
import re
import subprocess
import sys
import html
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://3208259164.github.io/XuetongNavigator'
PER_CAT = 8  # 首页每个分类内联几条

# 分类 → 文件名。历史命名（AI 工具 → gongju）必须保留，否则旧链接会 404
SLUG = {
    '推荐': 'tuijian', '马列经典': 'maliejingdian', '图书馆与文献': 'tushuguanyuwenxian',
    '安全与开源': 'anquanyukaiyuan', 'AI 工具': 'gongju', '学术科研': 'xueshukeyan',
    '编程开发': 'bianchengkaifa', '资源搜索': 'ziyuansousuo', '网盘资源': 'wangpanziyuan',
    '在线工具': 'zaixiangongju', '学习资料': 'xuexiziliao', '素材设计': 'sucaisheji',
    '地球与宇宙': 'diqiuyuyuzhou', '软件应用': 'ruanjianyingyong', '浏览器扩展': 'liulanqikuozhan',
    '系统与镜像': 'xitongyujingxiang', '影视': 'yingshi', '动漫漫画': 'dongmanmanhua',
    '古籍文史': 'gujiwenshi', '音乐音频': 'yinyueyinpin', '游戏': 'youxi',
    '社区资讯': 'shequzixun', '其他': 'qita',
}


def esc(s):
    return html.escape(str(s if s is not None else ''), quote=True)


def load():
    links = json.load(open(os.path.join(ROOT, 'data', 'links.json'), encoding='utf-8'))
    cats = json.load(open(os.path.join(ROOT, 'data', 'cats.json'), encoding='utf-8'))['cats']
    return links['links'], sorted(cats, key=lambda c: -c.get('weight', 0))


def sort_key(x):
    """列表排序键：dead 沉底 → 权重降序；同分保持 links.json 原顺序。

    这里刻意**不掺**「巡检稳度分」（data/health-score.json）：那个文件每天随 7 天窗口变化，
    一旦参与静态页排序，每天都会有十几个 c/*.html 被判「与数据不一致」，CI 的 --check 报错、
    当天巡检结果就提交不了（2026-12-29 实际踩到）。稳度加权只在运行时生效（assets/app.js 的 effW/byRank，
    它拿到 health-score.json 后会重排一次）；静态页与 SEO 用纯权重顺序，副标题也写的「按权重排序」。
    """
    return (1 if x.get('status') == 'dead' else 0, -x.get('weight', 0))


def cat_slug(name):
    if name in SLUG:
        return SLUG[name]
    return re.sub(r'[^a-z0-9]', '', ''.join(__import__('pypinyin').lazy_pinyin(name)))


def card(it, prefix=''):
    ic = it.get('icon')
    if ic:
        ico = '<img src="%s%s" alt="" loading="lazy">' % (prefix, esc(ic))
    else:
        initial = (it.get('name') or '?').strip()[:1].upper()
        hue = 0
        for ch in it.get('name') or '':
            hue = (hue * 31 + ord(ch)) % 360
        ico = '<span style="color:hsl(%d,62%%,52%%)">%s</span>' % (hue, esc(initial))
    dead = it.get('status') == 'dead'
    badge = '<span class="tag-dead">已失效</span>' if dead else (
        '<span class="tag-warn">图片直链</span>' if it.get('flag') == 'img' else '')
    if it.get('alt'):
        badge += '<span class="tag-mir" title="同一站点还有 %d 个镜像 / 备用入口，点开可看">＋%d 镜像</span>' % (
            len(it['alt']), len(it['alt']))
    nm = esc(it['name']) + badge
    return ('<a class="card%s" href="%ss/%s.html" data-id="%s"><span class="ico-box">%s</span>'
            '<span class="meta"><span class="nm">%s</span><span class="ds">%s</span></span></a>'
            % (' is-dead' if dead else '', prefix, it['id'], it['id'], ico, nm, esc(it['desc'])))


# ── 1. 分类页
def build_cat_page(c, links, cats):
    name = c['name']
    items = sorted([x for x in links if x['cat'] == name], key=sort_key)
    others = ''.join('<a href="%s.html">%s</a>' % (cat_slug(o['name']), esc(o['name']))
                     for o in cats if o['name'] != name)
    descr = '%s分类下收录 %d 个站点：%s。' % (name, len(items), '、'.join(x['name'] for x in items[:6]))
    jsonld = json.dumps({
        '@context': 'https://schema.org', '@type': 'CollectionPage', 'name': name,
        'url': '%s/c/%s.html' % (SITE, cat_slug(name)),
        'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(items), 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'name': x['name'],
             'url': '%s/s/%s.html' % (SITE, x['id'])} for i, x in enumerate(items)]}},
        ensure_ascii=False, indent=1)
    return '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{name} - {n} 个站点 | 学通资源导航</title>
<meta name="description" content="{descr}">
<link rel="canonical" href="{site}/c/{slug}.html">
<link rel="alternate" type="application/rss+xml" title="学通资源导航 · {name}" href="../feed/{slug}.xml">
<meta property="og:type" content="website">
<meta property="og:title" content="{name} - {n} 个站点 | 学通资源导航">
<meta property="og:description" content="{descr}">
<meta property="og:image" content="{site}/og/og-home.png">
<meta property="og:url" content="{site}/c/{slug}.html">
<meta property="og:site_name" content="学通资源导航">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%232F6BFF'/%3E%3C/svg%3E">
<link rel="stylesheet" href="../assets/style.css">
{css}
</head>
<body>
<div class="wrap">
  <a class="back" href="../index.html">&#8592; 返回首页</a>
  <h1>{name}</h1>
  <div class="sub">共 {n} 个站点，按权重排序</div>
  <div class="grid">{cards}</div>

  <div class="others">
    <h2>其他分类</h2>
    <div class="other-links">{others}</div>
  </div>
</div>
{script}
<script type="application/ld+json">
{jsonld}
</script>
{cf}
'''.format(name=esc(name), n=len(items), descr=esc(descr), site=SITE, slug=cat_slug(name),
           css=cat_css(), cards=''.join(card(x, '../') for x in items), others=others,
           script=cat_script(), jsonld=jsonld, cf=cat_cf())


_cache = {}


# 分类页最多三百多张卡片，屏幕外的先跳过渲染；contain-intrinsic-size 用 auto，
# 记住上次渲染的真实高度，避免滚动条跳动。
LAZY_CARDS = """
.grid .card{content-visibility:auto;contain-intrinsic-size:auto 92px}
@media (prefers-reduced-motion:reduce){.grid .card{animation:none!important}}
"""


def cat_css():
    if 'css' not in _cache:
        p = os.path.join(ROOT, 'tools', '_ref_cat.html')
        s = open(p, encoding='utf-8').read()
        _cache['css'] = re.search(r'<style>.*?</style>', s, re.S).group(0)
    return _cache['css'] + LAZY_CARDS


def cat_cf():
    if 'cf' not in _cache:
        p = os.path.join(ROOT, 'tools', '_ref_cat.html')
        s = open(p, encoding='utf-8').read()
        _cache['cf'] = s[s.find('<!-- Cloudflare'):]
    return _cache['cf']


def cat_script():
    if 'script' not in _cache:
        p = os.path.join(ROOT, 'tools', '_ref_cat.html')
        s = open(p, encoding='utf-8').read()
        _cache['script'] = s[s.find('<script>'):s.find('<script type="application/ld+json"')]
    return _cache['script']


# ── 2. 首页静态段
def build_static(links, cats):
    parts = []
    for c in cats:
        items = sorted([x for x in links if x['cat'] == c['name']], key=sort_key)
        if not items:
            continue
        q = quote(c['name'])
        parts.append('<section class="sec"><div class="sec-h"><a class="sec-t" href="#cat/%s">%s</a>'
                     '<span class="sec-n">%d</span><a class="sec-more" href="#cat/%s">全部 &#8594;</a></div>'
                     '<div class="sec-g">%s</div></section>'
                     % (q, esc(c['name']), len(items), q, ''.join(card(x) for x in items[:PER_CAT])))
    return ''.join(parts)


# ── 2b. 首页「全部分类」区块（seo-cats）
# 这块是给搜索引擎和禁用 JS 的访问者看的静态链接区，早先是手写死在 index.html 里的，
# 结果数据一直涨、它一直不动（曾经 22 个分类全错，合计 1079 vs 实际 1665）。
# 现在改为每次重建时按数据重写。
def build_seo_cats(links, cats):
    cnt = {}
    for x in links:
        cnt[x['cat']] = cnt.get(x['cat'], 0) + 1
    row = ''.join('<a href="c/%s.html">%s<i>%d</i></a>'
                  % (cat_slug(c['name']), esc(c['name']), cnt.get(c['name'], 0))
                  for c in cats)
    return ('<nav class="seo-cats" aria-label="全部分类"><div class="seo-t">全部分类</div>'
            '<div class="seo-row">' + row + '</div></nav>')


# ── 3. sitemap
def build_sitemap(links, cats):
    p = os.path.join(ROOT, 'sitemap.xml')
    s = open(p, encoding='utf-8').read()
    # 用 links.json 的 updated 当 lastmod（数据驱动的静态值，--check 才稳定）；每天变化的详情页可增量抓取
    upd = json.load(open(os.path.join(ROOT, 'data', 'links.json'), encoding='utf-8')).get('updated', '')
    lm = ('<lastmod>%s</lastmod>' % upd) if upd else ''
    keep = []
    for line in s.split('\n'):
        if '/s/' in line or '/c/' in line:
            continue
        keep.append(line)
    head = '\n'.join(l for l in keep if '</urlset>' not in l and l.strip())
    body = ['  <url><loc>%s/c/%s.html</loc>%s<changefreq>weekly</changefreq><priority>0.7</priority></url>'
            % (SITE, cat_slug(c['name']), lm) for c in sorted(cats, key=lambda x: cat_slug(x['name']))]
    body += ['  <url><loc>%s/s/%s.html</loc>%s<changefreq>weekly</changefreq><priority>0.6</priority></url>'
             % (SITE, x['id'], lm) for x in sorted(links, key=lambda x: x['id'])]
    return head + '\n' + '\n'.join(body) + '\n</urlset>\n'


# ── 4. 缺详情页的条目（基础页，不含长文）
def detail_jsonld(it):
    from datetime import date
    url = '%s/s/%s.html' % (SITE, it['id'])
    cat = it['cat']
    return json.dumps({
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'WebPage', '@id': url + '#webpage', 'url': url,
             'name': '%s - %s' % (it['name'], cat), 'description': it['desc'],
             'inLanguage': 'zh-CN',
             'isPartOf': {'@type': 'WebSite', 'name': '学通资源导航', 'url': SITE + '/'},
             'about': {'@type': 'Thing', 'name': it['name']},
             'datePublished': it.get('date') or date.today().isoformat()},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': '首页', 'item': SITE + '/'},
                {'@type': 'ListItem', 'position': 2, 'name': cat, 'item': '%s/#/cat/%s' % (SITE, quote(cat))},
                {'@type': 'ListItem', 'position': 3, 'name': it['name'], 'item': url}]}
        ]}, ensure_ascii=False, indent=1)



# 已停用：详情页统一由 tools/build/gen_pages.py 生成。
# 保留函数仅为兼容旧调用，不要再用它产出页面（缺反馈面板、长文、巡检脚本与备用入口）。
def build_basic_detail(it, links, cats):
    cat = [c for c in cats if c['name'] == it['cat']]
    sub = it.get('sub', '')
    rel = sorted([x for x in links if x['cat'] == it['cat'] and x['id'] != it['id']],
                 key=sort_key)[:4]
    rel_html = ''.join('<a href="%s.html"><span class="ic2"><img src="../icons/%s.png" alt="%s" loading="lazy">'
                       '</span><span class="t">%s</span></a>' % (x['id'], x['id'], esc(x['name']), esc(x['name']))
                       for x in rel)
    title = '%s - %s | 学通资源导航' % (it['name'], it['cat'])
    dom = re.sub(r'^https?://', '', it['url']).split('/')[0]
    tags = ''.join('<span class="tg tg-neutral">%s</span>' % esc(t) for t in (it.get('tags') or [])) \
        or '<span class="tg tg-none">未标注</span>'
    return '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:type" content="article">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{site}/og/og-home.png">
<meta property="og:url" content="{site}/s/{id}.html">
<meta property="og:site_name" content="学通资源导航">
<link rel="canonical" href="{site}/s/{id}.html">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="../assets/style.css">
{css}
</head>
<body>
<div class="wrap">
  <a class="back" href="../index.html#/cat/{catq}">&#8592; 返回 {cat}</a>
  <div class="head">
    <span class="ic"><img src="../icons/{id}.png" alt="{name}" loading="lazy"></span>
    <div><h1>{name}</h1><div class="tagline">{cat} · {sub}</div></div>
  </div>
  <a class="cta" href="{url}" target="_blank" rel="noopener nofollow">访问 {name} &#8599;</a>
  <div class="desc">{desc}</div>
  <div class="info">
    <div class="info-row"><span class="k">域名</span><span class="v">{dom}</span></div>
    <div class="info-row"><span class="k">分类</span><span class="v">{cat} · {sub}</span></div>
    <div class="info-row"><span class="k">标签</span><span class="v"><span class="tgs">{tags}</span></span></div>
    <div class="info-row"><span class="k">巡检</span><span class="v" data-hid="{id}">读取中</span></div>
  </div>
  <div class="ops">
    <button type="button" id="favBtn" data-id="{id}">&#9734; 收藏</button>
    <button type="button" id="copyBtn" data-url="{url}">&#128203; 复制链接</button>
  </div>
  <h2>同类站点</h2>
  <div class="rel">{rel}</div>
  <div class="foot">
    <p>本站仅收录网站名称、简介与链接，不存储、不代理任何内容。</p>
    <p>内容版权归 {name} 及各站点所有。</p>
    <p><a href="../about.html">关于与反馈</a></p>
  </div>
</div>
<script type="application/ld+json">
{jsonld}
</script>
{cf}
'''.format(title=esc(title), desc=esc(it['desc']), site=SITE, id=it['id'], name=esc(it['name']),
           cat=esc(it['cat']), catq=quote(it['cat']), sub=esc(sub), url=esc(it['url']), dom=esc(dom),
           tags=tags, rel=rel_html, css=detail_css(), cf=cat_cf(), jsonld=detail_jsonld(it))


def detail_css():
    """详情页样式外链。

    原实现是从 tools/_ref_detail.html 里抠出 5.8KB 的 <style> 块内联进每一页，
    1665 个详情页就是 9.6MB 重复传输、且无法跨页缓存。现改为共享 assets/detail.css。
    """
    return '<link rel="stylesheet" href="../assets/detail.css">' 


def main():
    check = '--check' in sys.argv
    links, cats = load()
    problems = []

    # 分类计数
    real = {}
    for x in links:
        real[x['cat']] = real.get(x['cat'], 0) + 1
    for name, n in real.items():
        if name not in SLUG:
            problems.append('分类没有 slug 映射：%s' % name)

    # links.json 是唯一事实源：分类与子类计数按数据重算并写回，
    # 不再依赖人工重算（漏掉就会出现「分类页标题 1658、实际 1665」这类不一致）。
    from collections import Counter
    subn = Counter((x['cat'], x.get('sub', '')) for x in links)
    cats_changed = False
    for c in cats:
        n = real.get(c['name'], 0)
        if c.get('count') != n:
            c['count'] = n
            cats_changed = True
        for sb in c.get('subs', []):
            sn = subn.get((c['name'], sb['name']), 0)
            if sb.get('count') != sn:
                sb['count'] = sn
                cats_changed = True
    if cats_changed:
        problems.append('cats.json 的分类计数与数据不一致')
        if not check:
            json.dump({'cats': cats}, open(os.path.join(ROOT, 'data', 'cats.json'), 'w', encoding='utf-8'),
                      ensure_ascii=False, separators=(',', ':'))

    # 分类页
    for c in cats:
        p = os.path.join(ROOT, 'c', cat_slug(c['name']) + '.html')
        want = build_cat_page(c, links, cats)
        if not os.path.exists(p):
            problems.append('缺分类页 c/%s.html' % cat_slug(c['name']))
            if not check:
                open(p, 'w', encoding='utf-8', newline='').write(want)
        elif open(p, encoding='utf-8').read() != want:
            problems.append('分类页与数据不一致 c/%s.html（数据 %d 条）' % (cat_slug(c['name']), real.get(c['name'], 0)))
            if not check:
                open(p, 'w', encoding='utf-8', newline='').write(want)

    # 首页静态段
    p = os.path.join(ROOT, 'index.html')
    s = open(p, encoding='utf-8').read()
    i, j = s.find('<!--STATIC_START-->'), s.find('<!--STATIC_END-->')
    if i < 0 or j < 0:
        problems.append('index.html 里找不到 STATIC 段标记')
    else:
        want = build_static(links, cats)
        changed = False
        if s[i + len('<!--STATIC_START-->'):j] != want:
            problems.append('首页静态段与数据不一致（数据 %d 条 / %d 分类）' % (len(links), len(cats)))
            if not check:
                s = s[:i + len('<!--STATIC_START-->')] + want + s[j:]
                changed = True

        # 「全部分类」静态区块（seo-cats）：必须与上面的分类页计数同源
        want_cats = build_seo_cats(links, cats)
        m = re.search(r'<nav class="seo-cats".*?</nav>', s, re.S)
        if not m:
            problems.append('index.html 里找不到 seo-cats 区块')
        elif m.group(0) != want_cats:
            problems.append('首页「全部分类」区块与数据不一致')
            if not check:
                s = s[:m.start()] + want_cats + s[m.end():]
                changed = True

        if changed:
            open(p, 'w', encoding='utf-8', newline='').write(s)

    # sitemap
    p = os.path.join(ROOT, 'sitemap.xml')
    old = open(p, encoding='utf-8').read()
    want = build_sitemap(links, cats)
    if old != want:
        n_old, n_new = old.count('<url>'), want.count('<url>')
        if n_old != n_new:
            problems.append('sitemap URL 数不符：%d → 应为 %d' % (n_old, n_new))
        else:
            problems.append('sitemap 内容有差异（URL 数相同）')
        if not check:
            open(p, 'w', encoding='utf-8', newline='').write(want)

    # 缺详情页
    missing = [x for x in links if not os.path.exists(os.path.join(ROOT, 's', x['id'] + '.html'))]
    if missing:
        problems.append('缺详情页 %d 个：%s' % (len(missing), ', '.join(x['id'] for x in missing[:8])))
        if '--missing' in sys.argv and not check:
            # 详情页统一由 tools/build/gen_pages.py 生成（带反馈面板、长文、巡检脚本、备用入口）。
            # 本脚本自带的 build_basic_detail 是精简模板，已停用，避免两种页面风格并存。
            ids = ','.join(x['id'] for x in missing)
            r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'build', 'gen_pages.py'),
                                '--only', ids], capture_output=True, text=True)
            print((r.stdout or '').strip() or '已调用 gen_pages.py 生成缺页 %d 个' % len(missing))
            if r.returncode != 0:
                print((r.stderr or '')[-800:])

    # 首页首屏预览 data/home.json（tools/gen_home.py 生成，与 links.json 同源）
    try:
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        import gen_home
        want_h = json.dumps(gen_home.build(), ensure_ascii=False, separators=(',', ':'))
    except Exception as e:
        want_h = None
        problems.append('生成 data/home.json 失败：%s' % e)
    if want_h is not None:
        hp = os.path.join(ROOT, 'data', 'home.json')
        cur_h = open(hp, encoding='utf-8').read() if os.path.exists(hp) else ''
        if cur_h != want_h:
            problems.append('data/home.json 与 links.json 不一致')
            if not check:
                open(hp, 'w', encoding='utf-8').write(want_h)
                print('已重建 data/home.json（%d 字节）' % len(want_h.encode('utf-8')))

    # RSS：feed.xml 与 feed/<分类>.xml（tools/gen_feed.py 生成，各取最新收录 60 条）
    try:
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        import gen_feed
        feeds = gen_feed.all_feeds(links, json.load(open(os.path.join(ROOT, 'data', 'links.json'),
                                                         encoding='utf-8')).get('updated', ''))
    except Exception as e:
        feeds = None
        problems.append('生成 RSS 失败：%s' % e)
    if feeds is not None:
        for rel, want_f in feeds.items():
            fp = os.path.join(ROOT, rel)
            cur_f = open(fp, encoding='utf-8').read() if os.path.exists(fp) else ''
            if cur_f != want_f:
                problems.append('%s 与 links.json 不一致' % rel)
                if not check:
                    os.makedirs(os.path.dirname(fp), exist_ok=True)
                    open(fp, 'w', encoding='utf-8', newline='').write(want_f)
                    print('已重建 %s（%d 字节）' % (rel, len(want_f.encode('utf-8'))))

    # README / about / 首页侧栏 的统计数字与日期（tools/gen_counts.py 注入）
    try:
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        import gen_counts
        v = gen_counts._load()
        for rel, fn in gen_counts.TARGETS:
            fp2 = os.path.join(ROOT, rel)
            if not os.path.exists(fp2):
                continue
            cur2 = open(fp2, encoding='utf-8').read()
            want2 = fn(cur2, v)
            if cur2 != want2:
                problems.append('%s 的统计数字与数据不一致' % rel)
                if not check:
                    open(fp2, 'w', encoding='utf-8', newline='').write(want2)
                    print('已更新 %s 的统计数字' % rel)
    except Exception as e:
        problems.append('注入统计数字失败：%s' % e)

    if problems:
        print('发现 %d 处不一致：' % len(problems))
        for x in problems:
            print('  -', x)
        if not check:
            print('\n已按数据重建（s/*.html 详情页未动）。')
        sys.exit(1)
    print('✅ 分类页 / 首页静态段 / sitemap 均与数据一致（%d 条 / %d 分类）' % (len(links), len(cats)))


if __name__ == '__main__':
    main()
