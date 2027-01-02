#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「中文马克思主义文库·PDF 文库」（文库镜像）的 PDF 直链补进 data/books.json。

来源：https://marxists.org.cn.incn.me/chinese/pdf/marxism-library.htm（14 个分类页，GBK 编码）

规则（2027-01-02 用户 A 方案：同名跳过；只写真实元信息，不编造简介）：
  - 逐页按文档顺序解析 <a href="*.pdf">，**连同上下文**：
      ① 链接文字若只是卷次（（一）（1）上册 第一 第2辑 第3号 【上】 Ⅰ 【第一、二卷】 …），
         向前回溯最近的文字 / 粗体 / <h4> / 上一个链接的书名作为书名
         （原页写法：`<h4>李大钊</h4><b>李大钊全集</b><a>（一）</a>、<a>（二）</a>`、
         `万里文选<a>（1）</a>、<a>（2）</a>`、`〔波兰〕科拉科夫斯基《马克思主义的主要流派》【<a>第一卷</a>】`），
         拼成「书名（第一卷）」而不是只留「（一）」；
      ② 作者取原页归类标题 <h4>（去掉「Ø 马库专栏」后缀；「文人」「其他」这类栏目不当作者）；
      ③ 简介只写可核对的事实：分类、原页归类、卷次、PDF 直链。
  - 同一 PDF 出现在两个分类页时只留一条（取标题信息更全的一条）
  - 与现有书库按「书名归一化」比对，同名一律跳过（多为与现有 HTML 卷同名的列宁全集 PDF）
  - 新增条目 id 用 m0001…；group 沿用「马克思恩格斯 / 列宁」，其余进新组「马库PDF文库」（tag=分类名）

用法：
  python3 tools/build_books_mia.py              # 写 data/books.json（重建全部 m* 条目，幂等）
  python3 tools/build_books_mia.py --dry        # 只打印统计与可疑样本
  python3 tools/build_books_mia.py --cache DIR  # 用本地已下载的分类页目录（离线调试）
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
    '列宁全集·2017增订版': ('列宁', '全集', '列宁'),
    '列宁全集·文字版': ('列宁', '全集', '列宁'),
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

# 原页分类在简介里的显示名（与原站目录一致）
CAT_DISPLAY = {
    '马克思恩格斯全集·中文1版': '马克思恩格斯全集（中文1版）',
    '马克思恩格斯全集·中文2版': '马克思恩格斯全集（中文2版）',
    '列宁全集·图像版': '列宁全集（图像版）',
    '列宁全集·文字版': '列宁全集（文字版）',
    '列宁全集·2017增订版': '列宁全集（2017 增订版）',
    '中国共产党人的著作': '中国共产党人的著作',
    '苏联和其他国家著作': '苏联和其他国家著作',
    '马克思主义基础·哲学': '马克思主义基础·哲学',
    '马克思主义基础·政治经济学': '马克思主义基础·政治经济学',
    '国际共产主义运动文献': '国际共产主义运动文献',
    '国际共运重大事件': '国际共运重大事件',
    '国际共运人物传记': '国际共运人物传记',
    '国际歌': '国际歌',
    '文艺作品': '文艺作品',
}

# 原页 <h1>-<h4> 里是「栏目 / 地区 / 系列」而不是作者的标题：不当 author 用
SECTION_HEAD = set('''
著 作|书 信|笔 记|亚洲|中国|日本|印度尼西亚|拉美|东欧马克思主义|国际共产主义人物传记|第一国际人物传记|第二国际人物传记
第三国际人物传记|第四国际人物传记|其他各国共产党人物传|中国共产党党史人物传|国际共产主义运动文献|中共党史|中共党史资料
中共中央文件选集（1921-1949）|中共中央文件选集（1949-1966）|建党以来重要文献选编|广东革命历史文件汇集（1921-1949）
《中国劳工运动史》|《新青年》（前称《青年杂志》）|《广东群报选辑》|托派少数派刊物《新旗》|统一战线|中国工农|革命与建国
改开年代|建国以来重要文献选编|民国资料|香港、台湾|朝鲜︱韩国|东南亚|越南|南亚|中东|马克思主编《新莱茵报》中译版
国际共产主义运动史文献史料选编|各国共产党反华言论（1965年出版）|欧洲|总论|德国|苏联共产党和苏联政府经济问题决议汇编
苏联历史档案选编|“20世纪俄罗斯档案文件集”丛书|英国|法国|意大利|西班牙|匈牙利|南斯拉夫|波兰|其他国家|北美|拉丁美洲|非洲
国际共运文献|知己知彼|国际歌|中文版歌词|视频下载|各国歌词|参考图书·左翼文化|参考文献|国际共产主义运动中的重大事件
共产党宣言的发表|巴黎公社|第一国际的创立|第二国际的创立|第三国际的创立|第四国际的创立|布尔什维克的创立|俄国十月革命
中国共产党的创立|中国社会主义革命|文化大革命|列宁全集（版本II-2017年增订版-图像版PDF）|列宁全集（中文第二版-文字版PDF）
列宁全集（中文第二版-图像版PDF）|文艺作品|高尔基作品|朝鲜／韩国|菲律宾|缅甸|土耳其|欧美|中东和非洲|马克思主义政治经济学
马克思主义作家|〔参考〕资产阶级经济学|新政治经济学|马克思主义哲学|唯物主义和自然辩证法|马克思︱恩格斯|费尔巴哈哲学著作
普列汉诺夫哲学著作|卢卡奇哲学著作|狄慈根哲学著作|拉布里奥拉|艾思奇哲学著作|其他著作|马克思恩格斯全集·Ⅱ版（文字版PDF）
马克思恩格斯全集·Ⅰ版（文字版PDF）|《马克思恩格斯文集》 10卷本PDF（2009年版）|《马克思恩格斯选集》 2012年第3版 PDF
马克思恩格斯其它著作|中国共产党人的著作|军事文选|其他|文人|苏联和其他国家著作|马克思主义文库专栏|欧洲古典人物
各国政治人物欧美|各国学者|心理学&精神分析学说|著名科学家与共产主义运动|各国左翼文人|居里︱居里夫人|史沫特莱文集|斯特朗
埃·斯诺|海伦·斯诺|苏联|反修防修|“新民主主义”变脸·私人资本蹦达无效，低头退场|列宁全集（版本II-2017年增订版-文字版PDF）
'''.replace('\n', '|').split('|'))
SECTION_HEAD = {x.strip() for x in SECTION_HEAD if x.strip()}

PLACEHOLDER_AUTHOR = {'', '文人', '其他', '其他著作', '军事文选', '马克思主义文库专栏'}

NUM = '零〇一二三四五六七八九十百两甲乙丙丁0-9０-９'
# 卷次：可选「第」+ 数字（可带 、,- 区间）+ 单位 + 括号/尾部补充（如 （第一分册）1898－1919）
PART_RE = re.compile(
    r'^[\s（(【\[]*(第?[%s]+(?:[、,，.．\-－~—][%s]+)*)\s*(分册|号|卷|册|部|集|辑|章|节|期|编|篇)?'
    r'\s*[）)】\]]*\s*(.*)$' % (NUM, NUM))
UD_UD = {'上': '上册', '中': '中册', '下': '下册'}
ROMA = {'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5', 'Ⅵ': '6'}
ROMAN_RE = re.compile(r'^[（(【\[]*([ⅠⅡⅢⅣⅤⅥ]+(?:[、][ⅠⅡⅢⅣⅤⅥ]+)*)[）)】\]]*$')

# 人工订正（按 PDF 相对路径）：原页上下文本身看不出版本的极少数
OVERRIDE = {
    'the_third_international/d3.pdf': '共产国际第二次代表大会文件（1920年7—8月）',
    'the_third_international/d4.pdf': '共产国际第三次代表大会文件（1921年6—7月）',
}


def norm(t):
    t = re.sub(r'\s+', '', str(t or '')).replace('《', '').replace('》', '')
    t = t.replace('（', '(').replace('）', ')')
    return re.sub(r'''[()\"'“”‘’!！?？:：,，。.、\-—_·【】\[\]]''', '', t).lower()


def fetch(page, cache=None):
    if cache:
        raw = open(os.path.join(cache, page), 'rb').read()
    else:
        req = urllib.request.Request(BASE + page, headers={'User-Agent': 'Mozilla/5.0'})
        raw = urllib.request.urlopen(req, timeout=60).read()
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return raw.decode('gb18030', errors='ignore')


def _txt(x):
    return re.sub(r'[\u3000\s]+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', x))).strip()


def _strip_label(label):
    s = re.sub(r'[\s\u3000]+', '', label or '').strip('、，,。.；;：:')
    return s


def parse_part(label):
    """若 link 文字只是卷次，返回 (数字串, 单位, 尾部补充)；否则 None。"""
    L = _strip_label(label)
    if not L or len(L) > 60:
        return None
    m = ROMAN_RE.match(L)
    if m:
        return (m.group(1), '卷', '')
    if re.fullmatch(r'[（(【\[]?[上中下]册?[）)】\]]?', L):
        c = L.strip('（()【】[]')
        return (c, '册', '')
    m = PART_RE.match(L)
    if not m:
        return None
    num, unit, rest = m.group(1), m.group(2) or '', m.group(3).strip()
    if num.startswith('第'):
        num = num[1:]
    if not num:
        return None
    if unit == '':                       # 纯数字：只接受 1~3 位的卷次（避免把年份当卷次）
        if rest or len(num) > 3:
            return None
        return (num, '', '')
    rest = rest.strip().strip('（）()').strip()
    if rest and (len(rest) > 30 or '。' in rest or 'http' in rest.lower()):
        return None
    return (num, unit, rest)


def canon_part(num, unit, rest):
    if unit == '册' and num in UD_UD:
        return UD_UD[num]
    if unit == '':
        unit = '卷'
    num = num.translate(str.maketrans('ⅠⅡⅢⅣⅤⅥ', '123456'))
    if num[0] in '甲乙丙丁':                 # 甲48卷 / 乙3卷：原页就这么写，不加「第」
        return '%s%s' % (num, unit)
    return '第%s%s' % (num, unit)


def clean_series(s):
    s = re.sub(r'[\s\u3000]+', ' ', s or '').strip()
    s = s.strip('、，,。.；;：:')
    for tail in ('（第', '(第', '（', '(', '【', '[', '：', ':', '—', '-'):
        if s.endswith(tail):
            s = s[:-len(tail)].rstrip()
    return s.strip()


def base_title(t):
    """去掉结尾的卷次括号，得到书名本体。"""
    return re.sub(r'\s*[（(【\[][^（()）【】\[\]]{1,12}[）)】\]]\s*$', '', (t or '').strip()).strip()


def bad_series(s):
    if not s or len(s) < 2 or len(s) > 70:
        return True
    if re.search(r'pdf|下载|点击|→|>>|返回|目录|链接', s, re.I):
        return True
    if parse_part(s):
        return True
    return False


SERIES_HINT = re.compile(r'选集|全集|文集|文选|文件|资料|汇集|汇编|选编|文献|丛刊|丛书|丛书|决议|刊物|报刊|期刊|学报|通[讯信]|年谱|词典|辞典|日记|笔记|书信|丛书|文稿|《|第[0-9一二三四五六七八九十]+[卷册辑期编]')


def looks_series(h):
    return bool(SERIES_HINT.search(h or ''))


def clean_head(h):
    h = re.sub(r'\s*Ø\s*.*$', '', h or '').strip()
    return h.strip('·、，,。.；;')


MAP_CUR = None


def scan(t):
    """按文档顺序扫描，产出 (href, label, title, author, is_part_flag)。"""
    toks = []
    # 注意：<(b|strong) 必须带边界，否则 <br> 会被当成 <b> 吞掉后面一大段
    for m in re.finditer(r'<a\s[^>]*?href=["\']?([^"\'\s>]+\.pdf)["\']?[^>]*>(.*?)</a>'
                         r'|<(h[1-4])(?:\s[^>]*)?>(.*?)</\3>'
                         r'|<(b|strong)(?:\s[^>]*)?>(.*?)</\5>'
                         r'|<(hr)\b[^>]*>'
                         r'|<[^>]+>|([^<]+)', t, re.S | re.I):
        if m.group(1):
            toks.append(('a', m.group(1), _txt(m.group(2))))
        elif m.group(4) is not None:
            toks.append(('h', None, _txt(m.group(4))))
        elif m.group(6) is not None:
            toks.append(('b', None, _txt(m.group(6))))
        elif m.group(7) is not None:
            toks.append(('hr', None, ''))
        elif m.group(8) is not None:
            toks.append(('t', None, html.unescape(m.group(8))))
    out = []
    head = ''
    btxt = ''
    last = ''
    prev_title = ''
    n = len(toks)
    for ti in range(n):
        typ, href, val = toks[ti]
        if typ == 'h':
            head, btxt, last = val, '', ''
            continue
        if typ == 'hr':          # 分隔线之后归类已换，别再沿用上一段的 <h4>
            head, btxt, last = '', '', ''
            continue
        if typ == 'b':
            btxt = val
            continue
        if typ == 't':
            if re.sub(r'[\s\u3000、，,。；;：:【】\[\]（）()]+', '', val):
                last = val
            continue
        label = re.sub(r'[\s\u3000]+', ' ', val).strip()
        label = re.sub(r'\.pdf$', '', label, flags=re.I).strip()
        pp = parse_part(label)
        title = label
        if pp:
            num, unit, rest = pp
            series = ''
            h2 = clean_head(head)
            cands = [clean_series(last), clean_series(btxt)]
            if h2 and h2 not in PLACEHOLDER_AUTHOR and not bad_series(h2) and looks_series(h2):
                cands.append(h2)
            cands.append(clean_series(base_title(prev_title)))
            for cand in cands:
                if not bad_series(cand):
                    series = cand
                    break
            if series:
                if rest:                     # 例：（第一分册）1898－1919 / 第1卷（第1-6号）
                    lab2 = re.sub(r'[【\[]', '（', label).replace('】', '）').replace(']', '）')
                    title = series + re.sub(r'\s+', '', lab2)
                else:
                    title = series + '（%s）' % canon_part(num, unit, rest)
        elif re.search(r'文字版|图像版|pdf下载|PDF下载', label) and prev_title:
            # 例：伯内特·博洛滕《西班牙内战：革命与反革命》三卷 → 【文字版pdf】
            title = base_title(prev_title) + '（' + _strip_label(label).strip('【】[]（）()') + '）'
        author = ''
        if MAP_CUR and MAP_CUR[2]:
            author = MAP_CUR[2]
        else:
            h2 = clean_head(head)
            if h2 and h2 not in PLACEHOLDER_AUTHOR and h2 not in SECTION_HEAD and not parse_part(h2):
                author = h2
        title = re.sub(r'\.pdf$', '', title, flags=re.I).strip()
        title = re.sub(r'[（(【\[]+$', '', title).strip()   # 原页笔误：江华司法文集（</a>领导讲话…）
        title = title.strip('、，,')
        while title.count('（') > title.count('）'):
            title = title + '）'
        while title.count('）') > title.count('（'):
            title = re.sub(r'）(?=[^（）]*$)', '', title, count=1)
        while title.count('》') > title.count('《'):
            title = re.sub(r'》(?=[^《》]*$)', '', title, count=1).rstrip()
        # 链接后面的括注（如 斯大林和中国革命</a>（竖版））追加到书名上
        if not pp and ti + 1 < n and toks[ti + 1][0] == 't':
            nxt = toks[ti + 1][2]
            m2 = re.match(r'^\s*[（(]([^（()）]{1,10})[）)]', nxt)
            if m2 and not re.match(r'^\s*[（(]?(同上|下载|文字版|图像版)', nxt):
                title = title + '（' + m2.group(1).strip() + '）'
                toks[ti + 1] = ('t', None, nxt[m2.end():])
        if title and not parse_part(title):
            prev_title = title
        out.append((href, label, title, author, bool(pp), clean_head(head)))
    return out


def crawl(cache=None):
    global MAP_CUR
    raw = []
    for page, cat in SUBS:
        t = fetch(page, cache)
        MAP_CUR = MAP[cat]
        for href, label, title, author, part, head in scan(t):
            u = urljoin(BASE + page, href)
            g, tag, au = MAP[cat]
            raw.append({'u': u, 't': title, 'label': label, 'page': page, 'cat': cat,
                        'g': g, 'tag': tag, 'a': author, 'head': head, 'part': part})
    best, order = {}, []
    for x in raw:
        if x['cat'] == '马克思恩格斯全集·中文2版' and not x['t'].startswith('马克思恩格斯全集'):
            t2 = re.sub(r'^《马恩全集》（文字版）\s*', '', x['t'])
            if re.match(r'^第[0-9一二三四五六七八九十]+卷', t2):
                t2 = '马克思恩格斯全集（中文第2版）' + t2
            x['t'] = t2
        rel = x['u'].split('/chinese/pdf/', 1)[-1]
        if rel in OVERRIDE:
            x['t'] = OVERRIDE[rel]
        k = x['u']
        if k not in best:
            best[k] = x
            order.append(k)
        else:
            old = best[k]
            if (len(x['t']), len(x['a'])) > (len(old['t']), len(old['a'])):
                best[k] = x
    return [best[k] for k in order]


def desc_of(x):
    """简介只写可核对的事实元信息。"""
    bits = ['中文马克思主义文库·PDF 文库「%s」' % CAT_DISPLAY.get(x['cat'], x['cat'])]
    if x['head']:
        bits.append('原页归类「%s」' % x['head'])
    if x['a'] and x['a'] != x['head']:
        bits.append('作者：%s' % x['a'])
    return '；'.join(bits) + '。PDF 直链，可直接在线打开或下载。'


def main():
    dry = '--dry' in sys.argv
    cache = None
    if '--cache' in sys.argv:
        cache = sys.argv[sys.argv.index('--cache') + 1]
    pdfs = crawl(cache)
    print('抓取去重 PDF 直链：%d 条' % len(pdfs))
    susp = [x for x in pdfs if parse_part(x['label']) and not re.search(r'（第.+）|（[上中下]册）', x['t'])]
    susp += [x for x in pdfs if (not parse_part(x['label'])) and
             (len(x['t']) <= 3 or x['t'].startswith(('（', '【', '(')))]
    print('可疑标题：%d' % len(susp))
    for x in susp[:40]:
        print('  ', repr(x['t']), '| 标签', repr(x['label']), '| 归类', repr(x['head']), '|',
              x['u'].split('/pdf/')[-1])
    p = os.path.join(ROOT, 'data', 'books.json')
    d = json.load(open(p, encoding='utf-8'))
    books = [b for b in d['books'] if not re.fullmatch(r'm\d+', str(b.get('id', '')))]
    have = {norm(x.get('title')) for x in books}
    # 同名判定：整名或去掉括注后的书名本体命中现有书库都算同名（「列宁全集 第6卷（1902年1月—8月）」算同名）
    skip = [x for x in pdfs if norm(x['t']) in have or norm(base_title(x['t'])) in have]
    add, seen = [], set()
    for x in pdfs:
        k = norm(x['t'])
        if k in have or norm(base_title(x['t'])) in have:
            continue
        kk = k + '|' + norm(x['a'] or x['head'])
        if kk in seen:
            continue
        seen.add(kk)
        add.append(x)
    print('同名跳过 %d，新增 %d' % (len(skip), len(add)))
    if dry:
        from collections import Counter
        print('作者填充', sum(1 for x in add if x['a']), '/', len(add))
        print('简介字数', Counter(len(desc_of(x)) // 10 * 10 for x in add).most_common(6))
        return
    for i, x in enumerate(add, start=1):
        books.append({'id': 'm%04d' % i, 'title': x['t'], 'author': x['a'], 'group': x['g'],
                      'tag': x['tag'], 'fmt': 'pdf', 'url': x['u'], 'desc': desc_of(x)})
    order = [g['name'] for g in d['groups']]
    if NEW_GROUP not in order:
        order.append(NEW_GROUP)
    cnt = {k: 0 for k in order}
    for b in books:
        k = b.get('group') if b.get('group') in cnt else ''
        cnt[k] = cnt.get(k, 0) + 1
    d['books'] = books
    d['groups'] = [{'name': k, 'count': cnt.get(k, 0)} for k in order]
    d['count'] = len(books)
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(p + '.tmp', p)
    print('books.json 现在 %d 本；分部：%s' % (len(books),
                                        ', '.join('%s %d' % (g['name'] or '(无)', g['count']) for g in d['groups'])))


if __name__ == '__main__':
    main()
