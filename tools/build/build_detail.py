#!/usr/bin/env python3
"""为隐私专题的每条工具生成站内详情页 site/p/<slug>.html。
参考 privacytools 工具页结构：正文分段 + 注意事项提示框 + GitHub 一览 + 同类推荐，配色沿用本站主题。
数据源：site/data/security.json、gh.json（只读）。
"""
import json, os, html, sys, math
import sec_cats

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(SITE, 'p')
GH_DATE = '2026-11-27'
GIT_BASE = 'https://3208259164.github.io/XuetongNavigator'

WARN_KEYS = ('短板', '代价', '局限', '缺点', '风险', '注意', '麻烦', '坑', '不理想', '问题是', '不足', '难以', '不适合', '过时')


def esc(s):
    return html.escape(str(s or ''), quote=True)


def split_paras(desc, target=3):
    parts = [p.strip() for p in desc.replace('；', '；|').split('|') if p.strip()]
    sents = []
    for p in parts:
        buf = ''
        for ch in p:
            buf += ch
            if ch in '。！？':
                sents.append(buf.strip())
                buf = ''
        if buf.strip():
            sents.append(buf.strip())
    if len(sents) < target:
        sents = [p.strip() for p in desc.split('。') if p.strip()]
        sents = [s + '。' for s in sents]
    n = len(sents)
    k = max(1, math.ceil(n / target))
    return [''.join(sents[i:i + k]) for i in range(0, n, k)]


def pick_warn(desc):
    sents = [s + '。' for s in desc.split('。') if s.strip()]
    hits = [s for s in sents if any(k in s for k in WARN_KEYS)]
    return hits[:2]


def build(item, items_by_gid, gh):
    g = gh.get(item['slug'], {})
    icon = 's-%s.png' % item['slug']
    paras = ''.join('<p>%s</p>' % esc(p) for p in split_paras(item['desc']))
    warns = pick_warn(item['desc'])
    warn_html = ('<div class="warn"><div class="wt">要注意的</div><ul>%s</ul></div>'
                 % ''.join('<li>%s</li>' % esc(w) for w in warns)) if warns else ''

    gh_html = ''
    if g.get('repo'):
        langs = ''.join('<span class="lg">%s <b>%s</b></span>' % (esc(l['n']), esc(l['p'])) for l in g.get('langs', []))
        tags = ''.join('<span class="tg">%s</span>' % esc(t) for t in g.get('tags', [])[:8])
        lic = ('<span class="kv">%s</span>' % esc(g['license'])) if g.get('license') else ''
        stars = ('<span class="kv">%s 星</span>' % esc(g['stars'])) if g.get('stars') else ''
        gh_html = (
            '<section class="gh"><div class="ght">开源仓库</div>'
            '<div class="ghrow"><a class="repo" href="https://github.com/%s" target="_blank" rel="noopener nofollow">%s &#8599;</a>%s%s</div>'
            '%s%s'
            '<div class="ghn">数据取自 %s</div></section>'
        ) % (esc(g['repo']), esc(g['repo']), lic, stars,
             ('<div class="langs">%s</div>' % langs) if langs else '',
             ('<div class="tags">%s</div>' % tags) if tags else '', GH_DATE)

    # 同类
    sibs = [i for i in items_by_gid if i['slug'] != item['slug']][:8]
    rel = ''.join(
        '<a class="rc" href="%s.html"><img src="../icons/s-%s.png" alt="" width="28" height="28" loading="lazy"><span>%s</span></a>'
        % (esc(i['slug']), esc(i['slug']), esc(i['name'])) for i in sibs)

    site_btn = ('<a class="btn" href="%s" target="_blank" rel="noopener nofollow">访问官网 &#8599;</a>' % esc(item['site'])) if item.get('site') else ''
    catid = sec_cats.GID2CAT.get(item['gid'], '')
    catlink = '../security-%s.html#%s' % (catid, item['gid']) if catid else '../security.html'
    back = catlink
    if item.get('src') == 'ap':
        srcfoot = ('介绍译自 <a href="https://awesome-privacy.xyz/" target="_blank" rel="noopener nofollow">Awesome Privacy</a>，'
                   '该项目以 CC0 1.0 协议发布。')
    else:
        srcfoot = ('介绍译自 <a href="%s" target="_blank" rel="noopener nofollow">PrivacyTools.io 原文</a>，'
                   '该站内容以 CC0 协议发布。') % esc(item['pt'])
    page = PAGE % {
        'name': esc(item['name']), 'cat': esc(item['gname']), 'icon': esc(icon),
        'paras': paras, 'warn': warn_html, 'gh': gh_html, 'rel': rel, 'btn': site_btn,
        'pt': esc(item['pt']), 'slug': esc(item['slug']), 'gid': esc(item['gid']),
        'gname': esc(item['gname']), 'title': esc(item['name']),
        'base': GIT_BASE, 'srcfoot': srcfoot, 'back': back, 'catlink': catlink,
    }
    return page


PAGE = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#f6f7f9">
<title>%(name)s：介绍、注意事项与开源信息 | 学通资源导航</title>
<meta name="description" content="%(name)s 属于%(cat)s。中文介绍译自 PrivacyTools.io 的原文评述，含注意事项与开源仓库信息。">
<meta property="og:type" content="article">
<meta property="og:title" content="%(name)s | 隐私与安全工具">
<meta property="og:description" content="%(name)s 的中文介绍、注意事项与开源仓库信息。">
<meta property="og:image" content="%(base)s/og/og-security.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:url" content="%(base)s/p/%(slug)s.html">
<meta property="og:site_name" content="学通资源导航">
<meta property="og:locale" content="zh_CN">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="%(base)s/p/%(slug)s.html">
<link rel="icon" href="../icons/%(icon)s">
<link rel="stylesheet" href="../assets/style.css">
<style>
.bhead{position:sticky;top:0;z-index:40;display:flex;align-items:center;gap:12px;height:56px;padding:0 16px;
 background:color-mix(in srgb,var(--bg) 90%%,transparent);backdrop-filter:saturate(180%%) blur(12px);border-bottom:1px solid var(--line)}
.bhead a{width:34px;height:34px;border-radius:9px;display:flex;align-items:center;justify-content:center;color:var(--sub);text-decoration:none}
.bhead a:hover{background:var(--panel-2)}
.bhead h1{font-size:14px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.wrap{max-width:760px;margin:0 auto;padding:18px 18px 70px}
.head{display:flex;gap:14px;align-items:center;margin-bottom:16px}
.head img{width:60px;height:60px;border-radius:14px;border:1px solid var(--line);background:var(--panel-2);object-fit:cover}
.head .t{min-width:0}
.head h2{font-size:19px;font-weight:650;line-height:1.3}
.head .c{font-size:12px;color:var(--faint);margin-top:5px}
.head .c a{color:var(--brand);text-decoration:none}
.btn{display:inline-flex;align-items:center;gap:6px;background:var(--brand);color:#fff;text-decoration:none;
 font-size:13px;font-weight:600;padding:9px 16px;border-radius:10px;margin:0 0 18px}
.body p{font-size:14px;line-height:1.85;color:var(--text);margin-bottom:14px}
.warn{background:var(--panel);border:1px solid var(--line);border-left:3px solid var(--brand);border-radius:10px;padding:12px 14px;margin:6px 0 18px}
.warn .wt{font-size:12px;font-weight:650;color:var(--brand);margin-bottom:7px}
.warn ul{margin:0;padding-left:18px}
.warn li{font-size:13px;line-height:1.75;color:var(--sub);margin-bottom:4px}
.gh{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px;margin:4px 0 20px}
.gh .ght{font-size:12px;font-weight:650;color:var(--faint);margin-bottom:9px;letter-spacing:.4px}
.ghrow{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin-bottom:9px}
.repo{font-size:13px;font-weight:600;color:var(--brand);text-decoration:none}
.kv{font-size:11px;color:var(--sub);background:var(--panel-2);border-radius:6px;padding:2px 7px}
.langs{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:9px}
.lg{font-size:11.5px;color:var(--faint)}
.lg b{color:var(--text);font-weight:600}
.tags{display:flex;gap:6px;flex-wrap:wrap}
.tg{font-size:11px;color:var(--faint);border:1px solid var(--line);border-radius:999px;padding:2px 8px}
.ghn{font-size:10.5px;color:var(--faint);margin-top:9px}
h3{font-size:14px;font-weight:650;margin:22px 0 10px}
.rel{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
.rc{display:flex;align-items:center;gap:8px;background:var(--panel);border:1px solid var(--line);border-radius:10px;
 padding:8px 10px;text-decoration:none;color:var(--text);font-size:12.5px;min-width:0}
.rc img{width:28px;height:28px;border-radius:7px;flex-shrink:0}
.rc span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.foot{margin-top:26px;padding-top:14px;border-top:1px solid var(--line);font-size:11.5px;color:var(--faint);line-height:1.8}
.foot a{color:var(--brand);text-decoration:none}
</style>
</head>
<body>
<header class="bhead">
  <a href="%(back)s">&#8592;</a>
  <h1>%(name)s</h1>
</header>
<div class="wrap">
  <div class="head">
    <img src="../icons/%(icon)s" alt="" width="60" height="60">
    <div class="t">
      <h2>%(name)s</h2>
      <div class="c"><a href="%(catlink)s">%(gname)s</a></div>
    </div>
  </div>
  %(btn)s
  <div class="body">%(paras)s</div>
  %(warn)s
  %(gh)s
  <h3>同类工具</h3>
  <div class="rel">%(rel)s</div>
  <div class="foot">
    <p>%(srcfoot)s</p>
    <p>本站只提供介绍与链接，不代理、不存储任何软件。</p>
  </div>
</div>
<script>
(function(){var t=null;try{t=localStorage.getItem('nav_theme_v1')}catch(e){}
if(!t) t=(window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches)?'dark':'light';
document.documentElement.setAttribute('data-theme',t);})();
</script>
<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "5afb2a8eaba941f8bab9cd5dd49666f2"}'></script><!-- End Cloudflare Web Analytics -->
</body>
</html>
'''


def main():
    data = json.load(open(os.path.join(SITE, 'data/security.json'), encoding='utf-8'))
    gh = json.load(open(os.path.join(HERE, 'gh.json'), encoding='utf-8'))
    items = data['items']
    by_gid = {}
    for i in items:
        by_gid.setdefault(i['gid'], []).append(i)
    os.makedirs(OUT, exist_ok=True)
    only = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    todo = items[:only] if only else items
    for i in todo:
        p = os.path.join(OUT, i['slug'] + '.html')
        open(p, 'w', encoding='utf-8').write(build(i, by_gid.get(i['gid'], []), gh))
    print('生成 %d 个详情页' % len(todo))
    if not only:
        # 同步更新专题页里条目名称的链接
        sp = os.path.join(SITE, 'security.html')
        h = open(sp, encoding='utf-8').read()
        cnt = 0
        for i in items:
            old = '<h3>%s</h3>' % esc(i['name'])
            new = '<h3><a href="p/%s.html">%s</a></h3>' % (esc(i['slug']), esc(i['name']))
            if old in h and new not in h:
                h = h.replace(old, new, 1)
                cnt += 1
        open(sp, 'w', encoding='utf-8').write(h)
        print('专题页加详情链接 %d 条' % cnt)


if __name__ == '__main__':
    main()
