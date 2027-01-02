#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「中文马克思主义文库·PDF 文库」（文库镜像）的 PDF 直链补进 data/books.json。

来源：https://marxists.org.cn.incn.me/chinese/pdf/marxism-library.htm（14 个分类页，GBK 编码）
规则（2027-01-02 用户选定 A 方案）：
  - 逐页解析 <a href="*.pdf">，得到 2347 条去重直链（200 application/pdf，可直接外链）
  - 与现有书库按「书名归一化」比对，**同名一律跳过**（178 条，多为与现有 HTML 卷同名的列宁全集 PDF）
  - 新增条目 id 用 m0001…；group 沿用「马克思恩格斯 / 列宁」，其余进新组「马库PDF文库」（tag=分类名）

用法：
  python3 tools/build_books_mia.py            # 写 data/books.json（幂等：已有 id 不重复加）
  python3 tools/build_books_mia.py --dry      # 只打印统计
"""
import html
import json
import os
import re
import sys
import urllib.request
from urllib.parse import urljoin

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://marxists.org.cn.incn.me/chinese/pdf/'

# 子页 → 分类名（顺序与 PDF 文库目录一致）
SUBS = [
    ('me-old.htm', '马克思恩格斯全集·中文1版'),
    ('me-2.htm', '马克思恩格斯全集·中文2版'),
    ('lenin.htm', '列宁全集·图像版'),
    ('lenin-old.htm', '列宁全集·文字版'),
    ('lenin-2017.htm', '列宁全集·2017增订版'),
    ('others.htm', '中国共产党人的著作'),
    ('russian_communists.htm', '苏联和其他国家著作'),
    ('marxism_philosophy.htm', '马克思主义基础·哲学'),
    ('marxism_economics.htm', '马克思主义基础·政治经济学'),
    ('history_of_international.htm', '国际共产主义运动文献'),
    ('keyevents.htm', '国际共运重大事件'),
    ('biography.htm', '国际共运人物传记'),
    ('international.htm', '国际歌'),
    ('literature.htm', '文艺作品'),
]

# 分类 → (group, tag, author)
MAP = {
    '马克思恩格斯全集·中文1版': ('马克思恩格斯', '全集', '马克思恩格斯'),
    '马克思恩格斯全集·中文2版': ('马克思恩格斯', '全集', '马克思恩格斯'),
    '列宁全集·图像版': ('列宁', '全集', '列宁'),
    '列宁全集·文字版': ('列宁', '全集', '列宁'),
    '列宁全集·2017增订版': ('列宁', '全集', '列宁'),
    '中国共产党人的著作': ('马库PDF文库', '中共著作', ''),
    '苏联和其他国家著作': ('马库PDF文库', '苏联与各国', ''),
    '马克思主义基础·哲学': ('马库PDF文库', '哲学', ''),
    '马克思主义基础·政治经济学': ('马库PDF文库', '政治经济学', ''),
    '国际共产主义运动文献': ('马库PDF文库', '国际共运', ''),
    '国际共运重大事件': ('马库PDF文库', '重大事件', ''),
    '国际共运人物传记': ('马库PDF文库', '人物传记', ''),
    '国际歌': ('马库PDF文库', '国际歌', ''),
    '文艺作品': ('马库PDF文库', '文艺', ''),
}
NEW_GROUP = '马库PDF文库'


def norm(t):
    t = re.sub(r'\s+', '', str(t or '')).replace('《', '').replace('》', '')
    t = t.replace('（', '(').replace('）', ')')
    return re.sub(r'''[()"'“”‘’!！?？:：,，。.、\-—_·]''', '', t).lower()


def fetch(page):
    req = urllib.request.Request(BASE + page, headers={'User-Agent': 'Mozilla/5.0'})
    raw = urllib.request.urlopen(req, timeout=60).read()
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return raw.decode('gb18030', errors='ignore')


def crawl():
    out, seen = [], set()
    for page, cat in SUBS:
        t = fetch(page)
        for m in re.finditer(r'<a[^>]+href="([^"]+\.pdf)"[^>]*>(.*?)</a>', t, re.S | re.I):
            href = m.group(1)
            label = html.unescape(re.sub(r'<[^>]+>', '', m.group(2))).strip()
            label = re.sub(r'\s+', ' ', label)[:120]
            u = urljoin(BASE + page, href)
            if u in seen:
                continue
            seen.add(u)
            g, tag, author = MAP[cat]
            out.append({'u': u, 't': label, 'cat': cat, 'g': g, 'tag': tag, 'a': author})
    return out


def main():
    dry = '--dry' in sys.argv
    pdfs = crawl()
    print('抓取去重 PDF 直链：%d 条' % len(pdfs))
    p = os.path.join(ROOT, 'data', 'books.json')
    d = json.load(open(p, encoding='utf-8'))
    books = d['books']
    have = {norm(x.get('title')) for x in books}
    old = [x for x in books if str(x.get('id', '')).startswith('m')]
    skip = [x for x in pdfs if norm(x['t']) in have]
    add = [x for x in pdfs if norm(x['t']) not in have]
    print('同名跳过 %d，新增 %d' % (len(skip), len(add)))
    if dry:
        return
    n0 = len(old)
    for i, x in enumerate(add, start=n0 + 1):
        books.append({'id': 'm%04d' % i, 'title': x['t'], 'author': x['a'], 'group': x['g'],
                      'tag': x['tag'], 'fmt': 'pdf', 'url': x['u'], 'desc': ''})
    # 重算分组计数（保持原顺序，新组追加在末尾）
    order = [g['name'] for g in d['groups']]
    if NEW_GROUP not in order:
        order.append(NEW_GROUP)
    cnt = {k: 0 for k in order}
    for b in books:
        k = b.get('group') if b.get('group') in cnt else ''
        cnt[k] = cnt.get(k, 0) + 1
    d['groups'] = [{'name': k, 'count': cnt.get(k, 0)} for k in order]
    d['count'] = len(books)
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(p + '.tmp', p)
    print('books.json 现在 %d 本；分部：%s' % (len(books),
                                        ', '.join('%s %d' % (g['name'] or '(无)', g['count']) for g in d['groups'])))


if __name__ == '__main__':
    main()
