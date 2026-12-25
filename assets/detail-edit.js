/* 学通资源导航 - 详情页本机编辑（s/<id>.html）
 * 改动保存在本机浏览器 localStorage（nav_edits_v1）；可复制 JSON 交回站长回写站点数据。 */
(function () {
  'use strict';
  var KEY = 'nav_edits_v1';
  var btn = document.getElementById('editBtn');
  if (!btn) return;
  var id = btn.getAttribute('data-id') || '';
  if (!id) return;

  function loadAll() {
    try {
      var o = JSON.parse(localStorage.getItem(KEY) || '{}');
      return (o && typeof o === 'object' && !Array.isArray(o)) ? o : {};
    } catch (e) { return {}; }
  }
  function saveAll(o) { try { localStorage.setItem(KEY, JSON.stringify(o)); } catch (e) {} }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (m) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m];
    });
  }

  function current() {
    var h1 = document.querySelector('h1');
    var desc = document.querySelector('.desc');
    var longEl = document.querySelector('.long');
    var tgEls = document.querySelectorAll('.tgs .tg');
    var tags = [];
    for (var i = 0; i < tgEls.length; i++) {
      var t = (tgEls[i].textContent || '').trim();
      if (t && t !== '未标注') tags.push(t);
    }
    var long = [];
    if (longEl) {
      var ps = longEl.querySelectorAll('p');
      for (var j = 0; j < ps.length; j++) long.push((ps[j].textContent || '').trim());
    }
    return {
      name: h1 ? (h1.textContent || '').trim() : '',
      desc: desc ? (desc.textContent || '').trim() : '',
      tags: tags,
      long: long
    };
  }

  function apply(e) {
    if (!e) return;
    var h1 = document.querySelector('h1');
    if (h1 && e.name) h1.textContent = e.name;
    var desc = document.querySelector('.desc');
    if (desc && typeof e.desc === 'string') desc.textContent = e.desc;
    if (Array.isArray(e.tags)) {
      var tg = document.querySelector('.tgs');
      if (tg) {
        tg.innerHTML = e.tags.length
          ? e.tags.map(function (t) { return '<span class="tg tg-neutral">' + esc(t) + '</span>'; }).join('')
          : '<span class="tg tg-none">未标注</span>';
      }
    }
    if (Array.isArray(e.long) && e.long.length) {
      var longEl = document.querySelector('.long');
      if (!longEl) {
        longEl = document.createElement('div');
        longEl.className = 'long';
        if (desc && desc.parentNode) desc.parentNode.insertBefore(longEl, desc.nextSibling);
      }
      longEl.innerHTML = e.long.map(function (p) { return '<p>' + esc(p) + '</p>'; }).join('');
    }
  }

  function openEditor() {
    var all = loadAll();
    var cur = all[id] || current();
    var mask = document.createElement('div');
    mask.className = 'ed-mask';
    mask.innerHTML =
      '<div class="ed-box" role="dialog" aria-modal="true">' +
      '<div class="ed-head"><b>编辑详情（只保存在本机）</b>' +
      '<button type="button" class="ed-x" id="edClose" aria-label="关闭">&#10005;</button></div>' +
      '<label>名称<input id="edName" type="text"></label>' +
      '<label>简介<textarea id="edDesc" rows="3"></textarea></label>' +
      '<label>标签（逗号分隔）<input id="edTags" type="text"></label>' +
      '<label>长介绍（每行一段）<textarea id="edLong" rows="4"></textarea></label>' +
      '<div class="ed-ops">' +
      '<button type="button" id="edExport">复制修改 JSON</button>' +
      '<button type="button" id="edReset">恢复默认</button>' +
      '<button type="button" id="edSave" class="primary">保存</button>' +
      '</div>' +
      '<p class="ed-tip">修改只在本机浏览器生效；点复制修改 JSON 发给站长可回写站点数据。</p>' +
      '</div>';
    document.body.appendChild(mask);
    mask.querySelector('#edName').value = cur.name || '';
    mask.querySelector('#edDesc').value = cur.desc || '';
    mask.querySelector('#edTags').value = (cur.tags || []).join('，');
    mask.querySelector('#edLong').value = (cur.long || []).join('\n');

    function close() { if (mask.parentNode) mask.parentNode.removeChild(mask); }
    mask.addEventListener('click', function (ev) { if (ev.target === mask) close(); });
    mask.querySelector('#edClose').addEventListener('click', close);
    mask.querySelector('#edSave').addEventListener('click', function () {
      var tags = mask.querySelector('#edTags').value.split(/[，,、\s]+/)
        .map(function (s) { return s.trim(); }).filter(Boolean);
      var long = mask.querySelector('#edLong').value.split('\n')
        .map(function (s) { return s.trim(); }).filter(Boolean);
      var all2 = loadAll();
      all2[id] = {
        name: mask.querySelector('#edName').value.trim(),
        desc: mask.querySelector('#edDesc').value.trim(),
        tags: tags,
        long: long
      };
      saveAll(all2);
      apply(all2[id]);
      close();
    });
    mask.querySelector('#edReset').addEventListener('click', function () {
      var all3 = loadAll();
      delete all3[id];
      saveAll(all3);
      try { location.reload(); } catch (e) {}
    });
    mask.querySelector('#edExport').addEventListener('click', function () {
      var all4 = loadAll();
      var json = JSON.stringify({ v: 1, app: 'xuetong-nav', items: all4 }, null, 2);
      var done = function () {
        var b = mask.querySelector('#edExport');
        var o = b.textContent;
        b.textContent = '已复制';
        setTimeout(function () { b.textContent = o; }, 1500);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(json).then(done, done);
      } else {
        var ta = document.createElement('textarea');
        ta.value = json;
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand('copy'); } catch (e) {}
        document.body.removeChild(ta);
        done();
      }
    });
  }

  var saved = loadAll()[id];
  if (saved) apply(saved);
  btn.addEventListener('click', openEditor);

  /* 巡检近 N 天状态：在「巡检」一行追加「· 近 N 天 X/N 正常」（读 data/health-history.json） */
  (function () {
    var hv = document.querySelector('[data-hid]');
    if (!hv || !window.fetch) return;
    var d = new Date();
    var kk = '' + d.getFullYear() + ('0' + (d.getMonth() + 1)).slice(-2) + ('0' + d.getDate()).slice(-2);
    fetch('../data/health-history.json?d=' + kk, { cache: 'default' })
      .then(function (r) { return r.json(); })
      .then(function (h) {
        var ds = (h && h.days) || [];
        if (!ds.length) return;
        var id = hv.getAttribute('data-hid'), ok = 0;
        ds.forEach(function (x) { var b = x.bad || {}; if (!Object.prototype.hasOwnProperty.call(b, id)) ok++; });
        var txt = ' · 近 ' + ds.length + ' 天 ' + ok + '/' + ds.length + ' 正常';
        var tries = 0;
        var timer = setInterval(function () {
          if (hv.textContent.indexOf('读取中') < 0) {
            clearInterval(timer);
            if (hv.textContent.indexOf('近 ') < 0) hv.textContent += txt;
          } else if (++tries > 100) { clearInterval(timer); }
        }, 100);
      })
      .catch(function () {});
  })();
})();
