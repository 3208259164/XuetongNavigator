#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成首页首屏用的 data/home.json。

首屏只读这个小文件（每类前 8 条 + 全站标签计数），不再一上来就拉 2.1MB 的 links.json。
其余数据（分类浏览 / 搜索 / 收藏 / 最近新增）由前端按需再取 links.json。

字段：
  updated  同 links.json
  total    全站条数
  tagc     8 个常用标签的全站计数（首页标签条用）
  preview  {分类名: [前 8 条]}

用法：
  python3 tools/gen_home.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PER = 8  # 必须与 assets/app.js 的 SEC_PER 和 rebuild_static.py 的 PER_CAT 一致
COMMON = ['免费', '中文', '开源', 'AI', '英文', '需登录', '需付费', '需代理']


def build():
    links = json.load(open(os.path.join(ROOT, 'data', 'links.json'), encoding='utf-8'))
    items = links.get('links') or []
    # 与 rebuild_static.sort_key / app.js byRank 同一套排序：dead 沉底 → 有效权重降序（稳定排序）
    try:
        hard = json.load(open(os.path.join(ROOT, 'data', 'health-score.json'), encoding='utf-8')).get('hard') or {}
    except Exception:
        hard = {}

    def _sk(it):
        n = hard.get(it.get('id'), 0)
        return (1 if it.get('status') == 'dead' else 0,
                -(it.get('weight', 0) + (4 if n == 0 else (0 if n == 1 else -10))))

    preview = {}
    for it in sorted(items, key=_sk):
        arr = preview.setdefault(it.get('cat', ''), [])
        if len(arr) < PER:
            arr.append(it)
    tagc = {}
    for c in COMMON:
        n = 0
        for it in items:
            ts = list(it.get('tags') or [])
            for r in (it.get('risk') or []):
                if r not in ts:
                    ts.append(r)
            if c in ts:
                n += 1
        if n:
            tagc[c] = n
    return {
        'updated': links.get('updated', ''),
        'total': len(items),
        'tagc': tagc,
        'preview': preview,
    }


def main():
    out = build()
    p = os.path.join(ROOT, 'data', 'home.json')
    s = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
    open(p, 'w', encoding='utf-8').write(s)
    print('data/home.json: %s 条 / %d 类 / %d 字节' % (out['total'], len(out['preview']), len(s.encode('utf-8'))))


if __name__ == '__main__':
    sys.exit(main())
