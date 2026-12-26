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
      '<button type="button" id="edImport">导入修改 JSON</button>' +
      '<button type="button" id="edReset">恢复默认</button>' +
      '<button type="button" id="edSave" class="primary">保存</button>' +
      '</div>' +
      '<div class="ed-imp" id="edImpBox" style="display:none">' +
      '<label>粘贴修改 JSON，或选择之前导出的 .json 文件<textarea id="edImpText" rows="3" placeholder=\'{"v":1,"app":"xuetong-nav","items":{...}}\'></textarea></label>' +
      '<input type="file" id="edImpFile" accept=".json,application/json">' +
      '<div class="ed-ops">' +
      '<button type="button" id="edImpCancel">取消</button>' +
      '<button type="button" id="edImpDo" class="primary">合并导入</button>' +
      '</div>' +
      '<p class="ed-tip">按条目 id 合并到本机（同 id 以导入的为准），不会删除本机已有的其他修改。</p>' +
      '<p class="ed-tip" id="edImpMsg"></p>' +
      '</div>' +
      '<p class="ed-tip">修改只在本机浏览器生效；点复制修改 JSON 发给站长可回写站点数据，换设备时用导入修改 JSON 恢复。</p>' +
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

    /* 导入：把之前导出的修改 JSON 合并回本机（换设备 / 清缓存后恢复用） */
    var impBox = mask.querySelector('#edImpBox');
    var impMsg = mask.querySelector('#edImpMsg');
    mask.querySelector('#edImport').addEventListener('click', function () {
      impBox.style.display = (impBox.style.display === 'none' || !impBox.style.display) ? 'block' : 'none';
    });
    mask.querySelector('#edImpCancel').addEventListener('click', function () {
      impBox.style.display = 'none';
      impMsg.textContent = '';
    });
    mask.querySelector('#edImpFile').addEventListener('change', function () {
      var f = this.files && this.files[0];
      if (!f) return;
      var fr = new FileReader();
      fr.onload = function () { mask.querySelector('#edImpText').value = String(fr.result || ''); };
      fr.readAsText(f);
    });
    mask.querySelector('#edImpDo').addEventListener('click', function () {
      var txt = (mask.querySelector('#edImpText').value || '').trim();
      if (!txt) { impMsg.textContent = '请先粘贴 JSON 或选择文件'; return; }
      var parsed;
      try { parsed = JSON.parse(txt); } catch (e) { impMsg.textContent = '不是有效的 JSON：' + e.message; return; }
      var n = mergeImported(parsed);
      if (!n) { impMsg.textContent = '没找到可导入的条目（需要 items 对象或 {id: {...}}）'; return; }
      var all = loadAll();
      if (all[id]) apply(all[id]);
      close();
      toast('已导入 ' + n + ' 条修改');
    });
  }

  /* 导入格式兼容三种：导出原样 {v,app,items:{id:{...}}}、裸 {id:{...}}、[{id,...},...] */
  function mergeImported(o) {
    if (!o || typeof o !== 'object') return 0;
    var items = null;
    if (o.items && typeof o.items === 'object' && !Array.isArray(o.items)) {
      items = o.items;
    } else if (Array.isArray(o)) {
      items = {};
      o.forEach(function (it) { if (it && typeof it === 'object' && it.id) items[String(it.id)] = it; });
    } else {
      items = {};
      Object.keys(o).forEach(function (k) {
        var v = o[k];
        if (v && typeof v === 'object' && !Array.isArray(v) && (v.name || v.desc || v.tags || v.long)) items[k] = v;
      });
    }
    var all = loadAll(), n = 0;
    Object.keys(items || {}).forEach(function (k) {
      var v = items[k];
      if (!v || typeof v !== 'object') return;
      var tags = Array.isArray(v.tags) ? v.tags : (typeof v.tags === 'string' ? v.tags.split(/[，,、\s]+/) : []);
      var long = Array.isArray(v.long) ? v.long : (typeof v.long === 'string' ? v.long.split(/\n+/) : []);
      var rec = {
        name: typeof v.name === 'string' ? v.name.trim() : '',
        desc: typeof v.desc === 'string' ? v.desc.trim() : '',
        tags: tags.map(function (s) { return String(s).trim(); }).filter(Boolean),
        long: long.map(function (s) { return String(s).trim(); }).filter(Boolean)
      };
      if (!rec.name && !rec.desc && !rec.tags.length && !rec.long.length) return;
      all[k] = rec;
      n++;
    });
    if (n) saveAll(all);
    return n;
  }

  function toast(msg) {
    var d = document.createElement('div');
    d.textContent = msg;
    d.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:rgba(20,20,20,.88);color:#fff;padding:8px 14px;border-radius:18px;font-size:13px;z-index:300;max-width:80vw;text-align:center';
    document.body.appendChild(d);
    setTimeout(function () { if (d.parentNode) d.parentNode.removeChild(d); }, 2600);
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
