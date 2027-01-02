#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把数据里的数字 / 日期注入 README.md、about.html、index.html 侧栏，免得手写数字过期。

由 tools/rebuild_static.py 在重建与 --check 时调用；也可单独跑：
  python3 tools/gen_counts.py           # 写入
  python3 tools/gen_counts.py --check   # 只检查（退出码 1 = 有差异）
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load():
    links = json.load(open(os.path.join(ROOT, 'data', 'links.json'), encoding='utf-8'))
    cats = json.load(open(os.path.join(ROOT, 'data', 'cats.json'), encoding='utf-8'))['cats']
    try:
        sec = json.load(open(os.path.join(ROOT, 'data', 'security.json'), encoding='utf-8')).get('count', 0)
    except Exception:
        sec = 0
    try:
        topics = len(json.load(open(os.path.join(ROOT, 'data', 'topics.json'), encoding='utf-8'))['items'])
    except Exception:
        topics = 0
    try:
        books = json.load(open(os.path.join(ROOT, 'data', 'books.json'), encoding='utf-8')).get('count', 0)
    except Exception:
        books = 0
    guides = None
    ad = os.path.join(ROOT, 'a')
    if os.path.isdir(ad):
        g = len([f for f in os.listdir(ad) if f.endswith('.html')])
        guides = g or None
    return {
        'n': len(links.get('links', [])),
        'cats': len(cats),
        'subs': sum(len(c.get('subs') or []) for c in cats),
        'sec': sec,
        'topics': topics,
        'guides': guides,
        'books': books,
        'updated': links.get('updated') or '',
    }


def build_readme(text, v):
    t = text
    p1 = r'- \d+ 条资源、\d+ 个一级分类、\d+ 个子分类'
    t = re.sub(p1, '- %d 条资源、%d 个一级分类、%d 个子分类' % (v['n'], v['cats'], v['subs']), t, count=1)
    p2 = r'每条资源一个详情页（\d+ 个），另有 \d+ 个工具与专题详情页'
    t = re.sub(p2, '每条资源一个详情页（%d 个），另有 %d 个工具与专题详情页' % (v['n'], v['sec']), t, count=1)
    if v['guides']:
        t = re.sub(r'- \d+ 篇隐私指南，译自 PrivacyTools\.io', '- %d 篇隐私指南，译自 PrivacyTools.io' % v['guides'], t, count=1)
    if v['updated']:
        t = re.sub(r'  "count": \d+,\n  "updated": "[0-9-]+"',
                   '  "count": %d,\n  "updated": "%s"' % (v['n'], v['updated']), t, count=1)
    return t


def build_about(text, v):
    m = re.search(r'最近一次数据更新：(\d{4}-\d{2}-\d{2}) · 当前收录 (\d+) 条资源、(\d+) 个分类、(\d+) 款隐私安全工具、(\d+) 篇指南。', text)
    if not m:
        return text
    g = v['guides'] if v['guides'] else int(m.group(5))
    rep = '最近一次数据更新：%s · 当前收录 %d 条资源、%d 个分类、%d 款隐私安全工具、%d 篇指南。' % (
        v['updated'] or m.group(1), v['n'], v['cats'], v['sec'], g)
    return text[:m.start()] + rep + text[m.end():]


def build_index(text, v):
    t = text
    # 经典书库入口的「N 部」
    if v.get('books'):
        t = re.sub(r'(<span class="lib-txt">经典书库</span>\s*<span class="lib-more">)\d+( 部</span>)',
                   lambda m: m.group(1) + str(v['books']) + m.group(2), t, count=1)
    # 隐私安全入口的「N 个」
    t = re.sub(r'(<span class="lib-txt">隐私安全</span>\s*<span class="lib-more">)\d+( 个</span>)',
               lambda m: m.group(1) + str(v['sec']) + m.group(2), t, count=1)
    # 网络扫盲入口的「N 节 · M 篇」：节数来自课程本身（beginner.html），篇数 = 专栏条目数
    t = re.sub(r'(<span class="lib-txt">网络扫盲</span>\s*<span class="lib-more">)(\d+)( 节 · )\d+( 篇</span>)',
               lambda m: m.group(1) + m.group(2) + m.group(3) + str(v['topics']) + m.group(4), t, count=1)
    return t


def build_opensearch(text, v):
    """opensearch.xml 里的收录条数。"""
    return re.sub(r'站内共收录 \d+ 条', '站内共收录 %d 条' % v['n'], text, count=1)


def build_books_page(text, v):
    """books.html 里写死的书库条数（meta description / JSON-LD 的 numberOfItems）。"""
    if not v.get('books'):
        return text
    t = re.sub(r'共 \d+ 条', '共 %d 条' % v['books'], text)
    t = re.sub(r'"numberOfItems":\s*\d+', '"numberOfItems": %d' % v['books'], t)
    return t


TARGETS = [('README.md', build_readme), ('about.html', build_about), ('index.html', build_index),
           ('opensearch.xml', build_opensearch), ('books.html', build_books_page)]


def main():
    check = '--check' in sys.argv
    v = _load()
    bad = 0
    for rel, fn in TARGETS:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            continue
        cur = open(p, encoding='utf-8').read()
        want = fn(cur, v)
        if cur != want:
            if check:
                print('数字与数据不一致：%s' % rel)
                bad += 1
            else:
                open(p, 'w', encoding='utf-8', newline='').write(want)
                print('已更新 %s 的统计数字' % rel)
    if not bad and check:
        print('README / about / 侧栏数字与数据一致（%d 条 / %d 分类 / %d 子类）' % (v['n'], v['cats'], v['subs']))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
