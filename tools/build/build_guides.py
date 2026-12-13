#!/usr/bin/env python3
"""生成隐私指南文章页 a/<slug>.html 与目录页 guides.html。
数据源：guides_zh.json（译文，只读）。"""
import json, os, html

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(os.path.dirname(HERE))
BASE = 'https://3208259164.github.io/XuetongNavigator'
SRC = {  # 站内 slug -> privacytools 原文 slug
    'threat-model': 'defining-your-threat-model',
    'passwords': 'choosing-and-using-strong-passwords-and-manage-them-easily',
    'cloud-encryption': 'can-cloud-storage-be-encrypted',
    'declutter-data': 'deleting-and-decluttering-data-to-improve-privacy',
    'android-open-source': 'android-simple-open-source-apps-without-ads-tracking',
    'data-breach': 'data-breach-prevention-to-protect-your-privacy',
    'file-integrity': 'file-change-detection-or-integrity-monitoring-systems',
    'privacy-sexy': 'enforce-privacy-security-on-windows-and-macos',
    'offline-tracking': 'devices-can-be-tracked-even-when-offline-and-invade-your-privacy',
    'phone-anonymity': 'cell-phones-are-not-devices-that-aid-in-being-anonymous',
    'advanced-encryption': 'advanced-encryption-chapter',
    'emergency-plan': 'emergency-preparedness-a-plan-for-worst-case-scenarios',
    'privacy-service-audit': 'breaking-down-a-privacy-service-what-s-really-under-the-rug',
    'firewall-guide': 'a-guide-for-firewalling-your-network-connections-windows-macos-and-linux',
    'keep-to-notes': 'export-from-google-keep-import-privacynotes',
    'password-advanced': 'advanced-password-management-and-storage',
}
REL = {  # 相关收录
    'threat-model': [('安全与开源', 'security.html')],
    'passwords': [('密码管理器收录', 'security-sec.html#password-managers'), ('两步验证', 'security-sec.html')],
    'cloud-encryption': [('存储与同步', 'security-store.html'), ('文件加密', 'security-store.html')],
    'declutter-data': [('隐私实务', 'security-practice.html'), ('系统与镜像', 'security-sys.html')],
    'android-open-source': [('隐私实务', 'security-practice.html'), ('安全与开源', 'security.html')],
    'data-breach': [('密码管理器', 'security-sec.html#password-managers'), ('两步验证', 'security-sec.html')],
    'file-integrity': [('隐私实务', 'security-practice.html'), ('系统与镜像', 'security-sys.html')],
    'privacy-sexy': [('隐私实务', 'security-practice.html'), ('系统与镜像', 'security-sys.html')],
    'offline-tracking': [('隐私实务', 'security-practice.html'), ('手机与系统', 'security-sys.html')],
    'phone-anonymity': [('通信与社交', 'security-comm.html'), ('隐私实务', 'security-practice.html')],
    'advanced-encryption': [('文件加密', 'security-store.html'), ('安全与加密', 'security-sec.html')],
    'emergency-plan': [('隐私实务', 'security-practice.html'), ('系统与镜像', 'security-sys.html')],
    'privacy-service-audit': [('隐私实务', 'security-practice.html'), ('安全与开源', 'security.html')],
    'firewall-guide': [('隐私实务', 'security-practice.html'), ('系统与镜像', 'security-sys.html')],
    'keep-to-notes': [('笔记与知识库', 'security-life.html')],
    'password-advanced': [('密码管理器', 'security-sec.html#password-managers'), ('文件加密', 'security-sec.html')],
}

CSS = '''
.bhead{position:sticky;top:0;z-index:40;display:flex;align-items:center;gap:12px;height:56px;padding:0 16px;
 background:color-mix(in srgb,var(--bg) 90%,transparent);backdrop-filter:saturate(180%) blur(12px);border-bottom:1px solid var(--line)}
.bhead a{width:34px;height:34px;border-radius:9px;display:flex;align-items:center;justify-content:center;color:var(--sub);text-decoration:none;font-size:15px}
.bhead a:hover{background:var(--panel-2)}
.bhead h1{font-size:15px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bhead .cnt{margin-left:auto;font-size:12px;color:var(--faint);white-space:nowrap}
.wrap{max-width:720px;margin:0 auto;padding:18px 18px 70px}
h1.t{font-size:23px;font-weight:700;line-height:1.35;margin:6px 0 10px}
.meta{font-size:12.5px;color:var(--faint);line-height:1.8;margin-bottom:20px}
.meta a{color:var(--brand);text-decoration:none}
.art{font-size:15.5px;line-height:1.95;color:var(--text)}
.art h2{font-size:17px;font-weight:650;margin:26px 0 10px}
.art p{margin:0 0 15px}
.art ul{margin:0 0 15px;padding-left:20px}
.art li{margin-bottom:6px;line-height:1.85}
.rel{margin-top:30px;padding-top:16px;border-top:1px solid var(--line);font-size:13px;color:var(--sub)}
.rel a{color:var(--brand);text-decoration:none;margin-right:12px}
.foot{margin-top:22px;font-size:12px;color:var(--faint);line-height:1.8}
.hero{font-size:12.5px;color:var(--sub);line-height:1.75;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:13px 15px;margin-bottom:16px}
.card{display:block;background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:15px;margin-bottom:10px;text-decoration:none;color:var(--text)}
.card:hover{border-color:var(--brand)}
.card h2{font-size:15.5px;font-weight:650;margin-bottom:6px}
.card p{font-size:12.5px;color:var(--sub);line-height:1.65;margin:0}
.card .m{font-size:11px;color:var(--faint);margin-top:8px}
.tool{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:13px 14px;margin:14px 0}
.tool .tn{font-size:15px;font-weight:650;margin-bottom:5px}
.tool .td{font-size:13px;color:var(--sub);line-height:1.7;margin-bottom:10px}
.tool .tl{display:flex;flex-wrap:wrap;gap:7px}
.tool .tl a{font-size:12px;padding:4px 10px;border-radius:8px;background:var(--panel-2);color:var(--brand);text-decoration:none;border:1px solid var(--line)}
.tool .tl a:hover{border-color:var(--brand)}
.gsec{font-size:13px;font-weight:650;color:var(--sub);margin:26px 0 12px}
.gsrc{font-size:11.5px;color:var(--faint);line-height:1.8}
'''


def esc(s):
    return html.escape(str(s or ''), quote=True)


def page(title, desc, body, extra_head='', url=None):
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#f6f7f9">
<title>{esc(title)} | 学通资源导航</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:type" content="article">
<meta property="og:title" content="{esc(title)} | 学通资源导航">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{BASE}/{url or 'guides.html'}">
<meta property="og:site_name" content="学通资源导航">
<meta property="og:locale" content="zh_CN">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%232F6BFF'/%3E%3C/svg%3E">
<link rel="stylesheet" href="../assets/style.css">
<style>{CSS}</style>
{extra_head}
</head>
<body>
{body}
</body>
</html>
'''


def main():
    data = json.load(open(os.path.join(HERE, 'guides_zh.json'), encoding='utf-8'))
    items = data['items']
    for it in items:
        it.setdefault('source', 'pt')
    tp = os.path.join(HERE, 'guides_tools.json')
    tools = []
    if os.path.exists(tp):
        tools = json.load(open(tp, encoding='utf-8'))['items']
        for it in tools:
            it.setdefault('source', 'pg')
    allitems = tools + items
    os.makedirs(f'{SITE}/a', exist_ok=True)

    for it in allitems:
        slug = it['slug']
        parts = []
        for tag, text in it['blocks']:
            if tag == 'li':
                if not parts or not parts[-1].startswith('<ul'):
                    parts.append('<ul>')
                parts.append(f'<li>{esc(text)}</li>')
                parts.append('</ul>')  # 连续 li 会合并处理，见下
            elif tag == 'h2':
                parts.append(f'<h2>{esc(text)}</h2>')
            else:
                parts.append(f'<p>{esc(text)}</p>')
        # 合并相邻 ul
        body_html = ''
        buf = []
        for p in parts:
            if p == '</ul>' and buf and buf[-1] == '<ul>':
                buf.pop()
                body_html += '<ul>'
                continue
            body_html += '' if False else ''
            buf.append(p)
        # 简单可靠的重建：按块顺序组装
        out, open_ul = '', False
        for tag, text in it['blocks']:
            if tag == 'li':
                if not open_ul:
                    out += '<ul>'
                    open_ul = True
                out += f'<li>{esc(text)}</li>'
                continue
            if open_ul:
                out += '</ul>'
                open_ul = False
            if tag == 'h2':
                out += f'<h2>{esc(text)}</h2>'
            elif tag == 'tool':
                seg = text.split('|')
                name, one = seg[0], seg[1]
                links = [(seg[i], seg[i + 1]) for i in range(2, len(seg) - 1, 2)]
                lh = ''.join(f'<a href="{esc(u)}" target="_blank" rel="noopener nofollow">{esc(t)}</a>' for t, u in links)
                out += (f'<div class="tool"><div class="tn">{esc(name)}</div>'
                        f'<div class="td">{esc(one)}</div><div class="tl">{lh}</div></div>')
            else:
                out += f'<p>{esc(text)}</p>'
        if open_ul:
            out += '</ul>'

        rel = ''.join(f'<a href="{h}">{esc(t)}</a>' for t, h in (it.get('rel') or [(t, '../' + h) for t, h in REL.get(slug, [])]))
        if it.get('source') == 'pg':
            meta_html = ('判断参考 Privacy Guides（privacyguides.org），原文以 CC BY-SA 4.0 授权，'
                         f'本站改动与补充同样以 CC BY-SA 4.0 共享 · '
                         f'<a href="{it.get("source_url", "https://www.privacyguides.org/")}" target="_blank" rel="noopener nofollow">查看原文</a>')
        else:
            meta_html = ('译自 PrivacyTools.io · 原文以 CC0 1.0 发布，译文可自由转载 · '
                         f'<a href="https://privacytools.io/guides/{SRC.get(slug, "")}" target="_blank" rel="noopener nofollow">查看原文</a>')
        body = f'''<header class="bhead">
  <a href="../guides.html">&#8592;</a>
  <h1>{esc(it['title'])}</h1>
  <span class="cnt">约 {it['minutes']} 分钟</span>
</header>
<div class="wrap">
  <h1 class="t">{esc(it['title'])}</h1>
  <div class="meta">{meta_html}</div>
  <article class="art">
{out}
  </article>
  <div class="rel">相关收录：{rel}</div>
  <div class="foot">原文标题：{esc(it['title_en'])}。译文忠于原意，个别过时内容以编者注形式说明。</div>
</div>'''
        open(f'{SITE}/a/{slug}.html', 'w', encoding='utf-8').write(
            page(it['title'], it['summary'], body, url=f'a/{slug}.html'))

    # 目录页
    def card_html(it, tail=''):
        return ('<a class="card" href="a/' + it['slug'] + '.html"><h2>' + esc(it['title']) + '</h2>'
                '<p>' + esc(it['summary']) + '</p><div class="m">约 ' + str(it['minutes']) + ' 分钟' + tail + '</div></a>')
    tcards = ''.join(card_html(it, ' · 参考 Privacy Guides') for it in tools)
    pcards = ''.join(card_html(it, ' · 译自 PrivacyTools.io') for it in items)
    total = len(tools) + len(items)
    groups = ''
    if tcards:
        groups += '<div class="gsec">工具怎么选</div>' + tcards
    groups += '<div class="gsec">概念与做法</div>' + pcards
    body = ('<header class="bhead">\n  <a href="index.html">&#8592;</a>\n  <h1>隐私指南</h1>\n'
            '  <span class="cnt">' + str(total) + ' 篇</span>\n</header>\n<div class="wrap">\n'
            '  <div class="hero">前一组回答该选哪个工具，判断参考 Privacy Guides；后一组讲清具体做法，译自 PrivacyTools.io。每篇都尽量给到能直接照做的程度。</div>\n'
            + groups + '\n  <div class="foot">后续会继续补充工具导购与其余篇目，一次加几篇。</div>\n</div>')
    open(f'{SITE}/guides.html', 'w', encoding='utf-8').write(
        page('隐私指南', '隐私与安全的入门指南：工具怎么选，事情怎么做。', body))
    print(f'生成 {total} 篇文章页 + guides.html（工具 {len(tools)} 篇，做法 {len(items)} 篇）')


if __name__ == '__main__':
    main()
