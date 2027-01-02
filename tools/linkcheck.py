#!/usr/bin/env python3
"""死链巡检（CI 版）：只把 404/410 两次确认的判为失效，其余归为拦截或环境异常。
运行环境为 GitHub Actions（海外出口），国内站可能因网络原因不可达，因此判定从严。
"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

# 统一用北京时间记录巡检时间：GitHub Actions runner 是 UTC（cron 0 20 * * * = 北京 04:00），
# 原先 checked_at / health-lite.at / 公告标题都按 UTC 记，比实际日期早一天。
os.environ['TZ'] = 'Asia/Shanghai'
try:
    time.tzset()
except Exception:
    pass

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.6 Mobile/15E148 Safari/604.1')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINKS = os.path.join(ROOT, 'data', 'links.json')
OUT = os.path.join(ROOT, 'data', 'health.json')


def hit(url, ua=UA, referer=None):
    h = {
        'User-Agent': ua,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Upgrade-Insecure-Requests': '1',
    }
    if referer:
        h['Referer'] = referer
    try:
        r = requests.get(url, headers=h, timeout=(8, 18), allow_redirects=True, stream=True)
        code = r.status_code
        r.close()
        return code
    except requests.exceptions.Timeout:
        return 'TIMEOUT'
    except Exception as e:
        return type(e).__name__


# 反爬与 CDN 挑战：站点活着，只是不欢迎脚本
BLOCK_CODES = {401, 403, 405, 406, 409, 418, 429, 444, 451, 503}


def again(url):
    """换手机 UA 并带上 Referer 再请求一次，用于排除瞬时故障与反爬。"""
    time.sleep(2)
    return hit(url, UA_M, 'https://www.baidu.com/')


def check(rec):
    url = rec['url']
    code = hit(url)
    if code == 'TIMEOUT':
        # 单次超时先换手机 UA 再试一次：慢站偶发超时很常见，不该直接归为环境不通
        time.sleep(2)
        code = hit(url, UA_M, 'https://www.baidu.com/')
    kind = 'ok'
    if isinstance(code, int):
        if 200 <= code < 400:
            kind = 'ok'
        elif code in BLOCK_CODES or 800 <= code < 900:
            kind = 'blocked'
        elif code in (404, 410):
            code2 = again(url)
            if isinstance(code2, str):
                # 复检没拿到响应（超时/连接异常）：无法确认它活着，不能判 ok
                kind = 'env'
            elif 200 <= code2 < 400:
                kind = 'ok'
            elif isinstance(code2, int) and (code2 in BLOCK_CODES or 800 <= code2 < 900):
                # 换手机 UA 后被拦（403/429/5xx 等）：多半是反爬，不是死链
                kind = 'blocked'
            elif isinstance(code2, int) and 500 <= code2 < 600:
                kind = 'server_error'
            else:
                kind = 'dead'
        else:
            # 5xx 与其它状态码再确认一次：巡检时偶发的 520/521 很常见
            code2 = again(url)
            if isinstance(code2, int) and 200 <= code2 < 400:
                kind = 'ok'
                code = '{}->{}'.format(code, code2)
            elif isinstance(code2, int) and 500 <= code2 < 600:
                kind = 'server_error'
            elif 500 <= code < 600:
                kind = 'server_error'
            else:
                kind = 'other'
    else:
        kind = 'env'
    # 主地址不通时试镜像 / 备用入口：任一镜像可达即算可用（记 ok，http 保留主地址状态）
    if kind != 'ok' and rec.get('alt'):
        for a in rec['alt']:
            au = (a or {}).get('url')
            if not au:
                continue
            ac = hit(au)
            if isinstance(ac, int) and 200 <= ac < 400:
                kind = 'ok'
                code = '%s->mirror %s' % (code, ac)
                break
    return {'id': rec['id'], 'name': rec['name'], 'url': url, 'result': kind, 'http': code}


ANN = os.path.join(ROOT, 'data', 'announcements.json')


def sync_status(links, res):
    """把巡检结论写回 links.json 的 status 字段：确认失效 → dead，其余回落 ok。"""
    rmap = {x['id']: x.get('result') for x in res}
    changed = 0
    for x in links:
        st = 'dead' if rmap.get(x['id']) == 'dead' else 'ok'
        if x.get('status') != st:
            x['status'] = st
            changed += 1
    return changed


def write_announcements(report, links):
    """把本次巡检结果整理成一条公告，写入 data/announcements.json。

    巡检公告只保留最新一条（历史数据看 health-lite.json / links.json 的 status），
    其它人工公告照常保留。

    文件格式与 App 的公告接口信封一致：{"success":true,"data":{...list:[...]}}，
    软件直接拉取即可当公告显示，不需要另做接口。
    """
    day = (report.get('checked_at') or time.strftime('%Y-%m-%d'))[:10]
    items = report.get('items') or []
    s = report.get('summary') or {}
    bad = [x for x in items if x.get('result') in ('server_error', 'other', 'dead')]
    name = {x['id']: x.get('name') or x['id'] for x in links}

    lines = [
        f"本次巡检共 {report.get('checked', len(items))} 条，"
        f"正常 {s.get('ok', 0)} 条，环境不通 {s.get('env', 0)} 条，"
        f"被目标站拦截 {s.get('blocked', 0)} 条，服务器报错 {s.get('server_error', 0)} 条，"
        f"状态不明 {s.get('other', 0)} 条。",
        "",
    ]
    if bad:
        lines.append("需要留意的条目：")
        for x in bad[:40]:
            lines.append(f"- {name.get(x['id'], x.get('name') or x['id'])}  HTTP {x.get('http')}  {x.get('url')}")
        lines.append("")
        lines.append("以上为境外机器巡检结果，未连通不等于国内打不开，可先试备用入口。")
    else:
        lines.append("本次没有需要留意的条目。")

    ann = {
        'id': f'check-{day}',
        'title': f'巡检结果 {day}：{len(bad)} 条待留意' if bad else f'巡检结果 {day}：全部正常',
        'summary': lines[0],
        'content': '\n'.join(lines),
        'coverImage': None,
        'images': [],
        'publishAt': (report.get('checked_at') or '').replace(' ', 'T') + '+08:00' if report.get('checked_at') else None,
        'author': '学通导航',
        'viewCount': 0,
        'publisher': {'name': '学通导航', 'avatarUrl': None},
        'isPinned': False,
        'pinnedAt': None,
        'pinExpireAt': None,
        'sortOrder': 0,
        'createdAt': (report.get('checked_at') or time.strftime('%Y-%m-%d %H:%M:%S')),
        'updatedAt': (report.get('checked_at') or time.strftime('%Y-%m-%d %H:%M:%S')),
    }

    old = []
    if os.path.exists(ANN):
        try:
            old = (json.load(open(ANN, encoding='utf-8')).get('data') or {}).get('list') or []
        except Exception:
            old = []
    # 只保留最新一条巡检公告：旧的 check-* 全部丢掉，人工公告不动
    lst = [x for x in old if not str(x.get('id', '')).startswith('check-')]
    lst.insert(0, ann)
    lst = lst[:30]
    payload = {
        'success': True,
        'data': {
            'total': len(lst), 'page': 1, 'pageSize': 100,
            'totalPages': 1, 'hasMore': False, 'list': lst,
        },
    }
    json.dump(payload, open(ANN, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'已写入巡检公告 {ann["id"]}（共 {len(lst)} 条历史）')


def main():
    d = json.load(open(LINKS, encoding='utf-8'))
    links = d['links']
    limit = int((os.environ.get('LIMIT') or '0').strip() or '0')
    todo = links[:limit] if limit else links
    print(f'巡检 {len(todo)} 条', flush=True)

    res = []
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut = {ex.submit(check, x): x for x in todo}
        n = 0
        for f in as_completed(fut):
            res.append(f.result())
            n += 1
            if n % 200 == 0:
                print(f'  {n}/{len(todo)}', flush=True)

    from collections import Counter
    c = Counter(r['result'] for r in res)
    dead = [r for r in res if r['result'] == 'dead']

    report = {
        'checked_at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'env': 'github-actions-overseas',
        'checked': len(res),
        'summary': dict(c),
        'dead': dead,
        'items': res,
    }
    json.dump(report, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    if limit:
        # 只抽查前 N 条（workflow_dispatch 的 limit 输入）时不能覆盖全量结果，
        # 否则其余几千条在 health-lite 里会变成「暂无记录」
        print('limit 模式：跳过写 health-lite.json / 公告 / links.json 的 status')
    else:
        # 同时输出轻量版，供详情页前端动态读取巡检状态（无需每天重生成页面）
        lite = {'at': (report.get('checked_at') or '')[:10],
                'r': {x['id']: x['result'] for x in report.get('items', []) if x.get('result')}}
        json.dump(lite, open(os.path.join(ROOT, 'data', 'health-lite.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, separators=(',', ':'))

        # 追加到巡检历史（最近 14 天，只记非 ok 的结果），详情页据此显示「近 N 天 X/N 正常」
        try:
            hp = os.path.join(ROOT, 'data', 'health-history.json')
            hist = json.load(open(hp, encoding='utf-8')) if os.path.exists(hp) else {}
            days = [x for x in hist.get('days', []) if x.get('at') != lite['at']]
            days.append({'at': lite['at'], 'n': len(lite['r']),
                         'bad': {k: v for k, v in lite['r'].items() if v != 'ok'}})
            days.sort(key=lambda x: x.get('at', ''))
            hist = {'note': '最近 14 天巡检历史：每天只记非 ok 的结果（id 不在 bad 里即视为 ok）；由 tools/linkcheck.py 每日追加',
                    'days': days[-14:]}
            json.dump(hist, open(hp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
            # 按近 7 天历史算「硬故障」天数，写 data/health-score.json（前端/重建据此给条目排序加权）
            win = days[-7:]
            hard = {}
            for dd in win:
                for k, v in (dd.get('bad') or {}).items():
                    if v in ('env', 'server_error', 'other', 'dead'):
                        hard[k] = hard.get(k, 0) + 1
            hs = {'at': lite['at'], 'window': len(win), 'dates': [x['at'] for x in win],
                  'note': '近 N 天「硬故障」天数：env（环境不通）/ server_error / other / dead；blocked（被目标站拦截，多为反爬，国内通常可访问）不计。排序加权：0 天 → +4，1 天 → 0，≥2 天 → −10。',
                  'hard': hard}
            json.dump(hs, open(os.path.join(ROOT, 'data', 'health-score.json'), 'w', encoding='utf-8'),
                      ensure_ascii=False, separators=(',', ':'))
        except Exception as e:
            print('写巡检历史 / 稳度分失败：', e)

        write_announcements(report, links)

        # 把「确认失效」写回 links.json 的 status（此前从不写，dead 条目 status 永远是 ok）
        n_chg = sync_status(links, res)
        if n_chg:
            d['count'] = len(links)
            # 状态变了也算数据更新：updated 推到巡检日，sitemap/feed/about 的「最近更新」才跟着走
            d['updated'] = lite['at']
            json.dump(d, open(LINKS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print(f'已把巡检状态写回 links.json（{n_chg} 条变更）')
            # 注意顺序：c/*.html 分类页、index.html 静态段、feed.xml 都依赖 status（dead 沉底 + 已失效角标），
            # 只重建 home.json 会让 workflow 下一步的 rebuild_static.py --check 失败 → 当天全部不提交（死锁）。
            # 所以这里把 rebuild_static.py 整个跑一遍，再重算版本串。
            try:
                _td = os.path.dirname(os.path.abspath(__file__))
                import subprocess
                subprocess.run([sys.executable, os.path.join(_td, 'rebuild_static.py')])
                subprocess.run([sys.executable, os.path.join(_td, 'gen_version.py')])
            except Exception as e:
                print('同步重建（rebuild_static / gen_version）失败：', e)

    print('\n分布:', dict(c))
    print(f'确认失效 {len(dead)} 条')
    for r in dead[:30]:
        print(f"  {r['name'][:24]:26s} {r['http']}  {r['url'][:60]}")

    # 输出给后续步骤
    env_file = os.environ.get('GITHUB_ENV')
    if env_file:
        with open(env_file, 'a', encoding='utf-8') as f:
            f.write(f'DEAD_COUNT={len(dead)}\n')
    body = '\n'.join(f"- {r['name']} ({r['http']}) {r['url']}" for r in dead[:50])
    if env_file and dead:
        with open(env_file, 'a', encoding='utf-8') as f:
            f.write('DEAD_LIST<<EOF\n' + body + '\nEOF\n')


if __name__ == '__main__':
    main()
