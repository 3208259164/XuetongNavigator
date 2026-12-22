/* 资源导航 前端逻辑 */
(function () {
  'use strict';

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var FAV_KEY = 'nav_fav_v1';
  var THEME_KEY = 'nav_theme_v1';
  var BATCH = 60;

  var state = { cat: 'all', sub: '', q: '', view: 'all', shown: 0, tags: [], okOnly: false };
  var DATA = [];
  var CATS = [];
  var HEALTH = null;
  var TOPICS = [];
  var HOME = null;     // data/home.json：首屏预览（每类前 8 条 + 标签计数 + 总数）
  var TOTAL = 0;       // 全站条数
  var FULL = false;    // DATA 是否已切到全量（links.json）
  var FULLQ = null;    // 全量加载中排队的回调
  var lastFocus = null;
  var favs = new Set();
  var list = [];
  var io = null;

  /* ---------- 主题 ---------- */
  function applyTheme(t) {
    document.documentElement.setAttribute('data-theme', t);
    var meta = document.querySelector('meta[name=theme-color]');
    if (meta) meta.setAttribute('content', t === 'dark' ? '#0e1116' : '#f6f7f9');
    try { localStorage.setItem(THEME_KEY, t); } catch (e) {}
  }
  function initTheme() {
    var t = null;
    try { t = localStorage.getItem(THEME_KEY); } catch (e) {}
    if (!t) t = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    applyTheme(t);
  }
  function toggleTheme() {
    var cur = document.documentElement.getAttribute('data-theme');
    applyTheme(cur === 'dark' ? 'light' : 'dark');
  }

  /* ---------- 收藏 ---------- */
  function loadFav() {
    try { favs = new Set(JSON.parse(localStorage.getItem(FAV_KEY) || '[]')); } catch (e) { favs = new Set(); }
    $('#favCount').textContent = favs.size;
  }
  function saveFav() {
    try { localStorage.setItem(FAV_KEY, JSON.stringify(Array.from(favs))); } catch (e) {}
    $('#favCount').textContent = favs.size;
  }
  /* ---------- 收藏导出 / 导入（换设备不丢） ---------- */
  function exportFav() {
    var payload = { v: 1, app: 'xuetong-nav', exported: new Date().toISOString(), ids: Array.from(favs) };
    var blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = '学通收藏-' + new Date().toISOString().slice(0, 10) + '.json';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 800);
  }

  function importFav(file) {
    var fr = new FileReader();
    fr.onload = function () {
      var raw;
      try { raw = JSON.parse(fr.result); } catch (e) { alert('导入失败：不是有效的 JSON 文件'); return; }
      var ids = Array.isArray(raw) ? raw : (raw && raw.ids) || [];
      function apply() {
        var valid = new Set(DATA.map(function (x) { return x.id; }));
        var add = 0, skip = 0;
        ids.forEach(function (id) {
          if (!valid.has(id)) { skip++; return; }
          if (favs.has(id)) return;
          favs.add(id); add++;
        });
        saveFav();
        render(true);
        alert('导入完成：新增 ' + add + ' 条' + (skip ? '，' + skip + ' 条已不在库中' : '') + '，当前共 ' + favs.size + ' 条收藏');
      }
      // 首屏只有预览数据（FULL=false），先拉全量再按 id 校验，避免把不存在的 id 收成「幽灵收藏」
      if (FULL) apply(); else ensureFull(apply);
    };
    fr.readAsText(file);
  }

  function toggleFav(id, el) {
    if (favs.has(id)) favs.delete(id); else favs.add(id);
    saveFav();
    if (el) el.classList.toggle('on', favs.has(id));
    if (state.view === 'fav') { state.shown = 0; render(true); }
  }

  /* ---------- 侧栏 ---------- */
  var CAT_ICON = {
    '推荐': '★', '马列经典': '◆', '图书馆与文献': '▤', '安全与开源': '◈',
    '在线工具': '⚙', '素材设计': '◇', '影视': '▶', '学习资料': '✎',
    '音乐音频': '♪', '网盘资源': '▣', '游戏': '◆',
    '软件应用': '⬒', '动漫漫画': '✦', '资源搜索': '⌕', '社区资讯': '☰', '其他': '·',
    'AI 工具': '❖', '学术科研': '▦', '古籍文史': '❦', '编程开发': '⌨', '浏览器扩展': '⧉', '系统与镜像': '⬢', '地球与宇宙': '❂'
  };

  function renderCats() {
    var wrap = $('#catList');
    var html = '<button class="cat-item' + (state.view === 'all' && state.cat === 'all' ? ' on' : '') + '" data-cat="all" type="button">' +
      '<span class="ci">⌂</span><span class="cn">全部收录</span><span class="cc">' + (FULL ? DATA.length : TOTAL) + '</span></button>';
    CATS.forEach(function (c) {
      if (!c.count) return;
      html += '<button class="cat-item' + (state.view === 'all' && state.cat === c.name ? ' on' : '') + '" data-cat="' + esc(c.name) + '" type="button">' +
        '<span class="ci">' + (CAT_ICON[c.name] || '·') + '</span>' +
        '<span class="cn">' + esc(c.name) + '</span>' +
        '<span class="cc">' + c.count + '</span></button>';
    });
    wrap.innerHTML = html;
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m];
    });
  }

  /* ---------- 详情浮层 ---------- */
  var IDMAP = null;
  function byId(id) {
    if (!IDMAP || IDMAP.size !== DATA.length) {
      IDMAP = new Map();
      DATA.forEach(function (it) { IDMAP.set(it.id, it); });
    }
    return IDMAP.get(id) || null;
  }

  function openSheet(id) {
    var it = byId(id);
    if (!it) return;
    var initial = (it.name || '?').trim().charAt(0).toUpperCase();
    var hue = 0;
    for (var k = 0; k < it.name.length; k++) hue = (hue * 31 + it.name.charCodeAt(k)) % 360;
    var ico = it.icon
      ? '<img src="' + esc(it.icon) + '" alt="" onerror="this.parentNode.textContent=\'' + esc(initial) + '\'">'
      : '<span style="color:hsl(' + hue + ',62%,52%)">' + esc(initial) + '</span>';
    var rel = DATA.filter(function (x) { return x.cat === it.cat && x.id !== it.id; }).slice(0, 4);
    var relHTML = rel.map(function (x) {
      return '<a class="rel-item" href="s/' + x.id + '.html" data-id="' + x.id + '">' +
        '<span class="rel-n">' + esc(x.name) + '</span></a>';
    }).join('');

    var el = $('#sheet');
    el.innerHTML =
      '<div class="sheet-in">' +
      '<div class="sheet-head">' +
      '<span class="ico-box lg">' + ico + '</span>' +
      '<div class="sheet-title"><h3>' + esc(it.name) + '</h3>' +
      '<div class="sheet-sub">' + esc(it.cat) + (it.sub ? ' · ' + esc(it.sub) : '') + '</div></div>' +
      '<button class="sheet-x" type="button" aria-label="关闭">&#10005;</button>' +
      '</div>' +
      '<p class="sheet-desc">' + esc(it.desc || '暂无描述') + '</p>' +
      '<div class="sheet-tags">' +
      '<span class="pill">' + esc(it.cat) + '</span>' +
      (it.sub ? '<span class="pill">' + esc(it.sub) + '</span>' : '') +
      (it.risk || []).map(function (r) { return '<span class="pill warn">' + esc(r) + '</span>'; }).join('') +
      '</div>' +
      '<a class="sheet-cta" href="' + esc(it.url) + '" target="_blank" rel="noopener nofollow">访问网站 &#8599;</a>' +
      '<div class="sheet-actions">' +
      '<button class="sheet-fav' + (favs.has(it.id) ? ' on' : '') + '" data-fav="' + it.id + '" type="button">' +
      (favs.has(it.id) ? '★ 已收藏' : '☆ 收藏') + '</button>' +
      '<a class="sheet-detail" href="s/' + it.id + '.html">完整页面</a>' +
      '</div>' +
      (relHTML ? '<div class="sheet-rel"><div class="sheet-rel-t">同类站点</div><div class="rel-list">' + relHTML + '</div></div>' : '') +
      '</div>';
    var wasOpen = el.classList.contains('on');
    el.classList.add('on');
    document.body.style.overflow = 'hidden';
    // 只在从关闭态变为打开态时记：浮层里点「同类站点」会再次进来，
    // 若每次都覆盖，就会记住即将被 innerHTML 清掉的节点，关闭时无处可还
    if (!wasOpen) lastFocus = document.activeElement;
    var x = el.querySelector('.sheet-x');
    if (x) x.focus();
  }

  function closeSheet() {
    var el = $('#sheet');
    if (!el.classList.contains('on')) return;
    el.classList.remove('on');
    el.innerHTML = '';
    document.body.style.overflow = '';
    if (lastFocus && lastFocus.focus) { try { lastFocus.focus(); } catch (e) {} }
    lastFocus = null;
  }

  /* ---------- 取数 ---------- */


  function matchTags(it) {
    if (!state.tags.length) return true;
    var t = it.tags || [];
    return state.tags.every(function (x) { return t.indexOf(x) > -1; });
  }

  // 同义词组：组内任意词可互相命中
  var SYN_GROUPS = [
    ['网盘', '云盘', '磁盘', '夸克', '阿里云盘', '百度网盘', '迅雷'],
    ['电影', '影视', '影院', '追剧', '电视剧', '看片'],
    ['书籍', '电子书', '图书', '读书', '阅读', '书库'],
    ['工具', '软件', '工具箱', '在线工具', '应用'],
    ['AI', '人工智能', '大模型', 'GPT', '智能'],
    ['音乐', '歌曲', '听歌', '无损', '音频'],
    ['动漫', '番剧', '二次元', '漫画', '追番'],
    ['图片', '壁纸', '图库', '素材', '图标'],
    ['教程', '学习', '课程', '文档', '公开课'],
    ['搜索', '磁力', '引擎', '索引', '聚合'],
    ['游戏', '单机', '手游', '小游戏'],
    ['开源', 'github', 'gitee', '代码', '社区'],
    ['学术', '论文', '期刊', '文献', '科研'],
    ['翻译', '词典', '外语', '语言']
  ];

  function expandTerms(q) {
    var out = [q];
    // 单字符不做同义扩展：否则输入 a / i 会命中组内词 "ai"，把结果全变成 AI 工具
    if (q.length < 2) return out;
    for (var i = 0; i < SYN_GROUPS.length; i++) {
      var g = SYN_GROUPS[i];
      var hit = g.some(function (w) {
        var lw = w.toLowerCase();
        return lw === q || q.indexOf(lw) > -1 || lw.indexOf(q) > -1;
      });
      if (hit) {
        out = out.concat(g.map(function (w) { return w.toLowerCase(); }));
      }
    }
    return out.filter(function (v, i, a) { return a.indexOf(v) === i; });
  }

  /* ---------- 正文检索（详情页段落，首次搜索时懒加载） ---------- */
  var BODIES = null, _bodyLoading = false;
  function ensureBodies() {
    if (BODIES || _bodyLoading) return;
    _bodyLoading = true;
    fetch('data/bodies.json?v=' + DATA_VER, { cache: 'default' })
      .then(function (r) { return r.json(); })
      .then(function (m) { BODIES = m; _bodyLoading = false; if (state.q) render(true); })
      .catch(function () { BODIES = {}; _bodyLoading = false; });
  }
  function bodyHit(it, q) {
    if (!BODIES || !q) return '';
    var ps = BODIES[it.id];
    if (!ps) return '';
    for (var i = 0; i < ps.length; i++) {
      var p = ps[i], k = p.toLowerCase().indexOf(q);
      if (k > -1) {
        var a = Math.max(0, k - 24), b = Math.min(p.length, k + q.length + 36);
        return (a > 0 ? '\u2026' : '') + p.slice(a, b) + (b < p.length ? '\u2026' : '');
      }
    }
    return '';
  }
  function hlText(s, q) {
    if (!q) return esc(s);
    try {
      var re = new RegExp('(' + q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi');
      // 在原文上切分、逐段转义：先把整段 esc 再替换，正则会切进 &amp; 内部，
      // 搜 amp / lt / quot 就会产出 &<mark>amp</mark>; 这种坏标记
      return String(s).split(re).map(function (part, i) {
        return (i % 2) ? '<mark>' + esc(part) + '</mark>' : esc(part);
      }).join('');
    } catch (err) { return esc(s); }
  }

  /* 子序列匹配：needle 的每个字符按序出现在 hay 里即可（不要求连续）。
     用于首字母模糊搜索，如 "wj" 命中 pyi="wapj" 的「吾爱破解」。 */
  function isSubseq(hay, needle) {
    var i = 0, j = 0;
    while (i < hay.length && j < needle.length) {
      if (hay.charAt(i) === needle.charAt(j)) j++;
      i++;
    }
    return j === needle.length;
  }

  function scoreOf(it, q) {
    var terms = expandTerms(q);
    var best = 0;
    var primary = false; // 是否命中实体字段（名字/标签/拼音/简介/正文），供 filtered 判断相关性
    var single = q.length < 2 && /[a-z0-9]/i.test(q); // 仅拉丁字母/数字收紧；中文单字照常搜
    var nm = (it.name || '').toLowerCase(), tg = (it.tags || []).join(' ').toLowerCase();
    var ds = (it.desc || '').toLowerCase(), ct = (it.cat || '').toLowerCase(), sb = (it.sub || '').toLowerCase();
    for (var i = 0; i < terms.length; i++) {
      var t = terms[i];
      var s = 0, p = false;
      if (single) {
        // 单字符只认「名字 / 拼音以它开头」，否则任意含该字或字母的条目都会命中
        if (nm.indexOf(t) === 0) { s += 30; p = true; }
        else if ((it.py || '').indexOf(t) === 0 || (it.pyi || '').indexOf(t) === 0) { s += 20; p = true; }
      } else {
        // 站名分三档：完全相同 > 开头 > 包含
        if (nm === t) { s += 100; p = true; }
        else if (nm.indexOf(t) === 0) { s += 86; p = true; }
        else if (nm.indexOf(t) > -1) { s += 72; p = true; }
        if (tg.indexOf(t) > -1) { s += 60; p = true; }
        if ((it.py || '').indexOf(t) > -1 || (it.pyi || '').indexOf(t) > -1) { s += 50; p = true; }
        if (ds.indexOf(t) > -1) { s += 30; p = true; }
        // 分类 / 子类只负责加分，不单独决定入选；但查询词正好等于分类名时视为「浏览该分类」
        if (ct === q) { s += 40; p = true; }
        else if (q.length >= 2 && ct.indexOf(q) === 0) { s += 34; p = true; } // 如「马列」→马列经典
        if (sb === q) { s += 36; p = true; }
        if (ct.indexOf(t) > -1) s += 20;
        if (sb.indexOf(t) > -1) s += 10;
        // 首字母跳字匹配（p 仍为 false 说明实体字段都没命中）：
        // 只在输入是 ≥2 位纯字母、且该条有 pyi 时启用，分数压低到 16，排在全拼/首字母之后
        if (!p && /^[a-z]{2,}$/.test(t) && it.pyi) {
          var pyiL = String(it.pyi).toLowerCase();
          // 首字母必须对得上（用户按首字母搜时，第一个字基本是记得的），再做跳字匹配
          if (pyiL.charAt(0) === t.charAt(0) && isSubseq(pyiL, t)) { s += 16; p = true; }
        }
      }
      // 同义词扩展出来的词只把分数打对折，让它排后面；
      // 但命中资格仍然保留 —— 实测直接取消资格会让「AI 工具」这类词组查询归零
      if (i > 0) s = Math.round(s * 0.5);
      if (s > best) best = s;
      if (p) primary = true;
    }
    it._p = primary;
    return best;
  }

  /* 条目 id 里的序号（l0971 → 971），用来排「最近新增」；非数字 id 归 0 */
  function idNum(id) {
    var m = String(id || '').match(/(\d+)$/);
    return m ? parseInt(m[1], 10) : 0;
  }

  function filtered() {
    var q = state.q.trim().toLowerCase();
    // 最近新增：按 id 序号倒序，取前 60 条，不受分类与标签限制
    if (state.view === 'new' && !q) {
      return DATA.slice().sort(function (a, b) { return idNum(b.id) - idNum(a.id); }).slice(0, 60);
    }
    var out = DATA.filter(function (it) {
      if (state.view === 'fav') {
        if (!favs.has(it.id)) return false;
      } else if (q) {
        // 全站搜索时不受分类限制，但标签筛选仍然生效
      } else {
        if (state.cat !== 'all' && it.cat !== state.cat) return false;
        if (state.sub && it.sub !== state.sub) return false;
      }
      if (!matchTags(it)) return false;
      if (state.okOnly && !q && state.view === 'all' && HEALTH && HEALTH.r && HEALTH.r[it.id] !== 'ok') return false;
      it._hit = '';
      if (q) {
        it._sc = scoreOf(it, q);
        if (BODIES) it._hit = bodyHit(it, q);
        // 仅靠分类/子类名沾边（如搜「工具」命中「在线工具」）不算相关，需实体字段或正文命中
        if (!it._p && !it._hit) return false;
      }
      return true;
    });
    if (q) {
      // 分数在过滤阶段已经算过（it._sc），排序直接比，不再每条重算
      out.sort(function (a, b) {
        var d = (b._sc || 0) - (a._sc || 0);
        if (d) return d;
        return (b.weight || 0) - (a.weight || 0);
      });
      // 专题文章（网络安全 22 篇、隐私指南 22 篇）不在 links.json 里，单独命中后排在最前
      var hits = [];
      TOPICS.forEach(function (tp) {
        var hay = (tp.t + ' ' + tp.d + ' ' + tp.g).toLowerCase();
        if (hay.indexOf(q) >= 0) {
          hits.push({
            id: 't:' + tp.u, name: tp.t, desc: tp.d, cat: tp.g, sub: '',
            icon: '', href: tp.u, tags: [], noFav: true, _p: true, _hit: ''
          });
        }
      });
      if (hits.length) out = hits.concat(out);
    }
    return out;
  }

  /* ---------- 渲染 ---------- */
  function cardHTML(it, i) {
    var initial = (it.name || '?').trim().charAt(0).toUpperCase();
    var hue = 0;
    for (var k = 0; k < it.name.length; k++) hue = (hue * 31 + it.name.charCodeAt(k)) % 360;
    var ico = it.icon
      ? '<img src="' + esc(it.icon) + '" alt="" loading="lazy" onerror="this.parentNode.textContent=\'' + esc(initial) + '\';this.parentNode.style.color=\'hsl(' + hue + ',62%,52%)\'">'
      : '<span style="color:hsl(' + hue + ',62%,52%)">' + esc(initial) + '</span>';
    var ds = it.desc
      ? '<div class="ds">' + esc(it.desc) + '</div>'
      : '<div class="ds none">' + esc(it.cat + (it.sub ? ' · ' + it.sub : '')) + '</div>';
    if (state.q.trim() && it._hit) {
      ds += '<div class="ds hit">' + hlText(it._hit, state.q.trim().toLowerCase()) + '</div>';
    }
    var href = esc(it.href ? it.href : ('s/' + it.id + '.html'));
    var star = it.noFav ? '' :
      '<button class="star' + (favs.has(it.id) ? ' on' : '') + '" data-fav="' + it.id + '" type="button" aria-label="收藏">★</button>';
    return '<a class="card" href="' + href + '" data-id="' + it.id + '" ' +
      'style="animation-delay:' + Math.min(i * 8, 160) + 'ms" title="' + esc(it.name) + '">' +
      '<span class="ico-box">' + ico + '</span>' +
      '<span class="meta"><span class="nm">' + esc(it.name) + '</span>' + ds + '</span>' + star +
      '</a>';
  }

  function render(reset) {
    var grid = $('#grid');
    grid.classList.remove('secs');
    if (reset) { grid.innerHTML = ''; state.shown = 0; }
    if (!FULL && needsFull()) {
      // 分类浏览 / 搜索 / 收藏 / 最近新增 / 标签筛选：先补全量数据，再重走一遍 render
      if (reset) { var skh = ''; for (var si = 0; si < 8; si++) skh += '<div class="sk"></div>'; grid.innerHTML = skh; }
      ensureFull(function () { render(reset); });
      return;
    }
    list = filtered();

    // 面包屑与子类
    var crumb = $('#crumb');
    if (state.view === 'fav') {
      document.title = '我的收藏 | 资源导航';
      crumb.innerHTML = '<h2>我的收藏</h2><span class="cnt">' + list.length + ' 个</span>';
      $('#subTabs').innerHTML = '';
      renderTagBar();
      $('#stat').innerHTML = '<div class="fav-bar">' +
        '<button class="fav-act" id="exportBtn" type="button">&#8681; 导出收藏</button>' +
        '<button class="fav-act" id="importBtn" type="button">&#8682; 导入收藏</button>' +
        '<span class="fav-tip">收藏存在本机浏览器，换设备用导出 / 导入搬过去</span></div>';
    } else if (state.view === 'new') {
      document.title = '最近新增 | 资源导航';
      crumb.innerHTML = '<h2>最近新增</h2><span class="cnt">' + list.length + ' 个</span>';
      $('#subTabs').innerHTML = '';
      renderTagBar();
      $('#stat').textContent = '按收录时间倒序，最新加进来的在前';
    } else if (state.q.trim()) {
      document.title = '搜索：' + state.q.trim() + ' | 资源导航';
      crumb.innerHTML = '<h2>搜索结果</h2><span class="cnt">' + list.length + ' 个</span>';
      $('#subTabs').innerHTML = '';
      $('#stat').textContent = '关键词：' + state.q.trim();
    } else {
      var cname = state.cat === 'all' ? '全部收录' : state.cat;
      document.title = state.cat === 'all' ? '资源导航 | 精选网站与工具收录' : cname + ' | 资源导航';
      crumb.innerHTML = '<h2>' + esc(cname) + '</h2><span class="cnt">' + (FULL ? list.length : TOTAL) + ' 个站点</span>';
      renderSubs();
      renderTagBar();
      $('#stat').textContent = '收录 ' + (FULL ? DATA.length : TOTAL) + ' 个站点，按分类整理' + healthLine();
    }

    if (!list.length) {
      grid.innerHTML = emptyHTML(state.q.trim());
      if (io) io.disconnect();
      return;
    }
    // 首页默认视图：按分类分区块，每组只露前几张，其余进分类页
    if (state.cat === 'all' && !state.q.trim() && state.view !== 'fav' && state.view !== 'new' && !state.tags.length && !state.okOnly) {
      renderSections();
      if (io) io.disconnect();
      return;
    }
    // 我的收藏：按分类分组（分类顺序跟侧栏一致，组内按权重）
    if (state.view === 'fav' && !state.q.trim()) {
      var cord = {};
      CATS.forEach(function (c, i) { cord[c.name] = i; });
      list = list.slice().sort(function (a, b) {
        var d = (cord[a.cat] == null ? 99 : cord[a.cat]) - (cord[b.cat] == null ? 99 : cord[b.cat]);
        if (d) return d;
        return (b.weight || 0) - (a.weight || 0);
      });
      renderGrouped();
      if (io) io.disconnect();
      return;
    }
    // 搜索结果跨分类时按分类分组展示
    if (state.q.trim() && list.length <= 150) {
      renderGrouped();
      if (io) io.disconnect();
      return;
    }
    appendChunk();
    observeMore();
  }

  var COMMON_TAGS = ['免费', '中文', '开源', 'AI', '英文', '需登录', '需付费', '需代理'];

  function renderTagBar() {
    var bar = $('#tagBar');
    if (!bar) return;
    if (state.view === 'fav' || state.q.trim()) { bar.innerHTML = ''; return; }
    var cnt = {};
    if (!FULL && state.cat === 'all' && HOME && HOME.tagc) {
      cnt = HOME.tagc;
    } else {
      var pool = DATA.filter(function (it) {
        if (state.cat !== 'all' && it.cat !== state.cat) return false;
        return true;
      });
      pool.forEach(function (it) { (it.tags || []).forEach(function (t) { cnt[t] = (cnt[t] || 0) + 1; }); });
    }
    var tags = COMMON_TAGS.filter(function (t) { return cnt[t] >= 3; });
    var html = tags.map(function (t) {
      var on = state.tags.indexOf(t) > -1;
      return '<button class="tag' + (on ? ' on' : '') + '" data-tag="' + t + '" type="button">' +
        t + '<i>' + cnt[t] + '</i></button>';
    }).join('');
    // 巡检筛选项：按最近一次巡检结果，只显示海外节点可达（ok）的站点
    if (HEALTH && HEALTH.r) {
      var okc = 0, tk;
      if (!FULL && state.cat === 'all') {
        for (tk in HEALTH.r) { if (Object.prototype.hasOwnProperty.call(HEALTH.r, tk) && HEALTH.r[tk] === 'ok') okc++; }
      } else {
        DATA.forEach(function (it) {
          if (state.cat !== 'all' && it.cat !== state.cat) return;
          if (HEALTH.r[it.id] === 'ok') okc++;
        });
      }
      html += '<button class="tag tag-ok' + (state.okOnly ? ' on' : '') + '" data-okonly="1" type="button"' +
        ' title="按最近一次巡检结果，只显示海外节点可达的站点">只看可达<i>' + okc + '</i></button>';
    }
    if (!html) { bar.innerHTML = ''; return; }
    bar.innerHTML = html;
  }

  function emptyHTML(q) {
    var html = '<div class="empty" style="grid-column:1/-1">';
    html += '<strong>' + (q ? '没有找到与 ' + esc(q) + ' 相关的站点' : '这里还没有内容') + '</strong>';
    html += '<p class="empty-sub">换个词试试，或者从下面的分类继续找</p>';

    // 相关分类：词命中分类名/子类名，否则给条目最多的分类
    var rel = CATS.filter(function (c) {
      if (!q) return false;
      if (c.name.toLowerCase().indexOf(q) > -1) return true;
      return (c.subs || []).some(function (sb) { return sb.name.toLowerCase().indexOf(q) > -1; });
    });
    if (!rel.length) rel = CATS.slice().sort(function (a, b) { return b.count - a.count; }).slice(0, 6);
    rel = rel.slice(0, 6);
    if (rel.length) {
      html += '<div class="empty-block"><div class="empty-t">相关分类</div><div class="empty-row">';
      rel.forEach(function (c) {
        html += '<button class="empty-chip" data-cat="' + esc(c.name) + '" type="button">' + esc(c.name) +
          '<i>' + c.count + '</i></button>';
      });
      html += '</div></div>';
    }

    // 热门标签
    var tagCnt = {};
    DATA.forEach(function (it) { (it.tags || []).forEach(function (t) { tagCnt[t] = (tagCnt[t] || 0) + 1; }); });
    var hotTags = Object.keys(tagCnt).sort(function (a, b) { return tagCnt[b] - tagCnt[a]; }).slice(0, 5);
    if (hotTags.length) {
      html += '<div class="empty-block"><div class="empty-t">按属性找</div><div class="empty-row">';
      hotTags.forEach(function (t) {
        html += '<button class="empty-chip" data-tag="' + esc(t) + '" type="button">' + esc(t) +
          '<i>' + tagCnt[t] + '</i></button>';
      });
      html += '</div></div>';
    }

    // 外部搜索
    if (q) {
      var engines = [
        ['Google', 'https://www.google.com/search?q='],
        ['Bing', 'https://www.bing.com/search?q='],
        ['秘塔 AI', 'https://metaso.cn/?q=']
      ];
      html += '<div class="empty-block"><div class="empty-t">站内没有，去外面搜</div><div class="empty-row">';
      engines.forEach(function (e) {
        html += '<a class="empty-out" href="' + e[1] + encodeURIComponent(q) + '" target="_blank" rel="noopener">' +
          esc(e[0]) + ' &#8599;</a>';
      });
      html += '</div></div>';
    }

    html += '</div>';
    return html;
  }

  function renderSubs() {
    var bar = $('#subTabs');
    if (state.cat === 'all') { bar.innerHTML = ''; return; }
    var cat = CATS.filter(function (c) { return c.name === state.cat; })[0];
    if (!cat || !cat.subs) { bar.innerHTML = ''; return; }
    var html = '<button class="chip' + (state.sub === '' ? ' on' : '') + '" data-sub="" type="button">全部</button>';
    cat.subs.forEach(function (s) {
      if (!s.name || !s.count) return;
      html += '<button class="chip' + (state.sub === s.name ? ' on' : '') + '" data-sub="' + esc(s.name) + '" type="button">' +
        esc(s.name) + ' ' + s.count + '</button>';
    });
    bar.innerHTML = html;
  }

  /* 首页分组视图：每个分类一个区块 */
  var SEC_PER = 8; // 与 index.html 预渲染张数保持一致，避免首屏跳动
  function secHead(cname, cnt) {
    var h = '#cat/' + encodeURIComponent(cname);
    return '<div class="sec-h"><a class="sec-t" href="' + h + '">' + esc(cname) + '</a>' +
      '<span class="sec-n">' + cnt + '</span>' +
      '<a class="sec-more" href="' + h + '">全部 &#8594;</a></div>';
  }
  /* ---------- 首页：巡检说明 ---------- */
  function healthLine() {
    if (!HEALTH || !HEALTH.r) return '';
    var r = HEALTH.r, ok = 0, tot = 0, k;
    for (k in r) { if (!Object.prototype.hasOwnProperty.call(r, k)) continue; tot++; if (r[k] === 'ok') ok++; }
    var d = String(HEALTH.at || '').slice(5, 10);
    if (!tot) return '';
    return ' · ' + d + ' 海外节点巡检 ' + ok + '/' + tot + ' 可达';
  }

  function renderSections() {
    var grid = $('#grid');
    var per = SEC_PER;
    var catn = {};
    CATS.forEach(function (c) { catn[c.name] = c.count; });
    var map = {};
    DATA.forEach(function (it) { (map[it.cat] = map[it.cat] || []).push(it); });
    var order = CATS.map(function (c) { return c.name; });
    Object.keys(map).forEach(function (k) { if (order.indexOf(k) < 0) order.push(k); });
    var html = '';
    order.forEach(function (c) {
      var arr = map[c];
      if (!arr || !arr.length) return;
      html += '<section class="sec">' + secHead(c, catn[c] || arr.length) + '<div class="sec-g">';
      for (var i = 0; i < Math.min(per, arr.length); i++) html += cardHTML(arr[i], i);
      html += '</div></section>';
    });
    grid.classList.add('secs');
    grid.innerHTML = html;
  }

  function renderGrouped() {
    var grid = $('#grid');
    var order = [], map = {};
    list.forEach(function (it) {
      if (!map[it.cat]) { map[it.cat] = []; order.push(it.cat); }
      map[it.cat].push(it);
    });
    var html = '';
    order.forEach(function (c) {
      html += '<div class="grp"><span class="grp-t">' + esc(c) + '</span><span class="grp-n">' + map[c].length + '</span></div>';
      map[c].forEach(function (it, i) { html += cardHTML(it, i); });
    });
    grid.innerHTML = html;
  }

  function appendChunk() {
    var grid = $('#grid');
    var end = Math.min(state.shown + BATCH, list.length);
    var buf = '';
    for (var i = state.shown; i < end; i++) buf += cardHTML(list[i], i - state.shown);
    grid.insertAdjacentHTML('beforeend', buf);
    state.shown = end;
  }

  function observeMore() {
    if (io) io.disconnect();
    var sentinel = $('#sentinel');
    if (state.shown >= list.length) return;
    io = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.isIntersecting && state.shown < list.length) {
          appendChunk();
          if (state.shown >= list.length && io) io.disconnect();
        }
      });
    }, { rootMargin: '600px' });
    io.observe(sentinel);
  }

  /* ---------- 地址栏 ---------- */
  var _hashFromPop = false;
  function setHash(h) {
    try {
      var u = h ? '#/' + h : location.pathname + location.search;
      var cur = location.pathname + location.search + (location.hash || '');
      if (cur === u) return;
      if (_hashFromPop) history.replaceState(null, '', u);
      else history.pushState(null, '', u);
    } catch (e) {}
  }
  function readHash() {
    var h = (location.hash || '').replace(/^#\/?/, '');
    if (!h) return null;
    if (h.indexOf('cat/') === 0) return { cat: decodeURIComponent(h.slice(4)) };
    if (h === 'fav') return { fav: true };
    if (h === 'new') return { newer: true };
    return null;
  }

  /* ---------- 导航 ---------- */
  function go(cat, opts) {
    opts = opts || {};
    state.cat = cat;
    state.sub = '';
    state.tags = [];
    state.okOnly = false;
    state.view = 'all';
    state.q = opts.keepQ ? state.q : '';
    $('#q').value = state.q;
    $('#clearBtn').hidden = !state.q;
    setMnav(cat === 'all' ? 'all' : 'cats');
    setHash(cat === 'all' ? '' : 'cat/' + encodeURIComponent(cat));
    renderCats();
    render(true);
    closeDrawer();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function goNew() {
    state.view = 'new';
    state.cat = 'all';
    state.sub = '';
    state.q = '';
    state.tags = [];
    state.okOnly = false;
    $('#q').value = '';
    $('#clearBtn').hidden = true;
    setMnav('all');
    setHash('new');
    renderCats();
    render(true);
    closeDrawer();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function goFav() {
    state.view = 'fav';
    state.cat = 'all';
    state.sub = '';
    state.q = '';
    state.tags = [];   // 否则从分类页点过标签再进收藏，列表会被悄悄过滤
    state.okOnly = false;
    $('#q').value = '';
    $('#clearBtn').hidden = true;
    setMnav('fav');
    setHash('fav');
    renderCats();
    render(true);
    closeDrawer();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function setMnav(k) {
    Array.prototype.forEach.call(document.querySelectorAll('#mnav button'), function (b) {
      b.classList.toggle('on', b.getAttribute('data-nav') === k);
    });
  }

  /* ---------- 抽屉 ---------- */
  function openDrawer() { $('#sidebar').classList.add('open'); $('#scrim').classList.add('on'); }
  function closeDrawer() { $('#sidebar').classList.remove('open'); $('#scrim').classList.remove('on'); }

  /* ---------- 搜索历史 ---------- */
  var HIS_KEY = 'nav_his_v1';
  function loadHis() {
    try { return JSON.parse(localStorage.getItem(HIS_KEY) || '[]'); } catch (e) { return []; }
  }
  function addHis(q) {
    q = (q || '').trim();
    if (q.length < 1) return;
    var a = loadHis().filter(function (x) { return x !== q; });
    a.unshift(q);
    try { localStorage.setItem(HIS_KEY, JSON.stringify(a.slice(0, 8))); } catch (e) {}
  }
  function clearHis() {
    try { localStorage.removeItem(HIS_KEY); } catch (e) {}
    renderHis();
  }
  function renderHis() {
    var his = loadHis();
    var grid = $('#grid');
    if (!his.length) { grid.innerHTML = '<div class="empty" style="grid-column:1/-1"><strong>还没有搜索记录</strong><p class="empty-sub">输入关键词试试，搜过的词会记在这里</p></div>'; return; }
    var h = '<div class="his-wrap"><div class="his-t">最近搜索<button type="button" id="hisClear">清空</button></div><div class="his-row">';
    his.forEach(function (w) {
      h += '<button class="his-item" data-w="' + esc(w) + '" type="button">' + esc(w) + '</button>';
    });
    h += '</div></div>';
    grid.innerHTML = h;
    state.shown = 0;
  }

  /* ---------- 数据版本（用于绕过缓存，改数据时同步递增） ---------- */
  var DATA_VER = 'f23d05b84a';

  /* ---------- 搜索 ---------- */
  var timer = null;
  function onSearch() {
    clearTimeout(timer);
    timer = setTimeout(function () {
      state.q = $('#q').value;
      if (state.q) { state.tags = []; state.okOnly = false; }
      $('#clearBtn').hidden = !state.q;
      state.view = state.view === 'fav' ? 'all' : state.view;
      render(true);
      if (state.q) { setMnav('search'); ensureBodies(); }
    }, 120);
  }

  /* ---------- 事件 ---------- */
  function bind() {
    document.addEventListener('click', function (e) {
      var t = e.target;
      var star = t.closest ? t.closest('.star') : null;
      if (star) {
        e.preventDefault();
        e.stopPropagation();
        toggleFav(star.getAttribute('data-fav'), star);
        return;
      }
      // 点结果会立刻跳转，blur 里那个 180ms 的定时器来不及跑，
      // 这次搜索就进不了历史 —— 在这里补记一次
      var cardEl = t.closest ? t.closest('.card') : null;
      if (cardEl && state.q.trim()) addHis(state.q.trim());
      var ci = t.closest ? t.closest('.cat-item') : null;
      if (ci) { go(ci.getAttribute('data-cat')); return; }
      var hi = t.closest ? t.closest('.his-item') : null;
      if (hi) {
        var w = hi.getAttribute('data-w');
        $('#q').value = w;
        state.q = w; state.tags = []; state.okOnly = false;
        $('#clearBtn').hidden = false;
        render(true);
        return;
      }
      if (t.id === 'hisClear') { clearHis(); return; }
      var ec = t.closest ? t.closest('.empty-chip') : null;
      if (ec) {
        var ccat = ec.getAttribute('data-cat');
        var ctag = ec.getAttribute('data-tag');
        if (ccat) { go(ccat); return; }
        if (ctag) {
          state.q = ''; $('#q').value = ''; $('#clearBtn').hidden = true;
          state.tags = [ctag]; state.cat = 'all'; state.view = 'all'; state.okOnly = false;
          renderCats(); render(true); return;
        }
      }
      var okb = t.closest ? t.closest('[data-okonly]') : null;
      if (okb) { state.okOnly = !state.okOnly; render(true); return; }
      var tg = t.closest ? t.closest('.tag') : null;
      if (tg) {
        var tv = tg.getAttribute('data-tag');
        var i = state.tags.indexOf(tv);
        if (i > -1) state.tags.splice(i, 1); else state.tags.push(tv);
        render(true);
        return;
      }
      var chip = t.closest ? t.closest('.chip') : null;
      if (chip) {
        state.sub = chip.getAttribute('data-sub');
        render(true);
        return;
      }
      var mb = t.closest ? t.closest('#menuBtn') : null;
      if (mb) { openDrawer(); return; }
      if (t.id === 'scrim') { closeDrawer(); return; }
      if (t.closest && t.closest('#themeBtn, #themeBtn2')) { toggleTheme(); return; }
      if (t.closest && t.closest('#favBtn')) { goFav(); return; }
      if (t.id === 'newBtn') { goNew(); return; }
      if (t.closest && t.closest('#exportBtn')) { exportFav(); return; }
      if (t.closest && t.closest('#importBtn')) { var ifEl = $('#importFile'); if (ifEl) ifEl.click(); return; }
      if (t.closest && t.closest('.sheet-x')) { closeSheet(); return; }
      if (t.id === 'sheet') { closeSheet(); return; }
      var relItem = t.closest ? t.closest('.rel-item') : null;
      if (relItem) { e.preventDefault(); openSheet(relItem.getAttribute('data-id')); return; }
      var sfav = t.closest ? t.closest('.sheet-fav') : null;
      if (sfav) {
        toggleFav(sfav.getAttribute('data-fav'), sfav);
        var isOn = favs.has(sfav.getAttribute('data-fav'));
        sfav.classList.toggle('on', isOn);
        sfav.textContent = isOn ? '★ 已收藏' : '☆ 收藏';
        return;
      }
      if (t.id === 'clearBtn') { $('#q').value = ''; state.q = ''; $('#clearBtn').hidden = true; render(true); return; }
      var nav = t.closest ? t.closest('#mnav button') : null;
      if (nav) {
        var k = nav.getAttribute('data-nav');
        if (k === 'all') go('all');
        else if (k === 'cats') { go('all'); openDrawer(); }
        else if (k === 'search') { $('#q').focus(); window.scrollTo({ top: 0, behavior: 'smooth' }); }
        else if (k === 'fav') goFav();
      }
    });
    var q = $('#q');
    q.addEventListener('focus', function () {
      if (!q.value.trim() && state.view !== 'fav') renderHis();
    });
    q.addEventListener('blur', function () {
      setTimeout(function () {
        // 只记录历史，绝不重绘网格：blur 多半是「点某条结果」引起的，
        // 这时一重绘，卡片就被换成历史列表，那一下点击直接落空
        if (state.q.trim()) addHis(state.q.trim());
        if (!q.value.trim() && !state.q.trim() && state.shown === 0) render(true);
      }, 180);
    });
    q.addEventListener('input', onSearch);
    q.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        q.value = ''; state.q = ''; $('#clearBtn').hidden = true; render(true);
      }
      // 同上：回车只记历史，结果保持不动
      if (e.key === 'Enter' && state.q.trim()) addHis(state.q.trim());
    });
    document.addEventListener('keydown', function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') { e.preventDefault(); q.focus(); return; }
      // 按 / 直接进搜索（在输入框里时不抢）
      if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey) {
        var tg = (e.target && e.target.tagName || '').toLowerCase();
        if (tg === 'input' || tg === 'textarea' || tg === 'select' || (e.target && e.target.isContentEditable)) return;
        e.preventDefault(); q.focus(); return;
      }
      // Esc 关掉详情浮层（原先只有搜索框响应 Esc，浮层打开后键盘用户退不出去）
      if (e.key === 'Escape') {
        var sh = $('#sheet');
        if (sh && sh.classList.contains('on')) { e.preventDefault(); closeSheet(); }
      }
    });
    window.addEventListener('hashchange', function () {
      var h = readHash();
      _hashFromPop = true;
      try {
        if (h && h.fav) { goFav(); }
        else if (h && h.newer) { goNew(); }
        else if (h && h.cat) { go(h.cat); }
        else { go('all'); }
      } finally { _hashFromPop = false; }
    });
  }

  /* ---------- 启动 ---------- */
  function normItem(it) {
    var ts = it.tags || [];
    (it.risk || []).forEach(function (r) { if (ts.indexOf(r) < 0) ts.push(r); });
    it.tags = ts;
    return it;
  }
  function normList(arr) {
    (arr || []).forEach(normItem);
    return arr || [];
  }
  /* 首页默认视图（全部 + 无搜索 + 无标签筛选 + 非收藏/最近新增）用 home.json 预览即可 */
  function needsFull() {
    return !(state.cat === 'all' && !state.q.trim() && state.view === 'all' && !state.tags.length && !state.okOnly);
  }
  /* 按需拉全量 links.json；并发调用排队，拉完统一回调 */
  function ensureFull(cb) {
    if (FULL) { if (cb) cb(); return; }
    if (FULLQ) { if (cb) FULLQ.push(cb); return; }
    FULLQ = [cb];
    fetch('data/links.json?v=' + DATA_VER, { cache: 'default' })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        DATA = normList(j.links || []);
        FULL = true;
        if (j.updated) { var u = $('#upd'); if (u) u.textContent = j.updated; }
        var q = FULLQ; FULLQ = null;
        (q || []).forEach(function (fn) { if (fn) fn(); });
      })
      .catch(function () {
        FULLQ = null;
        var g = $('#grid');
        if (g) g.innerHTML = '<div class="empty" style="grid-column:1/-1"><strong>数据加载失败</strong>请刷新页面重试</div>';
      });
  }

  /* 首屏之后才拉的两份可选数据：巡检摘要（#stat 的「X/Y 可达」）与专题索引（搜索用） */
  function loadLater() {
    // 巡检每天更新而 DATA_VER 不变：用日期当缓存键，否则 SW 的 stale-while-revalidate 总是先给旧值
    var hd0 = new Date();
    var hd = '' + hd0.getFullYear() + ('0' + (hd0.getMonth() + 1)).slice(-2) + ('0' + hd0.getDate()).slice(-2);
    fetch('data/health-lite.json?d=' + hd, { cache: 'default' })
      .then(function (r) { return r.json(); })
      .then(function (h) {
        HEALTH = h || null;
        var st = $('#stat');
        if (st && state.view === 'all' && !state.q.trim()) {
          st.textContent = '收录 ' + (FULL ? DATA.length : TOTAL) + ' 个站点，按分类整理' + healthLine();
        }
        if (HEALTH && HEALTH.r && state.view !== 'fav' && !state.q.trim()) renderTagBar();
      })
      .catch(function () {});
    fetch('data/topics.json?v=' + DATA_VER, { cache: 'default' })
      .then(function (r) { return r.json(); })
      .then(function (t) { TOPICS = (t && t.items) || []; })
      .catch(function () {});
  }

  function boot() {
    initTheme();
    loadFav();
    bind();
    var grid = $('#grid');
    var sk = '';
    for (var i = 0; i < 8; i++) sk += '<div class="sk"></div>';
    grid.innerHTML = sk;

    Promise.all([
      fetch('data/home.json?v=' + DATA_VER, { cache: 'default' }).then(function (r) { return r.json(); }),
      fetch('data/cats.json?v=' + DATA_VER, { cache: 'default' }).then(function (r) { return r.json(); })
    ]).then(function (res) {
      HOME = res[0] || null;
      TOTAL = (HOME && HOME.total) || 0;
      var pv = (HOME && HOME.preview) || {};
      DATA = [];
      Object.keys(pv).forEach(function (k) { (pv[k] || []).forEach(function (it) { DATA.push(normItem(it)); }); });
      CATS = res[1].cats || [];
      $('#upd').textContent = (HOME && HOME.updated) || '—';
      var init = readHash();
      if (init && init.fav) { state.view = 'fav'; }
      else if (init && init.newer) { state.view = 'new'; state.cat = 'all'; }
      else if (init && init.cat && CATS.some(function (c) { return c.name === init.cat; })) {
        state.cat = init.cat; state.view = 'all';
      }
      try {
        var tgParam = new URLSearchParams(location.search).get('tag');
        if (tgParam) { state.tags = [tgParam]; state.cat = 'all'; state.view = 'all'; }
      } catch (e) {}
      renderCats();
      render(true);
      loadLater();   // 巡检摘要与专题索引不影响首屏，渲染完再拉
    }).catch(function (err) {
      grid.innerHTML = '<div class="empty" style="grid-column:1/-1"><strong>数据加载失败</strong>请刷新页面重试</div>';
      console.error(err);
    });
  }

  // 侧栏专题分组：默认展开，侧栏内滚动或页面下滚时自动收起
  (function () {
    var g = document.getElementById('libGroup'),
        h = document.getElementById('libHead'),
        list = document.getElementById('catList');
    if (!g || !h) return;
    function setCol(on) {
      if (on) g.classList.add('collapsed'); else g.classList.remove('collapsed');
      h.setAttribute('aria-expanded', on ? 'false' : 'true');
    }
    h.addEventListener('click', function () {
      setCol(!g.classList.contains('collapsed'));
    });
    if (list) list.addEventListener('scroll', function () {
      if (list.scrollTop > 6) setCol(true);
    }, { passive: true });
    window.addEventListener('scroll', function () {
      if ((window.scrollY || 0) > 80) setCol(true);
    }, { passive: true });
  })();

  var fileEl = $('#importFile');
  if (fileEl) fileEl.addEventListener('change', function () {
    if (this.files && this.files[0]) importFav(this.files[0]);
    this.value = '';
  });

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
