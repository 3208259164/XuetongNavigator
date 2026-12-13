#!/usr/bin/env python3
"""把隐私专题拆成：security.html（目录 + 站内搜索）+ 9 个大类页 security-<id>.html。
数据源：site/data/security.json（只读）。"""
import json, os, html, sys, re
import sec_cats

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(os.path.dirname(HERE))
BASE = 'https://3208259164.github.io/XuetongNavigator'

CSS = '''
.bhead{position:sticky;top:0;z-index:40;display:flex;align-items:center;gap:12px;height:56px;padding:0 16px;
 background:color-mix(in srgb,var(--bg) 90%,transparent);backdrop-filter:saturate(180%) blur(12px);border-bottom:1px solid var(--line)}
.bhead a{width:34px;height:34px;border-radius:9px;display:flex;align-items:center;justify-content:center;color:var(--sub);text-decoration:none;font-size:15px}
.bhead a:hover{background:var(--panel-2)}
.bhead h1{font-size:15px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bhead .cnt{margin-left:auto;font-size:12px;color:var(--faint);white-space:nowrap}
.wrap{max-width:860px;margin:0 auto;padding:16px 18px 60px}
.hero{font-size:12.5px;color:var(--sub);line-height:1.75;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:13px 15px;margin-bottom:16px}
.hero a{color:var(--brand)}
.hero b{color:var(--text)}
.sbox{position:relative;margin-bottom:18px}
.sbox input{width:100%;box-sizing:border-box;font-size:14px;padding:11px 14px;border-radius:11px;border:1px solid var(--line);
 background:var(--panel);color:var(--text);outline:none}
.sbox input:focus{border-color:var(--brand)}
.res{margin-top:8px;border:1px solid var(--line);border-radius:11px;overflow:hidden;background:var(--panel);display:none}
.res a{display:flex;align-items:center;gap:9px;padding:9px 12px;text-decoration:none;color:var(--text);font-size:13px;border-bottom:1px solid var(--line)}
.res a:last-child{border-bottom:0}
.res a:hover{background:var(--panel-2)}
.res img{width:26px;height:26px;border-radius:6px;flex-shrink:0}
.res .c{margin-left:auto;font-size:11px;color:var(--faint);white-space:nowrap}
.cat{display:block;background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:14px;margin-bottom:10px;text-decoration:none;color:var(--text)}
.cat:hover{border-color:var(--brand)}
.cat .ct{display:flex;align-items:center;gap:9px;margin-bottom:6px}
.cat .ct h2{font-size:15px;font-weight:650}
.cat .ct .n{font-size:11px;color:var(--faint);background:var(--panel-2);border-radius:999px;padding:1px 7px}
.cat p{font-size:12.5px;color:var(--sub);line-height:1.6;margin-bottom:9px}
.cat .ics{display:flex;gap:6px}
.cat .ics img{width:28px;height:28px;border-radius:7px;border:1px solid var(--line)}
.chips{display:flex;flex-wrap:wrap;gap:7px;margin:10px 0 22px}
.chips a{font-size:12px;color:var(--sub);text-decoration:none;background:var(--panel);border:1px solid var(--line);border-radius:999px;padding:4px 11px}
.chips a:hover{color:var(--brand);border-color:var(--brand)}
.grp{margin-bottom:26px;scroll-margin-top:66px}
.grp h2{font-size:15px;font-weight:650;margin-bottom:10px;display:flex;align-items:center;gap:8px}
.grp h2 span{font-size:11px;font-weight:400;color:var(--faint);background:var(--panel-2);padding:1px 7px;border-radius:999px}
.list{display:flex;flex-direction:column;gap:9px}
.item{background:var(--panel);border:1px solid var(--line);border-radius:11px;padding:12px 14px}
.ih{display:flex;align-items:center;gap:10px;margin-bottom:6px}
.ih .ico{width:38px;height:38px;border-radius:9px;object-fit:cover;flex-shrink:0;background:var(--panel-2);border:1px solid var(--line)}
.ih h3{font-size:14px;font-weight:600;flex:1;min-width:0}
.ih h3 a{color:var(--text);text-decoration:none}
.ih h3 a:hover{color:var(--brand)}
.lnks{display:flex;gap:10px;flex-shrink:0}
.go{font-size:12px;color:var(--brand);text-decoration:none;white-space:nowrap}
.go2{font-size:12px;color:var(--faint);text-decoration:none;white-space:nowrap}
.go2:hover{color:var(--sub)}
.zh{font-size:13px;line-height:1.72;color:var(--text)}
.lnks .rd{font-size:12px;color:var(--brand);text-decoration:none;padding:3px 9px;border-radius:7px;border:1px solid color-mix(in srgb,var(--brand) 35%,var(--line))}
.lnks .rd:hover{background:color-mix(in srgb,var(--brand) 10%,transparent)}
.foot{margin-top:30px;padding-top:16px;border-top:1px solid var(--line);font-size:11.5px;color:var(--faint);text-align:center;line-height:1.8}
'''

TAIL = '''<script>
(function(){var t=null;try{t=localStorage.getItem('nav_theme_v1')}catch(e){}
if(!t) t=(window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches)?'dark':'light';
document.documentElement.setAttribute('data-theme',t);})();
</script>
<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "5afb2a8eaba941f8bab9cd5dd49666f2"}'></script><!-- End Cloudflare Web Analytics -->
</body>
</html>
'''

HEAD = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#f6f7f9">
<title>__TITLE__</title>
<meta name="description" content="__DESC__">
<meta property="og:type" content="article">
<meta property="og:title" content="__TITLE__">
<meta property="og:description" content="__DESC__">
<meta property="og:image" content="__OGIMG__">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:url" content="__OGURL__">
<meta property="og:site_name" content="学通资源导航">
<meta property="og:locale" content="zh_CN">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%232F6BFF'/%3E%3C/svg%3E">
<link rel="stylesheet" href="assets/style.css">
<style>__CSS__</style>
</head>
<body>
<header class="bhead">
  <a href="__BACK__">&#8592;</a>
  <h1>__H1__</h1>
  <span class="cnt">__CNT__</span>
</header>
'''


def esc(s):
    return html.escape(str(s or ''), quote=True)


def brief(s, n=44):
    """列表页只显示一句话：取首句；首句过短则取前 n 字。"""
    s = (s or '').strip()
    if not s:
        return ''
    m = re.match(r'^([^。！？!?；;]{8,}?)[。！？!?]', s)
    if m and len(m.group(1)) <= n:
        return m.group(1) + '。'
    if len(s) <= n:
        return s
    return s[:n].rstrip('，、；：') + '…'


def item_html(i):
    links = ''
    if i.get('site'):
        links += '<a class="go" href="%s" target="_blank" rel="noopener nofollow">官网 &#8599;</a>' % esc(i['site'])
    links += '<a class="go2" href="%s" target="_blank" rel="noopener nofollow">原文</a>' % esc(i['pt'])
    return ('<article class="item"><div class="ih"><img class="ico" src="icons/s-%s.png" alt="" width="38" height="38" loading="lazy">'
            '<h3><a href="p/%s.html">%s</a></h3><div class="lnks">%s'
            '<a class="rd" href="p/%s.html">详情 &#8594;</a></div></div>'
            '<p class="zh">%s</p></article>') % (esc(i['slug']), esc(i['slug']), esc(i['name']), links,
                                                 esc(i['slug']), esc(brief(i['desc'])))


def main():
    data = json.load(open(os.path.join(SITE, 'data/security.json'), encoding='utf-8'))
    items = data['items']
    groups = {g['gid']: g for g in data['groups']}

    missing, dup, extra = sec_cats.check([g['gid'] for g in data['groups']])
    if missing or dup or extra:
        print('分组归属校验失败：未归类=%s 重复=%s 多余=%s' % (missing, dup, extra))
        sys.exit(1)

    # 每条记录所属大类（详情页返回用）
    idx = [{'s': i['slug'], 'n': i['name'], 'g': i['gid'], 'c': sec_cats.GID2CAT.get(i['gid'], '')} for i in items]
    json.dump(idx, open(os.path.join(SITE, 'data/sec_index.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

    # ---------- 目录页 ----------
    cards = ''
    for c in sec_cats.CATS:
        arr = [i for i in items if i['gid'] in c['groups']]
        if not arr:
            continue
        ics = ''.join('<img src="icons/s-%s.png" alt="" width="28" height="28" loading="lazy">' % esc(i['slug']) for i in arr[:4])
        cards += ('<a class="cat" href="security-%s.html"><div class="ct"><h2>%s</h2><span class="n">%d 个</span></div>'
                  '<p>%s</p><div class="ics">%s</div></a>') % (esc(c['id']), esc(c['name']), len(arr), esc(c['desc']), ics)

    chips = ''
    for c in sec_cats.CATS:
        for g in c['groups']:
            if g in groups:
                chips += '<a href="security-%s.html#%s">%s<span> %d</span></a>' % (esc(c['id']), esc(g), esc(groups[g]['name']), groups[g]['count'])

    search_json = json.dumps(idx, ensure_ascii=False, separators=(',', ':'))

    page = HEAD.replace('__TITLE__', '隐私与安全工具 %d 款 | 学通资源导航' % len(items)) \
               .replace('__DESC__', '收录 %d 款隐私与安全工具，分 9 个大类 45 个分组，全部中文介绍，含开源仓库信息。' % len(items)) \
               .replace('__CSS__', CSS).replace('__BACK__', 'index.html') \
               .replace('__H1__', '隐私与安全工具').replace('__CNT__', '%d 个' % len(items)) \
               .replace('__OGURL__', BASE + '/security.html').replace('__OGIMG__', BASE + '/og/og-security.png')
    page += '<div class="wrap">'
    page += ('<div class="hero">收录 <b>%d</b> 款工具，分 %d 个大类。介绍译自 '
             '<a href="https://privacytools.io/" target="_blank" rel="noopener">PrivacyTools.io</a> 与 '
             '<a href="https://awesome-privacy.xyz/" target="_blank" rel="noopener">Awesome Privacy</a>，'
             '两者均以 CC0 协议发布。<br>点分组进对应的页，点工具名看详情。</div>') % (len(items), len(sec_cats.CATS))
    page += ('<div class="sbox"><input id="q" type="search" placeholder="搜索工具名，比如 KeePass、Tor、笔记" autocomplete="off">'
             '<div class="res" id="res"></div></div>')
    page += cards
    page += '<div style="font-size:12px;color:var(--faint);margin:22px 0 8px">全部 %d 个分组</div><div class="chips">%s</div>' % (len(groups), chips)
    page += ('<div class="foot"><p>中文介绍译自 PrivacyTools.io 与 Awesome Privacy，原文以 CC0 1.0 协议发布。</p>'
             '<p>本站只提供介绍与链接，不代理、不存储任何软件。</p></div>')
    page += '</div><script>var IX=%s;' % search_json
    page += '''(function(){var q=document.getElementById('q'),r=document.getElementById('res');
function esc(s){return s.replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
q.addEventListener('input',function(){var v=q.value.trim().toLowerCase();if(!v){r.style.display='none';r.innerHTML='';return}
var out=[],i,x;for(i=0;i<IX.length&&out.length<20;i++){x=IX[i];if(x.n.toLowerCase().indexOf(v)>=0)out.push(x)}
r.innerHTML=out.length?out.map(function(x){return '<a href="p/'+esc(x.s)+'.html"><img src="icons/s-'+esc(x.s)+'.png" alt="" width="26" height="26" loading="lazy"><span>'+esc(x.n)+'</span></a>'}).join(''):'<a>没有匹配的工具</a>';
r.style.display='block'})})();</script>'''
    page += TAIL
    open(os.path.join(SITE, 'security.html'), 'w', encoding='utf-8').write(page)
    print('目录页 %d KB，%d 张卡，%d 个分组' % (len(page.encode()) // 1024, cards.count('class="cat"'), len(groups)))

    # ---------- 大类页 ----------
    for c in sec_cats.CATS:
        gs = [g for g in c['groups'] if g in groups]
        arr = [i for i in items if i['gid'] in gs]
        if not arr:
            continue
        nav = ''.join('<a href="#%s">%s<span> %d</span></a>' % (esc(g), esc(groups[g]['name']), groups[g]['count']) for g in gs)
        body = ''
        for g in gs:
            rows = [i for i in items if i['gid'] == g]
            body += '<section class="grp" id="%s"><h2>%s<span>%d</span></h2><div class="list">%s</div></section>' % (
                esc(g), esc(groups[g]['name']), len(rows), ''.join(item_html(i) for i in rows))
        p = HEAD.replace('__TITLE__', '%s：%d 款隐私与安全工具 | 学通资源导航' % (c['name'], len(arr))) \
                .replace('__DESC__', '%s：%s。全部中文介绍，%d 款工具。' % (c['name'], c['desc'], len(arr))) \
                .replace('__CSS__', CSS).replace('__BACK__', 'security.html') \
                .replace('__H1__', c['name']).replace('__CNT__', '%d 个' % len(arr)) \
                .replace('__OGURL__', BASE + '/security-%s.html' % c['id']).replace('__OGIMG__', BASE + '/og/og-%s.png' % c['id'])
        p += '<div class="wrap"><div class="hero">%s。本页 %d 款，分 %d 个组。</div>' % (esc(c['desc']), len(arr), len(gs))
        p += '<div class="chips">%s</div>' % nav
        p += body
        p += ('<div class="foot"><p>中文介绍译自 PrivacyTools.io 与 Awesome Privacy，原文以 CC0 1.0 协议发布。</p>'
              '<p><a href="security.html">返回全部工具</a></p></div></div>')
        p += TAIL
        fn = os.path.join(SITE, 'security-%s.html' % c['id'])
        open(fn, 'w', encoding='utf-8').write(p)
        print('  %s %d 条 %d 组 %d KB' % (c['id'], len(arr), len(gs), len(p.encode()) // 1024))


if __name__ == '__main__':
    main()
