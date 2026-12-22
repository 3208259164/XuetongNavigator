#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按内容哈希生成版本串，写入三处（index.html 的 app.js?v=、app.js 的 DATA_VER、sw.js 的 VERSION）。

为什么用内容哈希而不是提交号或日期：
  - 用提交号/日期，每次 push 都换版本，Service Worker 激活会清空全部缓存，
    用户每次访问都要重下 links.json（860KB 以上）；
  - 用内容哈希，只有数据或前端真的变了才换，其余时间缓存照常命中。

用法：
  python3 tools/gen_version.py          # 写入
  python3 tools/gen_version.py --check  # 只校验，不一致退出 1（CI 用）
"""
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 参与哈希的文件：数据、样式、前端逻辑。health 与页面不参与，每天巡检不会触发换版本。
# books.json 在内：书库页用它，Service Worker 的运行时缓存会先给旧数据，靠版本串换缓存才可靠。
FILES = ['data/links.json', 'data/cats.json', 'data/books.json', 'data/home.json', 'data/topics.json',
         'assets/style.css', 'assets/detail.css', 'assets/guide.css', 'assets/app.js']


def norm(path, text):
    """把会随版本变动的字样替换成占位，避免自引用。"""
    if path.endswith('app.js'):
        return re.sub(r"var DATA_VER = '[^']*';", "var DATA_VER = 'X';", text)
    if path.endswith('index.html'):
        return re.sub(r'(assets/app\.js\?v=)[0-9a-zA-Z]+', r'\1X', text)
    return text


def compute():
    m = hashlib.sha256()
    for f in FILES:
        p = os.path.join(ROOT, f)
        text = open(p, encoding='utf-8').read()
        m.update(norm(f, text).encode('utf-8'))
    return m.hexdigest()[:10]


def read_current():
    idx = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    app = open(os.path.join(ROOT, 'assets', 'app.js'), encoding='utf-8').read()
    sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
    a = re.search(r'assets/app\.js\?v=([0-9a-zA-Z]+)', idx)
    b = re.search(r"var DATA_VER = '([^']*)'", app)
    c = re.search(r"var VERSION = '([^']*)'", sw)
    return (a.group(1) if a else None, b.group(1) if b else None, c.group(1) if c else None)


def apply(ver):
    p = os.path.join(ROOT, 'index.html')
    s = open(p, encoding='utf-8').read()
    s = re.sub(r'(assets/app\.js\?v=)[0-9a-zA-Z]+', r'\g<1>' + ver, s, count=1)
    open(p, 'w', encoding='utf-8').write(s)

    p = os.path.join(ROOT, 'assets', 'app.js')
    s = open(p, encoding='utf-8').read()
    s = re.sub(r"var DATA_VER = '[^']*';", "var DATA_VER = '%s';" % ver, s, count=1)
    open(p, 'w', encoding='utf-8').write(s)

    p = os.path.join(ROOT, 'sw.js')
    s = open(p, encoding='utf-8').read()
    s = re.sub(r"var VERSION = '[^']*';", "var VERSION = '%s';" % ver, s, count=1)
    open(p, 'w', encoding='utf-8').write(s)


def main():
    check = '--check' in sys.argv
    want = compute()
    cur = read_current()
    if cur[0] == want and cur[1] == want and cur[2] == want:
        print('版本串一致：%s' % want)
        return 0
    if check:
        print('::error::版本串与内容哈希不一致（index=%s app=%s sw=%s，应为 %s）。'
              '改完数据或前端后请运行 python3 tools/gen_version.py' % (cur[0], cur[1], cur[2], want))
        return 1
    apply(want)
    print('版本串已更新为 %s（原 index=%s app=%s sw=%s）' % (want, cur[0], cur[1], cur[2]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
