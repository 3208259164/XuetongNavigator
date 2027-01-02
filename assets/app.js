/* 资源导航 前端逻辑 */
(function () {
  'use strict';

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var FAV_KEY = 'nav_fav_v1';
  var FAV_CUSTOM_KEY = 'nav_fav_custom_v1';
  var THEME_KEY = 'nav_theme_v1';
  var BATCH = 60;

  var state = { cat: 'all', sub: '', q: '', view: 'all', shown: 0, tags: [], okOnly: false };
  var DATA = [];
  var CATS = [];
  var HEALTH = null;
  var HEALTHSC = null;   // data/health-score.json：近 7 天硬故障天数（排序加权）
  var TOPICS = [];
  var HOME = null;     // data/home.json：首屏预览（每类前 8 条 + 标签计数 + 总数）
  var TOTAL = 0;       // 全站条数
  var FULL = false;    // DATA 是否已切到全量（links.json）
  var FULLQ = null;    // 全量加载中排队的回调
  var lastFocus = null;
  var favs = new Set();
  var favCustom = [];   // 自定义收藏（站外链接）：[{id,title,url,folder}]，id 以 u_ 开头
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
    try { favCustom = JSON.parse(localStorage.getItem(FAV_CUSTOM_KEY) || '[]') || []; } catch (e) { favCustom = []; }
    if (!Array.isArray(favCustom)) favCustom = [];
    $('#favCount').textContent = favs.size;
  }
  function saveFav() {
    try { localStorage.setItem(FAV_KEY, JSON.stringify(Array.from(favs))); } catch (e) {}
    try { localStorage.setItem(FAV_CUSTOM_KEY, JSON.stringify(favCustom)); } catch (e) {}
    $('#favCount').textContent = favs.size;
  }
  /* ---------- 收藏导出 / 导入（Snug 式：HTML / JSON / CSV / Markdown / OPML / XBEL） ---------- */
  var FAV_FMTS = [
    ['html', '浏览器书签 HTML（.html）', 'Netscape 标准格式，Snug 与各浏览器都能直接导入'],
    ['json', 'JSON（.json）', '分类 + 标题 + 网址，可再导回本站或 Snug'],
    ['csv', 'CSV（.csv）', '一行一条：title,url,folder，表格软件可开'],
    ['md', 'Markdown（.md）', '分类做标题、条目做列表，笔记与 wiki 可用'],
    ['opml', 'OPML（.opml）', '阅读器与大纲工具'],
    ['xbel', 'XBEL（.xbel）', 'XML 书签格式'],
    ['ids', '仅收藏 ID 备份（.json）', '本站专用，换设备精确还原收藏状态']
  ];

  function customById(id) {
    for (var i = 0; i < favCustom.length; i++) if (favCustom[i].id === id) return favCustom[i];
    return null;
  }

  /* 自定义链接当成普通条目用（卡片、导出走同一套字段），_ext 表示外链直接打开 */
  function customAsItem(c) {
    return { id: c.id, name: c.title || c.url, url: c.url, href: c.url, cat: c.folder || '自定义',
      sub: '自定义链接', desc: '', tags: [], _ext: true, _custom: true };
  }

  function favItems() {
    var out = [];
    favs.forEach(function (id) {
      var it = byId(id);
      if (it) { out.push(it); return; }
      var c = customById(id);
      if (c) out.push(customAsItem(c));
    });
    return out;
  }

  function groupFav(items) {
    var map = {}, order = [];
    items.forEach(function (it) {
      var k = it.cat || '其他';
      if (!map[k]) { map[k] = []; order.push(k); }
      map[k].push(it);
    });
    return order.map(function (k) { return { name: k, items: map[k] }; });
  }

  function saveFile(name, text, mime) {
    var blob = new Blob([text], { type: mime || 'application/octet-stream' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 800);
  }

  function xmlEsc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }[m];
    });
  }

  function exportHtml(items) {
    var now = Math.floor(Date.now() / 1000);
    var s = '<!DOCTYPE NETSCAPE-Bookmark-file-1>\n' +
      '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">\n' +
      '<TITLE>学通资源导航 · 我的收藏</TITLE>\n' +
      '<H1>学通资源导航 · 我的收藏</H1>\n' +
      '<DL><p>\n';
    groupFav(items).forEach(function (g) {
      s += '  <DT><H3 ADD_DATE="' + now + '" LAST_MODIFIED="' + now + '">' + esc(g.name) + '</H3>\n' +
        '  <DL><p>\n';
      g.items.forEach(function (it) {
        s += '    <DT><A HREF="' + esc(it.url) + '" ADD_DATE="' + now + '">' + esc(it.name) + '</A>\n';
      });
      s += '  </DL><p>\n';
    });
    s += '</DL><p>\n';
    return s;
  }

  function csvCell(v) {
    return '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"';
  }

  function exportCsv(items) {
    var s = '\uFEFF' + 'title,url,folder\n';
    groupFav(items).forEach(function (g) {
      g.items.forEach(function (it) {
        s += csvCell(it.name) + ',' + csvCell(it.url) + ',' + csvCell(g.name) + '\n';
      });
    });
    return s;
  }

  function exportMarkdown(items) {
    var s = '# 学通资源导航 · 我的收藏\n';
    groupFav(items).forEach(function (g) {
      s += '\n## ' + g.name + '\n\n';
      g.items.forEach(function (it) {
        var nm = String(it.name || '').replace(/[\[\]]/g, function (c) { return '\\' + c; });
        s += '- [' + nm + '](' + it.url + ')\n';
      });
    });
    return s;
  }

  function exportOpml(items) {
    var s = '<?xml version="1.0" encoding="UTF-8"?>\n<opml version="2.0">\n' +
      '<head><title>学通资源导航 · 我的收藏</title></head>\n<body>\n';
    groupFav(items).forEach(function (g) {
      s += '  <outline text="' + xmlEsc(g.name) + '" title="' + xmlEsc(g.name) + '">\n';
      g.items.forEach(function (it) {
        s += '    <outline type="link" text="' + xmlEsc(it.name) + '" title="' + xmlEsc(it.name) +
          '" url="' + xmlEsc(it.url) + '"/>\n';
      });
      s += '  </outline>\n';
    });
    s += '</body>\n</opml>\n';
    return s;
  }

  function exportXbel(items) {
    var s = '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xbel>\n<xbel version="1.0">\n' +
      '  <title>学通资源导航 · 我的收藏</title>\n';
    groupFav(items).forEach(function (g) {
      s += '  <folder folded="no">\n    <title>' + xmlEsc(g.name) + '</title>\n';
      g.items.forEach(function (it) {
        s += '    <bookmark href="' + xmlEsc(it.url) + '"><title>' + xmlEsc(it.name) + '</title></bookmark>\n';
      });
      s += '  </folder>\n';
    });
    s += '</xbel>\n';
    return s;
  }

  function exportJson(items) {
    var folders = groupFav(items).map(function (g) {
      return {
        title: g.name,
        bookmarks: g.items.map(function (it) {
          return { id: it.id, title: it.name, url: it.url, folder: g.name };
        })
      };
    });
    return JSON.stringify({
      format: 'snug-bookmarks',
      version: 1,
      app: 'xuetong-nav',
      exported: new Date().toISOString(),
      folders: folders,
      ids: Array.from(favs)
    }, null, 2);
  }

  function doExportFav(fmt, items) {
    var day = new Date().toISOString().slice(0, 10);
    var base = 'Bookmarks_' + day;
    if (fmt === 'html') return saveFile(base + '.html', exportHtml(items), 'text/html;charset=utf-8');
    if (fmt === 'json') return saveFile(base + '.json', exportJson(items), 'application/json;charset=utf-8');
    if (fmt === 'csv') return saveFile(base + '.csv', exportCsv(items), 'text/csv;charset=utf-8');
    if (fmt === 'md') return saveFile(base + '.md', exportMarkdown(items), 'text/markdown;charset=utf-8');
    if (fmt === 'opml') return saveFile(base + '.opml', exportOpml(items), 'text/x-opml;charset=utf-8');
    if (fmt === 'xbel') return saveFile(base + '.xbel', exportXbel(items), 'application/xml;charset=utf-8');
    if (fmt === 'ids') {
      return saveFile('学通收藏-' + day + '.json',
        JSON.stringify({ v: 1, app: 'xuetong-nav', exported: new Date().toISOString(), ids: Array.from(favs) }, null, 2),
        'application/json;charset=utf-8');
    }
  }

  function favModal(html) {
    var m = $('#favModal');
    if (!m) {
      m = document.createElement('div');
      m.id = 'favModal';
      m.className = 'fav-modal';
      document.body.appendChild(m);
      m.addEventListener('click', function (e) { if (e.target === m) closeFavModal(); });
    }
    m.innerHTML = '<div class="fav-modal-in">' + html + '</div>';
    m.classList.add('on');
    return m;
  }

  function closeFavModal() {
    var m = $('#favModal');
    if (m) { m.classList.remove('on'); m.innerHTML = ''; }
  }

  function bindModalClose(m) {
    var x = m.querySelectorAll('[data-modal-close]');
    for (var i = 0; i < x.length; i++) x[i].addEventListener('click', closeFavModal);
  }

  function newCustomId(u) {
    var h = 0;
    for (var i = 0; i < u.length; i++) h = (h * 31 + u.charCodeAt(i)) % 0xffffffff;
    var base = 'u_' + h.toString(16);
    var id = base, n = 1;
    while (customById(id) || byId(id)) { id = base + '_' + n; n++; }
    return id;
  }

  /* 加一条自定义链接并收藏；同网址已有则复用，返回 id */
  function addCustomFav(title, url, folder) {
    var u = String(url || '').trim();
    if (!u) return '';
    if (!/^https?:\/\//i.test(u)) u = 'https://' + u;
    var key = shortUrl(u);
    for (var i = 0; i < favCustom.length; i++) {
      if (shortUrl(favCustom[i].url) === key) { favs.add(favCustom[i].id); saveFav(); return favCustom[i].id; }
    }
    var id = newCustomId(u);
    favCustom.unshift({ id: id, title: String(title || '').trim() || u, url: u, folder: String(folder || '').trim() || '自定义' });
    favs.add(id);
    saveFav();
    return id;
  }

  function addCustomModal() {
    var m = favModal(
      '<div class="fav-modal-head"><h3>添加自定义链接</h3>' +
      '<button class="sheet-x" type="button" data-modal-close aria-label="关闭">&#10005;</button></div>' +
      '<div class="fav-form">' +
      '<input id="cfTitle" type="text" placeholder="名称" autocomplete="off">' +
      '<input id="cfUrl" type="url" placeholder="网址（https://…）" autocomplete="off" inputmode="url">' +
      '<input id="cfFolder" type="text" placeholder="分类（可不填，默认 自定义）" autocomplete="off">' +
      '</div>' +
      '<div class="fav-modal-btns">' +
      '<button type="button" data-modal-close>取消</button>' +
      '<button type="button" class="primary" id="cfGo">添加</button>' +
      '</div>');
    bindModalClose(m);
    var go = m.querySelector('#cfGo');
    if (go) go.addEventListener('click', function () {
      var u = (m.querySelector('#cfUrl').value || '').trim();
      if (!u) { alert('请填写网址'); return; }
      addCustomFav(m.querySelector('#cfTitle').value, u, m.querySelector('#cfFolder').value);
      closeFavModal();
      state.shown = 0;
      render(true);
    });
  }

  function exportFav() {
    ensureFull(function () {
      var items = favItems();
      if (!items.length) { alert('还没有收藏，先收藏几条再导出'); return; }
      var btns = FAV_FMTS.map(function (f) {
        return '<button class="fav-fmt" type="button" data-fmt="' + f[0] + '"><b>' + esc(f[1]) + '</b><span>' + esc(f[2]) + '</span></button>';
      }).join('');
      var m = favModal(
        '<div class="fav-modal-head"><h3>导出收藏（' + items.length + ' 条）</h3>' +
        '<button class="sheet-x" type="button" data-modal-close aria-label="关闭">&#10005;</button></div>' +
        '<div class="fav-fmts">' + btns + '</div>');
      bindModalClose(m);
      var bs = m.querySelectorAll('.fav-fmt');
      for (var i = 0; i < bs.length; i++) {
        bs[i].addEventListener('click', function () {
          doExportFav(this.getAttribute('data-fmt'), items);
          closeFavModal();
        });
      }
    });
  }

  function normUrl(u) {
    try {
      var x = new URL(u);
      var host = x.hostname.toLowerCase().replace(/^www\./, '');
      var path = x.pathname.replace(/\/+$/, '');
      return host + path + (x.search || '');
    } catch (e) {
      return String(u || '').trim().toLowerCase();
    }
  }

  function shortUrl(u) {
    try {
      var x = new URL(u);
      return x.hostname.toLowerCase().replace(/^www\./, '') + x.pathname.replace(/\/+$/, '');
    } catch (e) {
      return normUrl(u);
    }
  }

  var URLIDX = null;
  function urlIndex() {
    if (URLIDX && URLIDX.n === DATA.length) return URLIDX;
    var exact = new Map(), short = new Map();
    DATA.forEach(function (it) {
      if (!it.url) return;
      exact.set(normUrl(it.url), it.id);
      if (!short.has(shortUrl(it.url))) short.set(shortUrl(it.url), it.id);
    });
    URLIDX = { n: DATA.length, exact: exact, short: short };
    return URLIDX;
  }

  function parseBookmarkHtml(t) {
    try {
      var doc = new DOMParser().parseFromString(t, 'text/html');
      var as = doc.querySelectorAll('a[href]');
      var out = [];
      for (var i = 0; i < as.length; i++) {
        var u = as[i].getAttribute('href') || '';
        if (!/^https?:\/\//i.test(u)) continue;
        out.push({ title: (as[i].textContent || '').trim() || u, url: u });
      }
      return out;
    } catch (e) { return []; }
  }

  function parseXbel(t) {
    try {
      var doc = new DOMParser().parseFromString(t, 'application/xml');
      var bs = doc.getElementsByTagName('bookmark');
      var out = [];
      for (var i = 0; i < bs.length; i++) {
        var href = bs[i].getAttribute('href') || '';
        if (!/^https?:\/\//i.test(href)) continue;
        var tt = bs[i].getElementsByTagName('title')[0];
        out.push({ title: (tt && tt.textContent || '').trim() || href, url: href });
      }
      return out;
    } catch (e) { return []; }
  }

  function parseCsvRows(text) {
    var rows = [], row = [], cur = '', q = false;
    for (var i = 0; i < text.length; i++) {
      var ch = text.charAt(i);
      if (q) {
        if (ch === '"') {
          if (text.charAt(i + 1) === '"') { cur += '"'; i++; } else q = false;
        } else cur += ch;
      } else if (ch === '"') q = true;
      else if (ch === ',') { row.push(cur); cur = ''; }
      else if (ch === '\n' || ch === '\r') {
        if (ch === '\r' && text.charAt(i + 1) === '\n') i++;
        row.push(cur); cur = '';
        if (row.length > 1 || row[0] !== '') rows.push(row);
        row = [];
      } else cur += ch;
    }
    if (cur !== '' || row.length) { row.push(cur); rows.push(row); }
    return rows;
  }

  function parseCsvEntries(text) {
    var rows = parseCsvRows(text);
    if (!rows.length) return [];
    var h = rows[0].map(function (s) { return String(s).trim().toLowerCase(); });
    function find(names) {
      for (var i = 0; i < h.length; i++) if (names.indexOf(h[i]) >= 0) return i;
      return -1;
    }
    var iu = find(['url', 'href', 'link', '网址', '链接']);
    var it = find(['title', 'name', '标题', '名称']);
    var body = rows;
    if (iu >= 0) {
      body = rows.slice(1);
    } else {
      iu = -1;
      for (var c = 0; c < rows[0].length && iu < 0; c++) {
        if (/^https?:\/\//i.test(String(rows[0][c]).trim())) iu = c;
      }
      if (iu < 0) return [];
      it = iu > 0 ? 0 : -1;
    }
    var out = [];
    body.forEach(function (r) {
      var u = String(r[iu] == null ? '' : r[iu]).trim();
      if (!/^https?:\/\//i.test(u)) return;
      var t = it >= 0 && r[it] ? String(r[it]).trim() : u;
      out.push({ title: t, url: u });
    });
    return out;
  }

  function parseJsonImport(j) {
    if (Array.isArray(j) && j.every(function (x) { return typeof x === 'string'; })) {
      return { kind: '收藏 ID 列表', ids: j, entries: [] };
    }
    var entries = [];
    (function walk(o) {
      if (!o || typeof o !== 'object') return;
      if (Array.isArray(o)) { o.forEach(walk); return; }
      if (typeof o.url === 'string' && /^https?:\/\//i.test(o.url)) {
        entries.push({ title: (o.title || o.name || o.url), url: o.url });
      }
      Object.keys(o).forEach(function (k) { if (o[k] && typeof o[k] === 'object') walk(o[k]); });
    })(j);
    var ids = (j && !Array.isArray(j) && Array.isArray(j.ids)) ? j.ids : [];
    if (!entries.length && !ids.length) return { kind: 'JSON', error: '没有找到可导入的书签（需要含 url 的条目或 ids）' };
    return { kind: 'JSON 书签', ids: entries.length ? [] : ids, entries: entries };
  }

  function parseImportText(text) {
    var t = String(text || '').replace(/^\uFEFF/, '').trim();
    if (!t) return { kind: '', error: '文件是空的' };
    if (t.charAt(0) === '<') {
      if (/<xbel[\s>]/i.test(t)) return { kind: 'XBEL', ids: [], entries: parseXbel(t) };
      return { kind: '浏览器书签 HTML', ids: [], entries: parseBookmarkHtml(t) };
    }
    if (t.charAt(0) === '{' || t.charAt(0) === '[') {
      var j;
      try { j = JSON.parse(t); } catch (e) { return { kind: '', error: '不是有效的 JSON 文件' }; }
      return parseJsonImport(j);
    }
    return { kind: 'CSV', ids: [], entries: parseCsvEntries(t) };
  }

  function matchImport(parsed) {
    var add = [], addSet = {}, dup = 0, unmatched = [], seen = {};
    var idx = urlIndex();
    function pushAdd(id) {
      if (addSet[id]) return;
      addSet[id] = 1;
      add.push(id);
    }
    (parsed.ids || []).forEach(function (id) {
      if (typeof id !== 'string' || !id || seen['i:' + id]) return;
      seen['i:' + id] = 1;
      if (!byId(id)) { unmatched.push({ title: id, url: '' }); return; }
      if (favs.has(id)) { dup++; return; }
      pushAdd(id);
    });
    (parsed.entries || []).forEach(function (en) {
      var key = shortUrl(en.url);
      if (!key || seen['u:' + key]) return;
      seen['u:' + key] = 1;
      var id = idx.exact.get(normUrl(en.url)) || idx.short.get(key) || null;
      if (!id) { unmatched.push(en); return; }
      if (favs.has(id)) { dup++; return; }
      pushAdd(id);
    });
    return { add: add, dup: dup, unmatched: unmatched };
  }

  function importFav(file) {
    var fr = new FileReader();
    fr.onload = function () {
      var parsed = parseImportText(fr.result);
      if (parsed.error) { alert('导入失败：' + parsed.error); return; }
      ensureFull(function () {
        var res = matchImport(parsed);
        var total = (parsed.ids || []).length + (parsed.entries || []).length;
        var sample = res.unmatched.slice(0, 6).map(function (x) {
          return '<li>' + esc(x.title || '') + (x.url ? ' <span>' + esc(x.url) + '</span>' : '') + '</li>';
        }).join('');
        var extra = res.unmatched.filter(function (x) { return x.url; });
        var m = favModal(
          '<div class="fav-modal-head"><h3>导入预览</h3>' +
          '<button class="sheet-x" type="button" data-modal-close aria-label="关闭">&#10005;</button></div>' +
          '<div class="fav-sum">' +
          '<p>文件：' + esc(file.name || '') + ' · 格式：' + esc(parsed.kind || '未知') + '</p>' +
          '<p>识别到 <b>' + total + '</b> 条：可加入收藏 <b>' + res.add.length + '</b> 条，已在收藏中跳过 ' + res.dup +
          ' 条，站内没有收录 ' + res.unmatched.length + ' 条。</p>' +
          (sample ? '<div class="fav-unm"><div>站内没有收录的（最多列 6 条）：</div><ul>' + sample + '</ul></div>' : '') +
          (extra.length ? '<label class="fav-chk"><input type="checkbox" id="favImportExtra" checked> 站内没有的也加入为自定义链接（' + extra.length + ' 条）</label>' : '') +
          '</div>' +
          '<div class="fav-modal-btns">' +
          '<button type="button" data-modal-close>取消</button>' +
          '<button type="button" class="primary" id="favImportGo"' + ((res.add.length || extra.length) ? '' : ' disabled') + '>确认导入 ' + res.add.length + ' 条</button>' +
          '</div>');
        bindModalClose(m);
        var go = m.querySelector('#favImportGo');
        if (go) go.addEventListener('click', function () {
          res.add.forEach(function (id) { favs.add(id); });
          var ck = m.querySelector('#favImportExtra');
          var nCustom = 0;
          if (ck && ck.checked) {
            extra.forEach(function (x) { if (addCustomFav(x.title, x.url, '自定义')) nCustom++; });
          }
          saveFav();
          state.shown = 0;
          render(true);
          closeFavModal();
          alert('导入完成：新增 ' + res.add.length + ' 条' + (nCustom ? '，自定义链接 ' + nCustom + ' 条' : '') +
            (res.unmatched.length ? '（站内没有收录 ' + res.unmatched.length + ' 条）' : '') + '，当前共 ' + favs.size + ' 条收藏');
        });
      });
    };
    fr.onerror = function () { alert('读取文件失败'); };
    fr.readAsText(file);
  }

  function toggleFav(id, el) {
    if (favs.has(id)) {
      favs.delete(id);
      favCustom = favCustom.filter(function (c) { return c.id !== id; });
    } else favs.add(id);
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
      (it.alt && it.alt.length ? '<div class="sheet-alt"><span class="alt-k">镜像 / 备用入口（' + it.alt.length + '）</span>' +
        it.alt.map(function (a) {
          return '<a href="' + esc(a.url) + '" target="_blank" rel="noopener nofollow" title="' + esc(a.note || a.name || a.url) + '">' +
            esc(a.name || a.url) + '</a>' + (a.note ? '<span class="alt-n">' + esc(a.note) + '</span>' : '');
        }).join('') + '</div>' : '') +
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

  /* 排序加权：近 7 天「硬故障」（env/server_error/other/dead）0 天 +4、1 天 0、≥2 天 −10；blocked 不计 */
  function healthAdj(id) {
    var n = (HEALTHSC && HEALTHSC.hard && HEALTHSC.hard[id]) || 0;
    return n === 0 ? 4 : (n === 1 ? 0 : -10);
  }
  function effW(it) { return (it.weight || 0) + healthAdj(it.id); }
  /* 列表排序：dead 沉底 → 有效权重降序（稳定排序，同分保持原顺序） */
  function byRank(a, b) {
    var da = a.status === 'dead' ? 1 : 0, db = b.status === 'dead' ? 1 : 0;
    if (da !== db) return da - db;
    return effW(b) - effW(a);
  }

  /* 巡检确认失效（status==='dead'）的条目沉底；其余保持原顺序（稳定） */
  function deadLast(arr) {
    if (!arr || arr.length < 2) return arr;
    var live = [], dead = [];
    for (var i = 0; i < arr.length; i++) (arr[i].status === 'dead' ? dead : live).push(arr[i]);
    return dead.length ? live.concat(dead) : arr;
  }

  function filtered() {
    var q = state.q.trim().toLowerCase();
    // 最近新增：按 id 序号倒序，取前 60 条，不受分类与标签限制
    if (state.view === 'new' && !q) {
      return deadLast(DATA.slice().sort(function (a, b) { return idNum(b.id) - idNum(a.id); }).slice(0, 60));
    }
    var src = DATA;
    if (state.view === 'fav') {
      var extra = [];
      favs.forEach(function (id) {
        if (byId(id)) return;
        var c = customById(id);
        if (c) extra.push(customAsItem(c));
      });
      if (extra.length) src = extra.concat(DATA);
    }
    var out = src.filter(function (it) {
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
        return effW(b) - effW(a);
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
    } else if (state.view !== 'fav' && state.view !== 'new') {
      // 分类浏览 / 标签 / 只看可达：统一按「有效权重」排（原来直接沿用 links.json 的顺序）
      out.sort(byRank);
    }
    return deadLast(out);
  }

  /* ---------- 渲染 ---------- */
  function cardHTML(it, i) {
    var hs = (HEALTH && HEALTH.r && HEALTH.r[it.id]) || '';
    var isDead = it.status === 'dead' || hs === 'dead';
    // 境外巡检未通过的轻量角标（dead 另有「已失效」+ 沉底）；国内网络未必打不开，只做提示
    var warn = '';
    if (!isDead && it.flag === 'img') warn = '<span class="tag-warn" title="该条目地址直接指向一张图片（原帖以截图呈现），点开只会打开图片文件">图片直链</span>';
    else if (!isDead && hs === 'blocked') warn = '<span class="tag-warn" title="境外节点访问被目标站拦截（反爬或需登录），国内网络可能可以正常访问">境外被拦</span>';
    else if (!isDead && hs === 'env') warn = '<span class="tag-warn" title="境外巡检环境连不通，不代表国内打不开">环境不通</span>';
    if (it.alt && it.alt.length) {
      warn += '<span class="tag-mir" title="同一站点还有 ' + it.alt.length + ' 个镜像 / 备用入口，点开可看">＋' + it.alt.length + ' 镜像</span>';
    }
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
      '<button class="star' + (favs.has(it.id) ? ' on' : '') + '" data-fav="' + it.id + '" type="button" aria-label="' + esc('收藏 ' + it.name) + '">★</button>';
    return '<a class="card' + (isDead ? ' is-dead' : '') + '" href="' + href + '" data-id="' + it.id + '"' +
      (it._ext ? ' target="_blank" rel="noopener"' : '') + ' ' +
      'style="animation-delay:' + Math.min(i * 8, 160) + 'ms" title="' + esc(it.name) + '">' +
      '<span class="ico-box">' + ico + '</span>' +
      '<span class="meta"><span class="nm">' + esc(it.name) + (isDead ? '<span class="tag-dead">已失效</span>' : warn) + '</span>' + ds + '</span>' + star +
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
        '<button class="fav-act" id="addFavBtn" type="button">&#65291; 添加链接</button>' +
        '<span class="fav-tip">收藏存在本机浏览器，换设备用导出 / 导入搬过去（支持 Snug / 浏览器书签 HTML、JSON、CSV、XBEL）</span></div>';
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
        return effW(b) - effW(a);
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
      arr.sort(byRank);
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
  var DATA_VER = '88ea26443b';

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
      if (t.closest && t.closest('#addFavBtn')) { addCustomModal(); return; }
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
      // 预取全量数据（links.json 约 440KB gz）：用户点搜索框时就开始拉，打完字不必再等
      if (!FULL) ensureFull();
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
    var _hg = 0, _hs = 0;
    function afterHealth() {
      if (!(_hg && _hs)) return;
      if (state.view !== 'fav' && !state.q.trim()) {
        if (HEALTH && HEALTH.r) renderTagBar();
        // 巡检数据晚于首屏到达：默认视图补一次渲染（角标 + 排序加权）
        if (state.view === 'all' && state.cat === 'all' && !state.tags.length && !state.okOnly) render(true);
      }
    }
    fetch('data/health-lite.json?d=' + hd, { cache: 'default' })
      .then(function (r) { return r.json(); })
      .then(function (h) {
        HEALTH = h || null;
        var hu = $('#hupd'); if (hu) hu.textContent = (HEALTH && HEALTH.at ? String(HEALTH.at).slice(0, 10) : '—');
        var st = $('#stat');
        if (st && state.view === 'all' && !state.q.trim()) {
          st.textContent = '收录 ' + (FULL ? DATA.length : TOTAL) + ' 个站点，按分类整理' + healthLine();
        }
        _hg = 1; afterHealth();
      })
      .catch(function () { _hg = 1; afterHealth(); });
    fetch('data/health-score.json?d=' + hd, { cache: 'default' })
      .then(function (r) { return r.json(); })
      .then(function (s) { HEALTHSC = s || null; _hs = 1; afterHealth(); })
      .catch(function () { _hs = 1; afterHealth(); });
    fetch('data/topics.json?v=' + DATA_VER, { cache: 'default' })
      .then(function (r) { return r.json(); })
      .then(function (t) { TOPICS = (t && t.items) || []; })
      .catch(function () {});
    // 巡检公告（Announcements 信封格式，App 也读同一份）：首页页脚「巡检动态」直接显示
    fetch('data/announcements.json?d=' + hd, { cache: 'default' })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        var list = (j && j.data && j.data.list) || [];
        var box = $('#annBody'), wrap = $('#annBox');
        if (!box) return;
        if (!list.length) { if (wrap) wrap.style.display = 'none'; return; }
        var html = '';
        list.slice(0, 3).forEach(function (a) {
          var pd = String(a.publishAt || a.createdAt || '').slice(0, 10);
          html += '<div class="ann-item"><b>' + esc(a.title || '') + '</b>' +
            (pd ? '<span class="ann-date">' + esc(pd) + '</span>' : '') +
            '<div>' + esc(a.content || a.summary || '') + '</div></div>';
        });
        box.innerHTML = html;
      })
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
      // 浏览器地址栏搜索（opensearch.xml 的 ?q=）直接带入关键词
      try {
        var qParam = new URLSearchParams(location.search).get('q');
        if (qParam) {
          state.q = qParam; state.cat = 'all'; state.view = 'all';
          var qi = $('#q'); if (qi) qi.value = qParam;
          var qc = $('#clearBtn'); if (qc) qc.hidden = false;
        }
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
