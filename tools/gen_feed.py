#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 feed.xml（RSS 2.0，最新收录）。

条目没有收录时间字段，「最新收录」只能按编号倒序（l1234 → 1234）。
由 tools/rebuild_static.py 在重建时调用，也可单独跑：
  python3 tools/gen_feed.py           # 写 feed.xml
  python3 tools/gen_feed.py --check   # 只检查 feed.xml 是否最新（退出码 1 = 有差异）
"""
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://3208259164.github.io/XuetongNavigator'
OUT = os.path.join(ROOT, 'feed.xml')
LIMIT = 60                      # 只放最近收录的 60 条，feed 别太大
TZ = timezone(timedelta(hours=8))   # 站点用北京时间


def esc(s):
    return html.escape(str(s if s is not None else ''), quote=False).strip()


def esc_attr(s):
    return html.escape(str(s if s is not None else ''), quote=True).strip()


def id_num(x):
    m = re.search(r'(\d+)$', str(x.get('id', '')))
    return int(m.group(1)) if m else 0


def build(links, updated=''):
    dt = None
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', str(updated or ''))
    if m:
        try:
            dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 8, 0, tzinfo=TZ)
        except Exception:
            dt = None
    if dt is None:
        dt = datetime.now(TZ).replace(hour=8, minute=0, second=0, microsecond=0)

    newest = sorted(links, key=id_num, reverse=True)[:LIMIT]
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        '<channel>',
        '<title>学通资源导航 · 最新收录</title>',
        '<link>%s/</link>' % SITE,
        '<atom:link href="%s/feed.xml" rel="self" type="application/rss+xml"/>' % SITE,
        '<description>%s</description>' % esc(
            '学通资源导航收录的网站与工具，本 feed 是最近收录的 %d 条（按收录编号倒序，条目没有日期字段）；'
            '站内共收录 %d 条。' % (len(newest), len(links))),
        '<language>zh-CN</language>',
        '<lastBuildDate>%s</lastBuildDate>' % format_datetime(dt),
    ]
    for it in newest:
        url = '%s/s/%s.html' % (SITE, esc_attr(it.get('id', '')))
        desc = (it.get('desc') or '').strip()
        meta = ' · '.join([x for x in (it.get('cat') or '', it.get('sub') or '') if x])
        if meta:
            desc = (desc + '（' + meta + '）') if desc else meta
        out += [
            '<item>',
            '<title>%s</title>' % esc(it.get('name', '')),
            '<link>%s</link>' % url,
            '<guid isPermaLink="true">%s</guid>' % url,
            '<description>%s</description>' % esc(desc),
            '</item>',
        ]
    out += ['</channel>', '</rss>', '']
    return '\n'.join(out)


def main():
    check = '--check' in sys.argv
    d = json.load(open(os.path.join(ROOT, 'data', 'links.json'), encoding='utf-8'))
    want = build(d.get('links', []), d.get('updated', ''))
    cur = open(OUT, encoding='utf-8').read() if os.path.exists(OUT) else ''
    if cur == want:
        print('feed.xml 已是最新（%d 字节）' % len(want.encode('utf-8')))
        return 0
    if check:
        print('::error::feed.xml 与 links.json 不一致，请运行 python3 tools/gen_feed.py')
        return 1
    open(OUT, 'w', encoding='utf-8', newline='').write(want)
    print('已生成 feed.xml（%d 字节）' % len(want.encode('utf-8')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
