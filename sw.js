/* 学通资源导航 Service Worker
   策略：
   - HTML 请求：网络优先，失败回退缓存，再失败回退 offline.html
   - 静态资源与数据：先给缓存、后台更新（stale-while-revalidate）
   改版时只需改 VERSION，激活阶段会清掉旧缓存。
*/
var VERSION = '88ea26443b'; // 必须与 index.html 里 assets/app.js?v= 保持一致，否则预缓存的 URL 与页面实际请求对不上
var CACHE = 'xuetong-' + VERSION + '-shell';
var RUNTIME = 'xuetong-' + VERSION + '-runtime';
var MAX_RUNTIME = 60;

var SHELL = [
  './',
  'index.html',
  'offline.html',
  'assets/style.css',
  'assets/detail.css',
  'assets/app.js?v=' + VERSION,
  'data/home.json?v=' + VERSION,
  'data/cats.json?v=' + VERSION,
  'data/books.json',   // 书库页 fetch('data/books.json') 不带版本参数，缓存键要一致（VERSION 变时缓存名本身会换）
  'data/topics.json?v=' + VERSION,
  'data/linkers.json',
  'manifest.webmanifest',
  'icons/app-192.png',
  'icons/app-512.png'
];

self.addEventListener('install', function (e) {
  e.waitUntil(
    caches.open(CACHE).then(function (c) {
      return Promise.all(SHELL.map(function (u) {
        return c.add(new Request(u, { cache: 'reload' })).catch(function () {});
      }));
    }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (k) {
        if (k.indexOf('xuetong-') === 0 && k.indexOf(VERSION) < 0) return caches.delete(k);
      }));
    }).then(function () { return self.clients.claim(); })
  );
});

function isHTML(req) {
  return req.mode === 'navigate' || (req.headers.get('accept') || '').indexOf('text/html') > -1;
}

function trimRuntime() {
  caches.open(RUNTIME).then(function (c) {
    c.keys().then(function (keys) {
      // 固定 URL 的数据 JSON（links.json 2MB 级、books.json、topics.json 等）不参与淘汰 ——
      // 被图标挤出缓存的话，用户回分类/搜索要重新下载。
      // 但带日戳的（health-lite.json?d=YYYYMMDD、health-history.json?d=）每天一个新 URL，
      // 绝不能豁免，否则一年攒几十 MB —— 它们按 MAX_RUNTIME 正常 FIFO 淘汰。
      var DATA_KEEP = /\/data\/(links|books|topics|home|cats|linkers|security|security-cats|sec_index|longdesc|bodies)\.json(\?|$)/;
      var rest = keys.filter(function (k) { return !DATA_KEEP.test(k.url); });
      if (rest.length <= MAX_RUNTIME) return;
      var drop = rest.slice(0, rest.length - MAX_RUNTIME);
      drop.forEach(function (k) { c.delete(k); });
    });
  });
}

self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  if (url.origin !== location.origin) return;   // 第三方请求不接管

  if (isHTML(req)) {
    e.respondWith(
      fetch(req).then(function (res) {
        // 只缓存成功响应：404/5xx 一旦写进缓存，用户以后每次打开都是那张错误页
        if (res.ok) {
          var copy = res.clone();
          e.waitUntil(caches.open(RUNTIME).then(function (c) {
            return c.put(req, copy).then(trimRuntime);
          }));
        }
        return res;
      }).catch(function () {
        return caches.match(req).then(function (hit) {
          return hit || caches.match('offline.html') || caches.match('./offline.html');
        });
      })
    );
    return;
  }

  e.respondWith(
    caches.match(req).then(function (hit) {
      var net = fetch(req).then(function (res) {
        if (res && res.status === 200) {
          var copy = res.clone();
          // 写盘并进 net 这条链，等它写完再返回响应
          return caches.open(RUNTIME).then(function (c) {
            return c.put(req, copy).then(trimRuntime);
          }).then(function () { return res; });
        }
        return res;
      }).catch(function () { return hit; });
      if (hit) {
        // 命中缓存：立刻返回旧内容，同时把「拉取 + 写盘」整条链挂进生命周期。
        // 此刻 respondWith 还没 settle，属于事件分发期间，waitUntil 合法；
        // 若挪到 fetch 的 then 里再调，事件早已结束，会抛 InvalidStateError
        // 并被下面的 catch 吞掉 —— 表现为后台更新静默失效（CSS 这类不带
        // 版本号的资源就永远不更新）。
        e.waitUntil(net);
        return hit;
      }
      return net;
    })
  );
});
