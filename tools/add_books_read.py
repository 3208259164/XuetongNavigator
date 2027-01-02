#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给书库里的马库 PDF 条目补「马库文字版」网页地址（字段 read）。

背景：马库（marxists.org.cn.incn.me）的 PDF 文库是扫描件 PDF 直链，单连接约 45KB/s、
抽样中位 11MB，手机点开要等几分钟；而同一台主机上的「中文马克思主义文库」网页版
（HTML 文字版）几十 KB 就打开。凡是马库同时有文字版的条目，补一个 read 字段，
books.html 就能把主链接指向文字版（秒开），PDF 直链降为展开卡里的下载按钮。

规则（幂等，可重复运行）：
  1) 《马克思恩格斯全集》中文第一版 1–50 卷：me01a.pdf / me01.pdf → /chinese/marx-engels/NN/index.htm
     其中 26、46、47、48、49 卷文字版缺页（实测 404），不补。
  2) 《马克思恩格斯文集》10 卷：mea01.pdf → /chinese/marx-engels2/NN/index.htm
  3) 以下 8 条经逐页核对标题后人工指定（同名但作者不同的 2 条——《马克思的经济学说》
     m0390 是考茨基的、《保卫马克思主义》m0395 是梅林的，马库那个 HTML 页是别人写的，不补）。

用法：
  python3 tools/add_books_read.py            # 写入 data/books.json
  python3 tools/add_books_read.py --verify   # 顺带 HEAD 校验每个 read 地址（慢，约 1 分钟）
"""
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIR = 'https://marxists.org.cn.incn.me'
ME1_HTML = set(range(1, 26)) | set(range(27, 46)) | {50}      # 有文字版卷目录的卷次
EXPLICIT = {
    'm0362': '/chinese/bakunin/articles/index.htm',                                            # 《巴枯宁言论》
    'm0509': '/chinese/isaac-deutcher/1967/index.htm',                                         # 未结束的革命
    'm1576': '/chinese/ernest-mandel/marxist.org-chinese-mandel-1979book2.htm',               # 欧洲共产主义的危机
    'm1967': '/chinese/communist-international/2-192007-08/index.htm',                         # 共产国际二大文件
    'm1968': '/chinese/communist-international/3-192106-07/index.htm',                         # 共产国际三大文件
    'm1975': '/chinese/bernstein/1904/index.htm',                                              # 伯恩斯坦《拉萨尔》
    'm1980': '/chinese/trotsky/1929/trotsky_1929book.htm',                                     # 托洛茨基自传
    'm1981': '/chinese/wangfanxi/1957book/marxist.org-chinese-wong-1957book.htm',             # 双山回忆录
}


def read_of(b):
    i = str(b.get('id') or '')
    u = str(b.get('url') or '')
    if i in EXPLICIT:
        return MIR + EXPLICIT[i]
    m = re.search(r'/chinese/pdf/marx-engels/me(\d\d)[abc]?\.pdf$', u)
    if m and int(m.group(1)) in ME1_HTML:
        return MIR + '/chinese/marx-engels/%02d/index.htm' % int(m.group(1))
    m = re.search(r'/chinese/pdf/marx-engels/mea(\d\d)\.pdf$', u)
    if m and 1 <= int(m.group(1)) <= 10:
        return MIR + '/chinese/marx-engels2/%02d/index.htm' % int(m.group(1))
    return None


def main():
    p = os.path.join(ROOT, 'data', 'books.json')
    d = json.load(open(p, encoding='utf-8'))
    n = 0
    for b in d['books']:
        r = read_of(b)
        if r:
            b['read'] = r
            n += 1
        elif 'read' in b:
            del b['read']
    if '--verify' in sys.argv:
        bad = []
        for b in d['books']:
            if not b.get('read'):
                continue
            try:
                req = urllib.request.Request(b['read'], method='HEAD',
                                             headers={'User-Agent': 'Mozilla/5.0'})
                code = urllib.request.urlopen(req, timeout=25).status
            except Exception as e:
                code = str(e)[:60]
            if code != 200:
                bad.append((b['id'], b['read'], code))
        print('校验失败 %d 条：' % len(bad), bad[:10])
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(p + '.tmp', p)
    print('已为 %d 条书目补上「马库文字版」read 字段（共 %d 本）' % (n, len(d['books'])))


if __name__ == '__main__':
    main()
