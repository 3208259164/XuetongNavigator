#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把详情页里残留的「平台营销模板」描述，同步成 data/links.json 里的新描述。

背景：网盘类条目的 desc 早先是从网盘分享页整段抄来的宣传语
（「夸克网盘是夸克推出的一款云服务产品……」「百度网盘为您提供文件的网络备份……」），
和资源本身毫无关系。data/links.json 已经清洗过，但 s/*.html 是已提交的静态页，
rebuild_static.py 刻意不重建详情页（怕覆盖人工写的长文），所以页面一直没跟上。

这个脚本只做一件事：只认「页面上的 desc 仍是已知模板文案」的页面，
把它的四处描述同步成数据里的新值，其余页面一个字节都不碰。

替换的四处：
  1. <div class="desc">…</div>
  2. <meta name="description" content="…">
  3. <meta property="og:description" content="…">
  4. JSON-LD 里的 "description": "…"

用法：
  python3 tools/sync_detail_desc.py            # 实际修改
  python3 tools/sync_detail_desc.py --check    # 只统计，不写文件
"""
import json
import os
import re
import sys
import html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 已知的平台营销模板（与 audit_quality.py 的 MARKETING 同一口径）
MARKETING = re.compile(r'夸克网盘是夸克推出|百度网盘为您提供|阿里云盘是阿里巴巴|迅雷是一款下载')


def esc(t):
    return html.escape(str(t if t is not None else ''), quote=True)


def main():
    check = '--check' in sys.argv
    data = json.load(open(os.path.join(ROOT, 'data', 'links.json'), encoding='utf-8'))
    desc_of = {x['id']: (x.get('desc') or '') for x in data['links']}

    total = hit = fixed = skipped = 0
    for name in sorted(os.listdir(os.path.join(ROOT, 's'))):
        if not name.endswith('.html'):
            continue
        total += 1
        rid = name[:-5]
        p = os.path.join(ROOT, 's', name)
        s = open(p, encoding='utf-8').read()

        m = re.search(r'<div class="desc">(.*?)</div>', s, re.S)
        if not m:
            continue
        cur = m.group(1)
        if not MARKETING.search(cur):
            continue          # 不是模板文案（可能是人工写的），不动
        hit += 1

        new = desc_of.get(rid)
        if not new:
            continue          # 数据里没有这条，跳过
        if new.strip() == html.unescape(cur).strip():
            continue

        out = s
        # 1) 正文描述
        out = out[:m.start()] + '<div class="desc">' + esc(new) + '</div>' + out[m.end():]
        # 2) meta description
        out = re.sub(r'(<meta name="description" content=")[^"]*(")',
                     lambda mm: mm.group(1) + esc(new) + mm.group(2), out, count=1)
        # 3) og:description
        out = re.sub(r'(<meta property="og:description" content=")[^"]*(")',
                     lambda mm: mm.group(1) + esc(new) + mm.group(2), out, count=1)
        # 4) JSON-LD
        out = re.sub(r'("description":\s*)"(?:[^"\\]|\\.)*"',
                     lambda mm: mm.group(1) + json.dumps(new, ensure_ascii=False), out, count=1)

        if out != s:
            fixed += 1
            if not check:
                open(p, 'w', encoding='utf-8', newline='').write(out)
        else:
            skipped += 1

    print('详情页 %d 个，命中模板文案 %d 个，已同步 %d 个%s' % (
        total, hit, fixed, '（--check 未写入）' if check else ''))
    if skipped:
        print('其中 %d 个页面内容与数据已一致，跳过' % skipped)


if __name__ == '__main__':
    main()
