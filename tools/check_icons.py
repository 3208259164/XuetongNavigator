#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查全站 html 里引用的本地图标文件是否真的存在。

为什么要有它：2026-12-22 把 3528 个站点图标从 PNG 批量转成 WebP（改文件名），
但 security*.html 与 p/*.html（官方主题页）里的 <img src="icons/s-xxx.png">
没跟着改，545 个图标从那天起全部 404、页面上全是破图，直到 2027-01-02 才发现。
每日巡检（tools/linkcheck.py）只测 links.json 里的外站，不查本站静态资源引用，
所以这个坑没人报。本脚本专查这一项：

  - 扫描仓库里所有 .html（跳过 .git / node_modules）
  - 找出 src= / href= 指向 icons/ 下图片的引用（png / jpg / jpeg / gif / webp / svg / ico）
  - 按相对路径解析后确认文件存在；不存在就列出来并以退出码 1 结束

用法：
  python3 tools/check_icons.py            # CI 里跑
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = re.compile(r'''(?:src|href)\s*=\s*["']([^"']*icons/[^"'\s]+?\.(?:png|jpe?g|gif|webp|svg|ico))(?:\?[^"']*)?["']''', re.I)
SKIP_DIRS = {'.git', 'node_modules', 'tools', '__pycache__'}


def main():
    scanned = 0
    refs = 0
    missing = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if not f.endswith('.html'):
                continue
            p = os.path.join(dp, f)
            try:
                s = open(p, encoding='utf-8', errors='replace').read()
            except Exception:
                continue
            scanned += 1
            for m in REF.finditer(s):
                u = m.group(1)
                if u.startswith(('http://', 'https://', 'data:', '//')):
                    continue
                rel = os.path.normpath(os.path.join(os.path.dirname(os.path.relpath(p, ROOT)), u))
                rel = rel.replace('\\', '/')
                if rel.startswith('..'):
                    rel = rel.lstrip('./')
                refs += 1
                if not os.path.exists(os.path.join(ROOT, rel)):
                    missing.append((os.path.relpath(p, ROOT), u, rel))
    print('扫描 %d 个 html、%d 处 icons/ 引用' % (scanned, refs))
    if missing:
        print('::error::有 %d 处图标引用指向不存在的文件（会显示破图）：' % len(missing))
        for f, u, rel in missing[:60]:
            print('  %s  →  %s' % (f, u))
        if len(missing) > 60:
            print('  … 还有 %d 处' % (len(missing) - 60))
        print('提示：图标转 WebP 后文件名变了（xxx.png → xxx.webp），老页面里的 .png 引用会全部 404；'
              '若 icons/ 下确实没有该图标，删掉对应的 <img>/<link rel="icon"> 标签即可。')
        return 1
    print('全部图标引用都有对应文件')
    return 0


if __name__ == '__main__':
    sys.exit(main())
