#!/usr/bin/env python3
"""生成站点详情页：信息卡、使用提示、同类 12 条、复制链接、报告问题。"""
import json, os, html, re, time, sys
from urllib.parse import quote

SITE = 'site'
OUTDIR = f'{SITE}/s'
BASE = 'https://3208259164.github.io/XuetongNavigator'
os.makedirs(OUTDIR, exist_ok=True)

TAG_CLS = {
    '免费': 'tg-free', '开源': 'tg-oss', 'AI': 'tg-ai',
    '需代理': 'tg-warn', '需登录': 'tg-warn', '需付费': 'tg-danger',
    '中文': 'tg-neutral', '英文': 'tg-neutral', '网盘资源': 'tg-pan',
}

d = json.load(open(f'{SITE}/data/links.json', encoding='utf-8'))
links = d['links']
by_cat = {}
for x in links:
    by_cat.setdefault(x['cat'], []).append(x)

CF = """<!-- Cloudflare Web Analytics --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "5afb2a8eaba941f8bab9cd5dd49666f2"}'></script><!-- End Cloudflare Web Analytics -->"""

PROXY_NOTE = '该站需要代理才能访问，国内直连可能打不开。'
LOGIN_NOTE = '需要注册或登录后才能使用。'
PAID_NOTE = '部分功能需要付费。'


def esc(s):
    return html.escape(str(s or ''), quote=True)


TMPL = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{name} - {cat} | 学通资源导航</title>
<meta name="description" content="{desc_plain}">
<meta property="og:type" content="article">
<meta property="og:title" content="{name} - {cat} | 学通资源导航">
<meta property="og:description" content="{desc_plain}">
<meta property="og:image" content="https://3208259164.github.io/XuetongNavigator/og/og-home.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:url" content="https://3208259164.github.io/XuetongNavigator/s/{id}.html">
<meta property="og:site_name" content="学通资源导航">
<meta property="og:locale" content="zh_CN">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{base}/s/{id}.html">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%232F6BFF'/%3E%3C/svg%3E">
<link rel="stylesheet" href="../assets/style.css">
<style>
.wrap{{max-width:680px;margin:0 auto;padding:18px 18px 60px}}
.back{{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:var(--sub);
 padding:7px 14px;border-radius:999px;background:var(--panel);border:1px solid var(--line);
 text-decoration:none;margin-bottom:20px}}
.back:hover{{color:var(--brand);border-color:var(--brand)}}
.head{{display:flex;align-items:center;gap:14px;margin-bottom:18px}}
.head .ic{{width:72px;height:72px;border-radius:18px;flex:none;background:var(--panel-2);
 display:flex;align-items:center;justify-content:center;font-size:28px;font-weight:600;
 color:var(--brand);overflow:hidden;border:1px solid var(--line)}}
.head .ic img{{width:100%;height:100%;object-fit:cover}}
h1{{font-size:21px;font-weight:650;line-height:1.3}}
.tagline{{font-size:12.5px;color:var(--faint);margin-top:5px}}
.cta{{display:block;text-align:center;padding:14px;border-radius:12px;background:var(--brand);
 color:#fff;font-size:15px;font-weight:550;text-decoration:none;margin:18px 0 12px}}
.cta:active{{transform:scale(.99)}}
.desc{{font-size:14.5px;line-height:1.85;color:var(--text);margin:0 0 16px;
 padding:15px 16px;background:var(--panel);border:1px solid var(--line);border-radius:12px}}
.note{{display:flex;gap:9px;align-items:flex-start;font-size:13px;line-height:1.7;
 padding:12px 14px;border-radius:11px;background:#fff8e6;color:#8a6100;margin-bottom:16px}}
html[data-theme="dark"] .note{{background:#33291000;background-color:#2f2712;color:#e0b556}}
.note .ni{{flex:none}}
.info{{border:1px solid var(--line);border-radius:12px;overflow:hidden;margin-bottom:16px}}
.info-row{{display:flex;align-items:center;gap:12px;padding:11px 14px;font-size:13px}}
.info-row+.info-row{{border-top:1px solid var(--line)}}
.info-row .k{{width:64px;flex:none;color:var(--faint);font-size:12.5px}}
.info-row .v{{flex:1;color:var(--text);word-break:break-all}}
.cred{{display:inline-block;font-size:11px;padding:1px 8px;border-radius:999px;margin-left:6px;
 background:color-mix(in srgb,var(--brand) 12%,transparent);color:var(--brand);vertical-align:1px}}
.tgs{{display:flex;flex-wrap:wrap;gap:6px}}
.tg{{display:inline-block;font-size:11.5px;line-height:1.55;padding:2px 9px;border-radius:999px;
 text-decoration:none;border:1px solid transparent;white-space:nowrap;transition:filter .15s}}
.tg:hover{{filter:brightness(.95)}}
.tg:active{{transform:scale(.97)}}
.tg-free{{background:#e5f6ea;color:#17713e;border-color:#bfe7cc}}
.tg-oss{{background:#e7efff;color:#20489f;border-color:#c2d5fb}}
.tg-ai{{background:#f0eaff;color:#5230a8;border-color:#d9ccf8}}
.tg-warn{{background:#fff3e0;color:#8a5200;border-color:#f6dcb4}}
.tg-danger{{background:#ffebeb;color:#b32424;border-color:#f6c9c9}}
.tg-neutral{{background:var(--panel-2);color:var(--sub);border-color:var(--line)}}
.tg-pan{{background:#e3f4f7;color:#14606d;border-color:#bde4ea}}
.tg-none{{background:transparent;color:var(--faint);border-style:dashed}}
html[data-theme="dark"] .tg-free{{background:#12301e;color:#6fd497;border-color:#1c4630}}
html[data-theme="dark"] .tg-oss{{background:#14213d;color:#8fb0f2;border-color:#243a5e}}
html[data-theme="dark"] .tg-ai{{background:#241a3d;color:#b79bf0;border-color:#3a2b5e}}
html[data-theme="dark"] .tg-warn{{background:#33260f;color:#e5b262;border-color:#4a3719}}
html[data-theme="dark"] .tg-danger{{background:#331717;color:#f08a8a;border-color:#4d2323}}
html[data-theme="dark"] .tg-pan{{background:#0f2b30;color:#6fc7d4;border-color:#1c434a}}
.ops{{display:flex;gap:9px;margin-bottom:24px}}
.ops button,.ops a{{
  flex:1;text-align:center;padding:10px;border-radius:11px;font-size:12.5px;
  background:var(--panel);border:1px solid var(--line);color:var(--sub);
  text-decoration:none;cursor:pointer;font-family:inherit;
}}
.ops button:hover,.ops a:hover{{color:var(--brand);border-color:var(--brand)}}
.ops .on{{color:#f5a623;border-color:#f5c46b;background:#fffaf0}}
.fb{{flex:1;position:relative}}
.fb summary{{list-style:none;text-align:center;padding:10px;border-radius:11px;font-size:12.5px;
 background:var(--panel);border:1px solid var(--line);color:var(--sub);cursor:pointer;font-family:inherit}}
.fb summary::-webkit-details-marker{{display:none}}
.fb summary:hover{{color:var(--brand);border-color:var(--brand)}}
.fb[open] summary{{color:var(--brand);border-color:var(--brand)}}
.fb-box{{position:absolute;right:0;top:calc(100% + 8px);width:min(320px,calc(100vw - 44px));z-index:30;
 background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:12px;box-shadow:var(--rise)}}
.fb-box .t{{font-size:12.5px;color:var(--sub);line-height:1.65;margin:0 0 9px;word-break:break-all}}
.fb-box .t b{{color:var(--text)}}
.fb-box button,.fb-box a{{display:block;width:100%;box-sizing:border-box;text-align:center;padding:9px;margin-top:7px;
 border-radius:9px;font-size:12.5px;background:var(--panel-2);border:1px solid var(--line);color:var(--sub);
 text-decoration:none;cursor:pointer;font-family:inherit}}
.fb-box button:hover,.fb-box a:hover{{color:var(--brand);border-color:var(--brand)}}
h2{{font-size:14px;font-weight:600;color:var(--sub);margin:0 0 12px}}
.rel{{display:grid;grid-template-columns:1fr 1fr;gap:9px}}
.rel a{{display:flex;align-items:center;gap:9px;padding:10px;background:var(--panel);
 border:1px solid var(--line);border-radius:10px;text-decoration:none;color:inherit;min-width:0}}
.rel a:hover{{border-color:var(--brand)}}
.rel .ic2{{width:32px;height:32px;border-radius:9px;flex:none;overflow:hidden;background:var(--panel-2);
 display:flex;align-items:center;justify-content:center;font-size:13px;color:var(--brand)}}
.rel .ic2 img{{width:100%;height:100%;object-fit:cover}}
.rel .t{{font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.foot{{margin-top:32px;padding-top:18px;border-top:1px solid var(--line);
 font-size:11.5px;color:var(--faint);text-align:center;line-height:1.8}}
@media(min-width:700px){{ .rel{{grid-template-columns:1fr 1fr 1fr}} }}
</style>
</head>
<body>
<div class="wrap">
  <a class="back" href="../index.html#/cat/{cat_enc}">&#8592; 返回 {cat}</a>

  <div class="head">
    <span class="ic">{icon_html}</span>
    <div>
      <h1>{name}</h1>
      <div class="tagline">{cat}{sub_line}{cred_html}</div>
    </div>
  </div>

  {dead_html}
  <a class="cta" href="{url}" target="_blank" rel="noopener nofollow">访问 {name} &#8599;</a>

  <div class="desc">{desc_full}</div>{long_html}

  {note_html}

  <div class="info">
    <div class="info-row"><span class="k">域名</span><span class="v">{domain}</span></div>
    <div class="info-row"><span class="k">分类</span><span class="v">{cat}{sub_line}</span></div>
    <div class="info-row"><span class="k">标签</span><span class="v"><span class="tgs">{tags_html}</span></span></div>
    <div class="info-row"><span class="k">收录</span><span class="v">{updated}</span></div>
    <div class="info-row"><span class="k">巡检</span><span class="v" data-hid="{id}">读取中</span></div>
  </div>

  <div class="ops">
    <button type="button" id="favBtn" data-id="{id}"{fav_class}>☆ 收藏</button>
    <button type="button" id="copyBtn" data-url="{url}">&#128203; 复制链接</button>
    <details class="fb"><summary>&#9993; 反馈</summary>
      <div class="fb-box">
        <p class="t">反馈对象：<b>{name}</b><br>{url}</p>
        <button type="button" id="fbCopy" data-t="{fb_text}">复制反馈模板</button>
        <a href="{qq_url}" target="_blank" rel="noopener noreferrer">加 QQ 群 1131617385</a>
        <a href="{mailto}">发邮件反馈</a>
        <a href="{issue_url}" target="_blank" rel="noopener">GitHub issue</a>
      </div>
    </details>
  </div>

  <h2>同类站点</h2>
  <div class="rel">{related}</div>

  <div class="foot">
    <p>本站仅收录网站名称、简介与链接，不存储、不代理任何内容。</p>
    <p>内容版权归 {name} 及各站点所有。</p>
    <p><a href="../about.html">关于与反馈</a></p>
  </div>
</div>

<script>
(function(){{
  var t=null;
  try{{t=localStorage.getItem('nav_theme_v1')}}catch(e){{}}
  if(!t) t=(window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches)?'dark':'light';
  document.documentElement.setAttribute('data-theme',t);

  var KEY='nav_fav_v1';
  function favs(){{try{{return new Set(JSON.parse(localStorage.getItem(KEY)||'[]'))}}catch(e){{return new Set()}}}}
  var b=document.getElementById('favBtn');
  if(b){{
    var id=b.getAttribute('data-id');
    var s=favs();
    if(s.has(id)){{b.classList.add('on');b.textContent='\\u2605 已收藏'}}
    b.addEventListener('click',function(){{
      var cur=favs();
      if(cur.has(id)){{cur.delete(id);b.classList.remove('on');b.textContent='\\u2606 收藏'}}
      else{{cur.add(id);b.classList.add('on');b.textContent='\\u2605 已收藏'}}
      try{{localStorage.setItem(KEY,JSON.stringify(Array.from(cur)))}}catch(e){{}}
    }});
  }}
  var fc=document.getElementById('fbCopy');
  if(fc){{
    fc.addEventListener('click',function(){{
      var t=fc.getAttribute('data-t')||'';
      var done=function(){{var o=fc.textContent;fc.textContent='已复制，可粘贴到群或邮件';setTimeout(function(){{fc.textContent=o}},1600)}};
      if(navigator.clipboard&&navigator.clipboard.writeText){{navigator.clipboard.writeText(t).then(done,done)}}
      else{{var ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);ta.select();
        try{{document.execCommand('copy')}}catch(e){{}}document.body.removeChild(ta);done()}}
    }});
  }}
  var hv=document.querySelector('[data-hid]');
  if(hv){{
    var dd=new Date();
    var kk=''+dd.getFullYear()+('0'+(dd.getMonth()+1)).slice(-2)+('0'+dd.getDate()).slice(-2);
    var T={{ok:'正常',blocked:'可能打不开：被拦截或需登录',env:'可能打不开：需代理',dead:'已失效',server_error:'服务器异常',other:'状态不明'}};
    fetch('../data/health-lite.json?d='+kk).then(function(r){{return r.json()}}).then(function(m){{
      var v=(m.r||{{}})[hv.getAttribute('data-hid')];
      hv.textContent = v ? ((m.at||'')+' '+(T[v]||v)) : '暂无记录';
      if(v==='dead'){{
        var box=document.createElement('div');
        box.className='note';
        box.innerHTML='<span class="ni">&#9888;</span><span>最近一次巡检未通过，该站点可能已失效，可先看下方同类站点。</span>';
        var cta=document.querySelector('.cta');
        if(cta&&cta.parentNode) cta.parentNode.insertBefore(box,cta);
      }}
    }}).catch(function(){{hv.textContent='暂无记录'}});
  }}
  var c=document.getElementById('copyBtn');
  if(c){{
    c.addEventListener('click',function(){{
      var u=c.getAttribute('data-url');
      var done=function(){{var o=c.textContent;c.textContent='已复制';setTimeout(function(){{c.textContent=o}},1200)}};
      if(navigator.clipboard&&navigator.clipboard.writeText){{navigator.clipboard.writeText(u).then(done,done)}}
      else{{var ta=document.createElement('textarea');ta.value=u;document.body.appendChild(ta);ta.select();
        try{{document.execCommand('copy')}}catch(e){{}}document.body.removeChild(ta);done()}}
    }});
  }}
}})();
</script>

<script type="application/ld+json">
{{
 "@context":"https://schema.org",
 "@type":"WebPage",
 "name":"{name}",
 "description":"{desc_plain}",
 "url":"{base}/s/{id}.html",
 "isPartOf":{{"@type":"WebSite","name":"学通资源导航","url":"{base}/"}},
 "breadcrumb":{{
   "@type":"BreadcrumbList",
   "itemListElement":[
     {{"@type":"ListItem","position":1,"name":"学通资源导航","item":"{base}/"}},
     {{"@type":"ListItem","position":2,"name":"{cat}","item":"{base}/#/cat/{cat_enc}"}},
     {{"@type":"ListItem","position":3,"name":"{name}","item":"{base}/s/{id}.html"}}
   ]
 }}
}}
</script>
{cf}
</body>
</html>
'''


def icon_html(x):
    if x.get('icon'):
        return f'<img src="../{esc(x["icon"])}" alt="{esc(x["name"])}" loading="lazy">'
    initial = (x['name'] or '?').strip()[:1].upper()
    hue = 0
    for ch in x['name']:
        hue = (hue * 31 + ord(ch)) % 360
    return f'<span style="color:hsl({hue},62%,52%)">{esc(initial)}</span>'


LONG = {}
_lp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'longdesc.json')
if os.path.exists(_lp):
    LONG = json.load(open(_lp, encoding='utf-8'))

HEALTH = {}
HEALTH_AT = ''
try:
    _h = json.load(open(f'{SITE}/data/health.json', encoding='utf-8'))
    HEALTH = {x['id']: x for x in _h.get('items', [])}
    HEALTH_AT = (_h.get('checked_at') or '')[:10]
except Exception:
    pass

GH = {}
try:
    GH = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gh.json'), encoding='utf-8'))
except Exception:
    pass

CODE_HOSTS = ('github.com', 'gitlab.com', 'gitee.com', 'codeberg.org', 'bitbucket.org')
RESULT_TXT = {'ok': '正常', 'blocked': '被拦截或需登录', 'env': '未连通（可能需代理）',
              'dead': '已失效', 'server_error': '服务器异常', 'other': '状态不明'}


def cred_of(x):
    """只标可确定的：有开源仓库的算开源项目，其余不标。"""
    if x['id'].startswith('s-'):
        g = GH.get(x['id'][2:]) or {}
        if g.get('repo'):
            return '开源项目'
    host = x['url'].split('/')[2] if '://' in x['url'] else ''
    for h in CODE_HOSTS:
        if host == h or host.endswith('.' + h):
            return '开源项目'
    return ''


MAIL = 'fictional-doodle.percolate882@passinbox.com'
QQ_URL = ('https://qun.qq.com/universal-share/share?ac=1'
          '&amp;authKey=UaX2BgWRZcFL6p37Dd6oZ9y1D5hm%2BUlMgjS45ZI18s6%2BIJ7rW4tw4fP23M67n8ql'
          '&amp;busi_data=eyJncm91cENvZGUiOiIxMTMxNjE3Mzg1IiwidG9rZW4iOiIxcWNoeWFmOUx6UHZwRTN4MERTSmRXQTY3RDVwZUtsSW5YbnRZUko5ZlpJMU9PaklNbzFNYS96M3g3aEY2KzVZIiwidWluIjoiMzc2MjQ2OTk0MiJ9'
          '&amp;data=JkgNofTrsJQHTyBGuV2j7ghz60luC0l5Eh8gpg8RslUA_MCmADO3fdjqGatgwprXVLMezbdVnegk0k-xGNvs4Q'
          '&amp;svctype=4&amp;tempid=h5_group_info')

def main():
    updated = d.get('updated', time.strftime('%Y-%m-%d'))
    n = 0
    only = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
    for x in links:
        if only and x['id'] != only:
            continue
        cat = x['cat']
        sub = x.get('sub') or ''
        desc = x.get('desc') or ''
        tags = x.get('tags') or []
        tags_all = list(tags) + [r for r in (x.get('risk') or []) if r not in tags]
        tags_html = ''.join(
            f'<a class="tg {TAG_CLS.get(t, "tg-neutral")}" href="../index.html?tag={quote(t)}">{esc(t)}</a>'
            for t in tags_all
        ) or '<span class="tg tg-none">未标注</span>'
        desc_plain = esc(desc if desc else f"{x['name']}，收录于{cat}分类。")

        notes = []
        if '需代理' in tags:
            notes.append(PROXY_NOTE)
        if '需登录' in tags:
            notes.append(LOGIN_NOTE)
        if '需付费' in tags:
            notes.append(PAID_NOTE)
        long_ps = LONG.get(x['id']) or []
        long_html = ''
        if long_ps:
            long_html = '\n\n  <div class="long">' + ''.join(f'<p>{esc(t)}</p>' for t in long_ps) + '</div>'

        note_html = ''
        if notes:
            note_html = '<div class="note"><span class="ni">&#9432;</span><span>' + '<br>'.join(notes) + '</span></div>'

        rel = [y for y in by_cat.get(cat, []) if y['id'] != x['id']][:12]
        rel_html = ''.join(
            f'<a href="{y["id"]}.html"><span class="ic2">{icon_html(y)}</span>'
            f'<span class="t">{esc(y["name"])}</span></a>' for y in rel
        ) or '<div style="font-size:13px;color:var(--faint)">暂无</div>'

        domain = re.sub(r'^https?://(www\.)?', '', x['url']).split('/')[0][:48]
        issue = (f'{BASE.replace("3208259164.github.io/XuetongNavigator", "github.com/3208259164/XuetongNavigator")}'
                 f'/issues/new?title={html.escape("站点问题：" + x["name"])}'
                 f'&body={html.escape("站点：" + x["name"] + chr(10) + "地址：" + x["url"] + chr(10) + "问题描述：")}')

        cred = cred_of(x)
        cred_html = (' · <span class="cred">' + cred + '</span>') if cred else ''
        hi = HEALTH.get(x['id']) or {}
        hr = hi.get('result') or ''
        health_text = (HEALTH_AT + ' ' + RESULT_TXT.get(hr, '尚无记录')) if hr else '尚无记录'
        dead_html = ''
        if hr == 'dead':
            dead_html = ('<div class="note"><span class="ni">&#9888;</span><span>最近一次巡检（'
                         + HEALTH_AT + '）两次请求均未通过，该站点可能已失效，可先看下方同类站点。</span></div>')
        fb_text = esc(f'{x["name"]}').replace('&amp;', '&') and \
            '资源：' + esc(x['name']) + '&#10;地址：' + esc(x['url']) + '&#10;问题描述：'
        mailto = ('mailto:' + MAIL + '?subject=' + quote(f'资源反馈：{x["name"]}')
                  + '&body=' + quote(f'资源：{x["name"]}\n地址：{x["url"]}\n问题描述：'))
        page = TMPL.format(
            base=BASE, id=x['id'], name=esc(x['name']), cat=esc(cat), cat_enc=esc(cat),
            fb_text=fb_text, qq_url=QQ_URL, mailto=esc(mailto),
            cred_html=cred_html, health_text=esc(health_text), dead_html=dead_html,
            url=esc(x['url']), desc_plain=desc_plain,
            desc_full=esc(desc) if desc else desc_plain,
            long_html=long_html,
            sub_line=f' · {esc(sub)}' if sub else '',
            note_html=note_html,
            domain=esc(domain),
            tags_html=tags_html,
            updated=esc(updated),
            fav_class='',
            issue_url=issue,
            icon_html=icon_html(x),
            related=rel_html,
            cf=CF,
        )
        open(f"{OUTDIR}/{x['id']}.html", 'w', encoding='utf-8').write(page)
        n += 1

    # sitemap 不再由本脚本生成：统一用 make_sitemap.py 扫全站（否则会丢掉 p/ 与 security 页）
    print(f'生成详情页 {n} 个（sitemap 请另跑 make_sitemap.py）')


if __name__ == '__main__':
    main()
