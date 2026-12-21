#!/usr/bin/env python3
"""学通资源导航 · 数据质量审计

只做客观可核验的检查，不评价站点好坏。输出分三级：
  critical 应当修复（数据自相矛盾、重复、明显损坏）
  warn     建议看一眼（描述过短、图标缺失、巡检异常）
  info     统计信息

用法：
  python3 tools/audit_quality.py            # 文本报告
  python3 tools/audit_quality.py --json     # JSON（供 CI 使用）
  python3 tools/audit_quality.py --strict   # 有 critical 时退出码 1
"""
import json, os, re, sys, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINKS = os.path.join(ROOT, 'data', 'links.json')
CATS = os.path.join(ROOT, 'data', 'cats.json')
HEALTH = os.path.join(ROOT, 'data', 'health-lite.json')  # 每日更新的是 lite（health.json 只留 artifact，不再提交）

JUNK_SUBS = {'首页', '顶部', '已失效'}
MOJIBAKE = re.compile(r'[ÃÂåãâäçæ]{2,}|ï¼|å¯¹|æ·±')

# 平台营销模板：从网盘分享页整段抄来的宣传语，和资源本身无关。
# 典型形如「夸克网盘是夸克推出的一款云服务产品……」「百度网盘为您提供文件的网络备份……」
MARKETING = re.compile(r'夸克网盘是夸克推出|百度网盘为您提供|阿里云盘是阿里巴巴|迅雷是一款下载')


def norm_url(u):
    u = re.sub(r'^https?://', '', (u or '').strip().lower()).rstrip('/')
    return u[4:] if u.startswith('www.') else u


def main():
    links = json.load(open(LINKS, encoding='utf-8'))['links']
    cats = json.load(open(CATS, encoding='utf-8'))['cats']
    health = {}
    if os.path.exists(HEALTH):
        h = json.load(open(HEALTH, encoding='utf-8'))
        health = {k: {'result': v} for k, v in (h.get('r') or {}).items()}
        health_at = h.get('at', '')
    else:
        health_at = ''

    crit, warn, info = [], [], []

    # 1 重复 URL
    cu = collections.defaultdict(list)
    for x in links:
        cu[norm_url(x['url'])].append(x)
    for u, arr in cu.items():
        if len(arr) > 1:
            crit.append({'check': '重复URL', 'url': u,
                         'items': [f"{x['id']} {x['name']}" for x in arr]})

    # 2 重复名称
    cn = collections.defaultdict(list)
    for x in links:
        cn[x['name'].strip()].append(x)
    for n, arr in cn.items():
        if len(arr) > 1:
            crit.append({'check': '重复名称', 'name': n,
                         'items': [f"{x['id']} {x['url'][:50]}" for x in arr]})

    # 3 分类体系一致性
    cat_count = collections.Counter(x['cat'] for x in links)
    sub_count = collections.defaultdict(collections.Counter)
    for x in links:
        if x.get('sub'):
            sub_count[x['cat']][x['sub']] += 1
    for c in cats:
        n = c['name']
        if c.get('count') != cat_count.get(n, 0):
            crit.append({'check': '分类计数不符', 'cat': n,
                         'cats_json': c.get('count'), 'actual': cat_count.get(n, 0)})
        declared = {s['name'] for s in c.get('subs', [])}
        for sub, cnt in sub_count.get(n, {}).items():
            if sub not in declared:
                crit.append({'check': '子分类未登记', 'cat': n, 'sub': sub, 'count': cnt})
        for s in c.get('subs', []):
            actual = sub_count.get(n, {}).get(s['name'], 0)
            if s.get('count') != actual:
                warn.append({'check': '子分类计数不符', 'cat': n, 'sub': s['name'],
                             'cats_json': s.get('count'), 'actual': actual})

    # 4 垃圾子分类 / 超长子分类
    for x in links:
        s = x.get('sub') or ''
        if s in JUNK_SUBS:
            warn.append({'check': '子分类为占位词', 'id': x['id'], 'name': x['name'], 'sub': s})
        elif len(re.findall(r'[\u4e00-\u9fa5]', s)) > 8:
            warn.append({'check': '子分类过长', 'id': x['id'], 'name': x['name'], 'sub': s})

    # 5 描述质量
    for x in links:
        d = (x.get('desc') or '').strip()
        if not d:
            crit.append({'check': '描述为空', 'id': x['id'], 'name': x['name']})
        elif MOJIBAKE.search(d):
            crit.append({'check': '描述乱码', 'id': x['id'], 'name': x['name'], 'desc': d[:40]})
        elif len(d) < 6:
            warn.append({'check': '描述过短', 'id': x['id'], 'name': x['name'], 'desc': d})
        elif MARKETING.search(d):
            crit.append({'check': '描述是平台营销模板', 'id': x['id'], 'name': x['name'], 'desc': d[:40]})

    # 6 图标
    icon_dir = os.path.join(ROOT, 'icons')
    for x in links:
        ic = x.get('icon')
        if not ic:
            warn.append({'check': '无图标字段', 'id': x['id'], 'name': x['name']})
        elif not os.path.exists(os.path.join(ROOT, ic)):
            crit.append({'check': '图标文件缺失', 'id': x['id'], 'name': x['name'], 'icon': ic})

    # 7 详情页存在性
    for x in links:
        rid = x['id']
        if not os.path.exists(os.path.join(ROOT, 's', rid + '.html')):
            warn.append({'check': '缺详情页', 'id': rid, 'name': x['name']})
        det = x.get('detail')
        if det and not os.path.exists(os.path.join(ROOT, det)):
            crit.append({'check': 'detail 指向缺失', 'id': rid, 'name': x['name'], 'detail': det})

    # 8 拼音索引
    for x in links:
        if not x.get('py') and re.search(r'[\u4e00-\u9fa5]', x['name']):
            warn.append({'check': '缺拼音索引', 'id': x['id'], 'name': x['name']})

    # 9 巡检异常（只报告，不判定质量）
    for x in links:
        h = health.get(x['id']) or {}
        r = h.get('result')
        if r in ('dead', 'server_error', 'other'):
            warn.append({'check': '巡检异常', 'id': x['id'], 'name': x['name'],
                         'result': r, 'http': h.get('http')})

    # 统计
    info.append({'check': '规模', 'links': len(links), 'cats': len(cats),
                 'health_at': health_at or '无',
                 'health_checked': len(health)})
    if health and len(health) != len(links):
        warn.append({'check': '巡检数据与条目数不一致（可能已过时）',
                     'health_checked': len(health), 'links': len(links)})
    dist = collections.Counter((health.get(x['id']) or {}).get('result', '无记录') for x in links)
    info.append({'check': '巡检分布', **dict(dist)})

    result = {'critical': crit, 'warn': warn, 'info': info}

    if '--json' in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f'资源 {len(links)} 条 / 分类 {len(cats)} 个 / 巡检 {health_at or "无记录"}')
        print()
        print(f'critical {len(crit)} 项')
        for it in crit[:40]:
            detail = ' '.join(str(v) for k, v in it.items() if k not in ('check',))
            print(f'  [{it["check"]}] {detail[:150]}')
        if len(crit) > 40:
            print(f'  ... 还有 {len(crit) - 40} 项')
        print()
        print(f'warn {len(warn)} 项')
        by = collections.Counter(w['check'] for w in warn)
        for k, v in by.most_common():
            print(f'  {k}: {v}')
        for it in [w for w in warn if w['check'] in ('子分类为占位词', '子分类过长', '描述过短')][:20]:
            print(f'    [{it["check"]}] {it.get("id")} {it.get("name")} {it.get("sub") or it.get("desc") or ""}')
        print()
        for it in info:
            print('·', json.dumps(it, ensure_ascii=False))

    if '--strict' in sys.argv and crit:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
