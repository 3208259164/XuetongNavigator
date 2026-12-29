#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 RSS 2.0：feed.xml（全站最新收录）+ feed/<分类>.xml（各分类最新收录）。

条目没有收录时间字段，「最新收录」只能按编号倒序（l1234 → 1234）。
由 tools/rebuild_static.py 在重建与 --check 时调用，也可单独跑：
  python3 tools/gen_feed.py           # 写 feed.xml 与 feed/*.xml
  python3 tools/gen_feed.py --check   # 只检查是否最新（退出码 1 = 有差异）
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
FEED_DIR = os.path.join(ROOT, 'feed')
LIMIT = 60                      # 每个 feed 只放最新收录的 60 条，别太大
TZ = timezone(timedelta(hours=8))   # 站点用北京时间


def esc(s):
    return html.escape(str(s if s is not None else ''), quote=False).strip()


def esc_attr(s):
    return html.escape(str(s if s is not None else ''), quote=True).strip()


def id_num(x):
    m = re.search(r'(\d+)$', str(x.get('id', '')))
    return int(m.group(1)) if m else 0


def _slug(name):
    """分类名 → 文件名（与 rebuild_static.cat_slug 同一套映射：AI 工具 → gongju 等历史命名要保留）。"""
    try:
        import rebuild_static
        return rebuild_static.cat_slug(name)
    except Exception:
        return re.sub(r'[^a-z0-9]', '', ''.join(__import__('pypinyin').lazy_pinyin(name)))


def _dt(updated):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', str(updated or ''))
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 8, 0, tzinfo=TZ)
        except Exception:
            pass
    return datetime.now(TZ).replace(hour=8, minute=0, second=0, microsecond=0)


def _render(newest, updated, title, self_rel, desc):
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        '<channel>',
        '<title>%s</title>' % esc(title),
        '<link>%s/</link>' % SITE,
        '<atom:link href="%s/%s" rel="self" type="application/rss+xml"/>' % (SITE, self_rel),
        '<description>%s</description>' % esc(desc),
        '<language>zh-CN</language>',
        '<lastBuildDate>%s</lastBuildDate>' % format_datetime(_dt(updated)),
    ]
    for it in newest:
        url = '%s/s/%s.html' % (SITE, esc_attr(it.get('id', '')))
        d = (it.get('desc') or '').strip()
        meta = ' · '.join([x for x in (it.get('cat') or '', it.get('sub') or '') if x])
        if meta:
            d = (d + '（' + meta + '）') if d else meta
        out += [
            '<item>',
            '<title>%s</title>' % esc(it.get('name', '')),
            '<link>%s</link>' % url,
            '<guid isPermaLink="true">%s</guid>' % url,
            '<description>%s</description>' % esc(d),
            '</item>',
        ]
    out += ['</channel>', '</rss>', '']
    return '\n'.join(out)


def build(links, updated=''):
    """全站 feed：最新收录 60 条。"""
    newest = sorted(links, key=id_num, reverse=True)[:LIMIT]
    return _render(newest, updated, '学通资源导航 · 最新收录', 'feed.xml',
                   '学通资源导航收录的网站与工具，本 feed 是最近收录的 %d 条（按收录编号倒序，条目没有日期字段）；'
                   '站内共收录 %d 条。' % (len(newest), len(links)))


def all_feeds(links, updated=''):
    """返回 {相对路径: XML 文本}：feed.xml + 每个分类一个 feed/<slug>.xml。"""
    out = {'feed.xml': build(links, updated)}
    by_cat = {}
    for x in links:
        by_cat.setdefault(x.get('cat') or '', []).append(x)
    for cat, arr in by_cat.items():
        newest = sorted(arr, key=id_num, reverse=True)[:LIMIT]
        slug = _slug(cat)
        out['feed/%s.xml' % slug] = _render(
            newest, updated, '学通资源导航 · %s' % cat, 'feed/%s.xml' % slug,
            '学通资源导航「%s」分类收录的网站与工具，本 feed 是最近收录的 %d 条（按收录编号倒序）；'
            '该分类共收录 %d 条。' % (cat, len(newest), len(arr)))
    return out


def main():
    check = '--check' in sys.argv
    d = json.load(open(os.path.join(ROOT, 'data', 'links.json'), encoding='utf-8'))
    feeds = all_feeds(d.get('links', []), d.get('updated', ''))
    bad = []
    for rel, want in feeds.items():
        fp = os.path.join(ROOT, rel)
        cur = open(fp, encoding='utf-8').read() if os.path.exists(fp) else ''
        if cur == want:
            continue
        bad.append(rel)
        if not check:
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            open(fp, 'w', encoding='utf-8', newline='').write(want)
            print('已生成 %s（%d 字节）' % (rel, len(want.encode('utf-8'))))
    if check:
        if bad:
            print('::error::RSS 与 links.json 不一致（%d 个）：%s，请运行 python3 tools/gen_feed.py'
                  % (len(bad), ', '.join(bad[:6])))
            return 1
        print('feed.xml 与 %d 个分类 feed 均已是最新' % (len(feeds) - 1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
