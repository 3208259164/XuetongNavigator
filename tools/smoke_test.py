#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""浏览器冒烟测试：首页渲染、搜索、详情页、收藏、主题切换。

用法：
    python3 -m http.server 8979 &
    python3 tools/smoke_test.py http://127.0.0.1:8979

CI 里由 .github/workflows/smoke.yml 调用。失败会以非零退出码结束，并打印失败项。
"""
import json
import os
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8979'
fails = []


def check(name, cond, extra=''):
    if cond:
        print('PASS  %s' % name)
    else:
        print('FAIL  %s %s' % (name, extra))
        fails.append(name)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 390, 'height': 780}, is_mobile=True)
        page = ctx.new_page()

        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        reqs = []
        page.on('request', lambda r: reqs.append(r.url))

        # 1. 首页渲染
        page.goto(BASE + '/index.html', wait_until='networkidle')
        page.wait_for_selector('.card', timeout=15000)
        time.sleep(0.6)
        n = page.locator('.card').count()
        check('首页卡片渲染', n > 20, '实际 %d' % n)
        check('首页无脚本异常', not errs, str(errs[:2]))
        # 首屏只取 data/home.json（每类前 8 条预览）；全量 links.json 留到搜索/分类时按需加载
        check('首屏不加载 links.json', not any('links.json' in u for u in reqs), str(reqs)[:200])
        check('首屏使用 home.json', any('home.json' in u for u in reqs))
        # 卡片标题必须走省略号而不是溢出（.nm 是行内 span 时 text-overflow 不生效，会撑破卡片边框）
        ov = page.evaluate("""(function(){var n=0;document.querySelectorAll('.card .nm').forEach(function(e){var m=e.closest('.meta');if(!m)return;if(e.getBoundingClientRect().right>m.getBoundingClientRect().right+1)n++;});return n;})()""")
        check('卡片标题不溢出（省略号生效）', ov == 0, '溢出 %d 张' % ov)
        labs = page.evaluate("""(function(){var s={},n=0;document.querySelectorAll('.card .star').forEach(function(e){var a=e.getAttribute('aria-label')||'';if(a && a!=='收藏')s[a]=1;n++;});return [Object.keys(s).length,n];})()""")
        check('收藏按钮 aria-label 带站点名', labs[1] > 20 and labs[0] == labs[1], '带名 %d / 共 %d' % (labs[0], labs[1]))

        # 2. 搜索
        page.fill('#q', '密码')
        # 搜索时才懒加载 links.json：等它取完并重新渲染
        try:
            page.wait_for_function("performance.getEntriesByType('resource').some(function(e){return e.name.indexOf('links.json')>-1})", timeout=15000)
            page.wait_for_function("document.querySelectorAll('#grid .card').length > 0", timeout=15000)
        except Exception as e:
            print('  等待 links.json 超时：%s' % str(e)[:120])
        time.sleep(0.3)
        n2 = page.locator('.card').count()
        check('搜索有结果', 0 < n2 < n, '搜索后 %d 张' % n2)
        # 3. 点卡片能跳转（搜索结果可能落到专题页，这里只验证发生了导航）
        url0 = page.url
        page.locator('.card').first.click()
        page.wait_for_load_state('networkidle')
        check('点卡片可跳转', page.url != url0, page.url)

        # 4. 资源详情页结构（直接访问，避免搜索结果落到专题页导致选择器对不上）
        page.goto(BASE + '/s/l0880.html', wait_until='networkidle')
        title = page.title()
        check('详情页标题正确', '学通资源导航' in title and len(title) > 10, title)
        check('详情页有返回入口', page.locator('.back').count() == 1)
        check('详情页有收藏按钮', page.locator('#favBtn').count() == 1)
        check('详情页有编辑按钮', page.locator('#editBtn').count() == 1)
        page.click('#editBtn')
        try:
            page.wait_for_selector('#edSave', timeout=5000)
        except Exception:
            pass
        page.fill('#edName', '编辑测试')
        page.click('#edSave')
        time.sleep(0.3)
        ed = page.evaluate("localStorage.getItem('nav_edits_v1') || ''")
        check('详情页编辑写入本地', '编辑测试' in ed, ed[:80])
        page.evaluate("localStorage.removeItem('nav_edits_v1')")

        # 5. 收藏
        page.click('#favBtn')
        time.sleep(0.3)
        fav = page.evaluate("localStorage.getItem('nav_fav_v1')")
        check('收藏写入本地', bool(fav) and fav != '[]', str(fav)[:60])

        # 5. 主题切换
        page.goto(BASE + '/index.html', wait_until='networkidle')
        page.wait_for_selector('.card', timeout=15000)
        t0 = page.evaluate("document.documentElement.getAttribute('data-theme')")
        # 两个主题按钮分别只在移动端/桌面端可见，用 JS 点到可见的那个，不受可见性限制
        page.evaluate("(document.querySelector('#themeBtn2')||document.querySelector('#themeBtn')).click()")
        time.sleep(0.4)
        t1 = page.evaluate("document.documentElement.getAttribute('data-theme')")
        check('主题可切换', t0 != t1, '%s -> %s' % (t0, t1))

        # 6. 分类页懒渲染样式已生效
        resp = page.goto(BASE + '/c/zaixiangongju.html', wait_until='domcontentloaded')
        css = page.content()
        check('分类页 content-visibility 生效', 'content-visibility:auto' in css)

        # 7. 书库页：简介进入搜索并高亮
        page.goto(BASE + '/books.html', wait_until='networkidle')
        page.wait_for_selector('.bitem', timeout=15000)
        nb = page.locator('.bitem').count()
        try:
            want = json.load(urllib.request.urlopen(BASE + '/data/books.json'))['count']
        except Exception:
            want = nb
        check('书库首屏分批渲染 80 条', nb == 80, '实际 %d' % nb)
        # 一张页面一次渲染 2576 行会卡：现在是先渲染 80 行，点「加载更多」或滚到底追加下一批
        guard = 0
        while page.locator('#bmore').is_visible() and guard < 100:
            page.evaluate("document.querySelector('#bmore').click()")
            guard += 1
        nb2 = page.locator('.bitem').count()
        check('书库加载全部 %d 条' % want, nb2 == want, '实际 %d（加载更多点了 %d 次）' % (nb2, guard))
        page.fill('#q', '白洋淀')
        time.sleep(0.5)
        check('书库搜简介独有词命中 1 条', page.locator('.bitem').count() == 1,
              '实际 %d' % page.locator('.bitem').count())
        check('书库命中显示高亮片段', page.locator('.bhit mark').count() >= 1)


        # 8. 404 / offline / manifest / robots
        page.goto(BASE + '/404.html', wait_until='domcontentloaded')
        check('404 页链接到站点根', '/XuetongNavigator/' in page.content())
        try:
            st = urllib.request.urlopen(BASE + '/offline.html').status
        except Exception:
            st = 0
        check('offline.html 可访问', st == 200, str(st))
        try:
            mf = json.load(urllib.request.urlopen(BASE + '/manifest.webmanifest'))
        except Exception:
            mf = {}
        check('manifest 有 name 与 icons', bool(mf.get('name')) and bool(mf.get('icons')))
        rb = urllib.request.urlopen(BASE + '/robots.txt').read().decode('utf-8', 'ignore')
        check('robots.txt Disallow 带站点前缀', 'Disallow: /XuetongNavigator/' in rb)

        # 9. 详情页 health-lite 按天取（防缓存粘住旧巡检结果）
        p2 = ctx.new_page()
        p2.goto(BASE + '/s/l0880.html', wait_until='networkidle')
        hl = p2.evaluate("performance.getEntriesByType('resource').map(function(e){return e.name})"
                         ".filter(function(n){return n.indexOf('health-lite.json')>-1})")
        check('详情页 health-lite 带日戳 ?d=', any('?d=' in u for u in hl), str(hl)[:150])

        # 10. 我的收藏页：导出/导入按钮；导入时过滤库中不存在的 id（幽灵收藏回归）
        p2.goto(BASE + '/index.html#fav', wait_until='networkidle')
        try:
            p2.wait_for_selector('#exportBtn', timeout=15000)
        except Exception:
            pass
        check('收藏页有导出/导入按钮',
              p2.locator('#exportBtn').count() == 1 and p2.locator('#importBtn').count() == 1)
        p2.click('#exportBtn')
        try:
            p2.wait_for_selector('.fav-fmt', timeout=5000)
        except Exception:
            pass
        check('导出弹层有 7 种格式', p2.locator('.fav-fmt').count() == 7)
        p2.click('#favModal [data-modal-close]')
        p2.evaluate("localStorage.removeItem('nav_fav_v1')")
        tf = os.path.join(tempfile.gettempdir(), 'nav_fav_import.json')
        open(tf, 'w', encoding='utf-8').write(json.dumps({'ids': ['l0001', 'ghost_fake_id_999']}))
        p2.set_input_files('#importFile', tf)
        try:
            p2.wait_for_selector('#favImportGo', timeout=5000)
        except Exception:
            pass
        check('导入先出预览', p2.locator('#favImportGo').count() == 1)
        p2.click('#favImportGo')
        time.sleep(0.8)
        fv = p2.evaluate("localStorage.getItem('nav_fav_v1') || ''")
        check('导入收藏生效', 'l0001' in fv, fv[:80])
        check('导入收藏过滤不存在的 id', 'ghost_fake_id_999' not in fv, fv[:80])
        # 10b. 自定义链接：手动添加一条站外链接
        check('收藏页有添加链接按钮', p2.locator('#addFavBtn').count() == 1)
        p2.click('#addFavBtn')
        try:
            p2.wait_for_selector('#cfGo', timeout=5000)
        except Exception:
            pass
        p2.fill('#cfTitle', '测试链接')
        p2.fill('#cfUrl', 'example.org')
        p2.click('#cfGo')
        time.sleep(0.8)
        fc = p2.evaluate("localStorage.getItem('nav_fav_custom_v1') || ''")
        check('自定义链接写入本地', 'example.org' in fc, fc[:80])
        check('自定义链接进了收藏列表', p2.locator('.card[data-id^="u_"]').count() >= 1)

        # 11. Service Worker 注册
        try:
            swok = page.evaluate("navigator.serviceWorker.ready.then(function(r){"
                                 "return !!(r && (r.active || r.installing || r.waiting))})")
        except Exception:
            swok = False
        check('Service Worker 已注册', bool(swok))

        browser.close()

    print()
    if fails:
        print('失败 %d 项：%s' % (len(fails), '、'.join(fails)))
        return 1
    print('全部通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
