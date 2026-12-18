#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""浏览器冒烟测试：首页渲染、搜索、详情页、收藏、主题切换。

用法：
    python3 -m http.server 8979 &
    python3 tools/smoke_test.py http://127.0.0.1:8979

CI 里由 .github/workflows/smoke.yml 调用。失败会以非零退出码结束，并打印失败项。
"""
import json
import sys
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
        check('书库渲染 %d 条' % want, nb == want, '实际 %d' % nb)
        page.fill('#q', '白洋淀')
        time.sleep(0.5)
        check('书库搜简介独有词命中 1 条', page.locator('.bitem').count() == 1,
              '实际 %d' % page.locator('.bitem').count())
        check('书库命中显示高亮片段', page.locator('.bhit mark').count() >= 1)

        browser.close()

    print()
    if fails:
        print('失败 %d 项：%s' % (len(fails), '、'.join(fails)))
        return 1
    print('全部通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
