#!/usr/bin/env python3
"""扫全站 html 生成 sitemap.xml（唯一来源，各生成脚本不再各写各的）。"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SITE = ROOT
BASE = 'https://3208259164.github.io/XuetongNavigator'
SKIP = {'404.html', 'offline.html'}

def pr(rel):
    if rel == 'index.html':
        return '1.0', 'daily'
    if rel in ('books.html', 'security.html'):
        return '0.8', 'weekly'
    if rel.startswith(('c/', 'security-')):
        return '0.7', 'weekly'
    return '0.6', 'weekly'

urls = []
for root, dirs, files in os.walk(SITE):
    dirs[:] = [d for d in dirs if d not in ('lab', 'tools', 'og', 'icons', 'assets', 'data', 'p', 's', 'c', 'uploads')] if False else dirs
    for f in files:
        if not f.endswith('.html') or f in SKIP:
            continue
        rel = os.path.relpath(os.path.join(root, f), SITE).replace(os.sep, '/')
        if rel.startswith(('lab/', 'tools/')):
            continue
        p, cf = pr(rel)
        loc = f'{BASE}/{"" if rel == "index.html" else rel}'
        urls.append((loc, cf, p))

urls.sort()
out = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
out += [f'  <url><loc>{u}</loc><changefreq>{cf}</changefreq><priority>{p}</priority></url>'
        for u, cf, p in urls]
out.append('</urlset>')
open(os.path.join(SITE, 'sitemap.xml'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print(f'sitemap {len(urls)} 条')
