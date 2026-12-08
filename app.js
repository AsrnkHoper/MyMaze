/* 《灯塔》· 1917 —— 纯网页互动叙事引擎
 *
 * 这版是"取消靶场属性"的纯净版：
 *   没有服务端、没有会话、没有哈希路径、没有 flag、没有限速、没有日志、没有沙箱。
 *   只有一个剧情状态机 + 一份 localStorage 存档。
 *
 * 不可逆：抉择一旦点击即写入存档并推进，没有回退按钮；重开需明确确认。
 */
(function () {
  'use strict';

  var S = window.STORY;
  var BEATS = S.BEATS, ENDINGS = S.ENDINGS, TIMELINES = S.TIMELINES, KEY_CHOICES = S.KEY_CHOICES;
  var IDX = {};
  BEATS.forEach(function (b, i) { IDX[b.id] = i; });

  var SAVE_KEY = 'mymaze.lighthouse.v1';
  var stage = document.getElementById('stage');
  var bar = document.querySelector('#trace i');

  /* ================= 状态 ================= */

  var st = null;

  function newState() {
    return { i: 0, choices: {}, decisions: [], startTs: Date.now(), sealed: null, ending: null, tname: null };
  }

  function load() {
    try {
      var o = JSON.parse(localStorage.getItem(SAVE_KEY) || 'null');
      if (!o || typeof o.i !== 'number' || o.i < 0 || o.i > BEATS.length) return null;
      if (!o.choices) o.choices = {};
      if (!o.decisions) o.decisions = [];
      if (!o.startTs) o.startTs = Date.now();
      return o;
    } catch (e) { return null; }
  }

  function save() {
    try { localStorage.setItem(SAVE_KEY, JSON.stringify(st)); } catch (e) { /* 隐私模式：无存档也能玩 */ }
  }

  function wipe() {
    try { localStorage.removeItem(SAVE_KEY); } catch (e) { /* ignore */ }
  }

  /* ================= 剧情逻辑 ================= */

  // 'K4:A' / 'K4:A&K5:B' / '_'
  function segMatch(cond, choices) {
    if (cond === '_') return true;
    var parts = cond.split('&');
    for (var i = 0; i < parts.length; i++) {
      var c = parts[i].indexOf(':');
      if (c < 0) return false;
      if (choices[parts[i].slice(0, c)] !== parts[i].slice(c + 1)) return false;
    }
    return true;
  }

  function nextIdx(cur) {
    var b = BEATS[cur], nm = b.next_map, k, t;
    if (nm) {
      for (k in nm) {
        if (k === '_' || segMatch(k, st.choices)) {
          t = nm[k];
          if (t === '__end__') return BEATS.length;
          return Object.prototype.hasOwnProperty.call(IDX, t) ? IDX[t] : cur + 1;
        }
      }
    }
    return cur + 1;
  }

  function endingKey(choices) {
    var cnt = { '善': 0, '安': 0, '错': 0 };
    for (var i = 0; i < KEY_CHOICES.length; i++) {
      var k = KEY_CHOICES[i], opt = choices[k];
      if (!opt) return 'plain';
      var side = null;
      for (var j = 0; j < BEATS.length; j++) {
        var ch = BEATS[j].choice;
        if (ch && ch.id === k) {
          for (var m = 0; m < ch.options.length; m++) {
            if (ch.options[m].id === opt) { side = ch.options[m].side; break; }
          }
          break;
        }
      }
      if (side && cnt[side] !== undefined) cnt[side]++;
    }
    if (cnt['善'] === 6) return 'full';
    if (cnt['善'] >= 3) return 'miss';
    if (cnt['善'] >= 2) return 'vain';
    return 'plain';
  }

  function timelineOf(choices) {
    var k1 = choices.K1 || 'A';
    var k4 = choices.K4 || 'B';
    var k5 = (choices.K5 === 'A' || choices.K5 === 'B') ? '沉' : '活';
    var key = k1 + '|' + k4 + '|' + k5;
    if (TIMELINES[key]) return TIMELINES[key];
    if (k1 === 'B') return TIMELINES['B|B|' + k5] || ['海角的灯', ''];
    return ['错位的夜', '你们隔着一湾海水，谁也没有走向谁。'];
  }

  function dispName(key, choices) {
    if (key !== 'plain') {
      return { full: '忧郁的悲剧', miss: '错过的悲剧', vain: '无谓的悲剧' }[key];
    }
    return (choices.K5 === 'A' || choices.K5 === 'B') ? '无言的悲剧' : '平淡余生';
  }

  // 玩家实际走过的块序列（只重放走过的路，不泄露未走的剧情）
  function pathOf(choices) {
    var path = [], cur = 0, seen = {};
    while (cur < BEATS.length && !seen[cur]) {
      seen[cur] = 1;
      path.push(cur);
      var b = BEATS[cur], nm = b.next_map, nxt = null, k;
      if (nm) {
        for (k in nm) {
          if (k === '_' || segMatch(k, choices)) { nxt = nm[k]; break; }
        }
      }
      if (nxt === '__end__') break;
      if (nxt !== null && nxt !== undefined) {
        if (!Object.prototype.hasOwnProperty.call(IDX, nxt)) break;
        cur = IDX[nxt];
      } else {
        cur++;
      }
      if (cur >= BEATS.length) break;
    }
    return path;
  }

  // 完整小说：把玩家走过的正文按序拼起来（去标签）
  function buildFullStory(choices) {
    var parts = [], i, j;
    var indices = pathOf(choices);
    for (i = 0; i < indices.length; i++) {
      var b = BEATS[indices[i]], paras = [];
      for (j = 0; j < b.body.length; j++) {
        if (!segMatch(b.body[j].cond, choices)) continue;
        // 正文只有 <p> 与 <blockquote>（电报/公文引文），两种都要进完整小说
        var re = /<(p|blockquote)\b[^>]*>([\s\S]*?)<\/\1>/g, m;
        while ((m = re.exec(b.body[j].html))) {
          var t = m[2].replace(/<[^>]+>/g, '').trim();
          if (t) paras.push(t);
        }
      }
      if (paras.length) parts.push(paras);
    }
    return parts;
  }

  // 稳定 16 位十六进制（封存章 / 故事编号）
  function hash16(str) {
    var h1 = 0x811c9dc5 | 0, h2 = 0xc2b2ae35 | 0;
    for (var i = 0; i < str.length; i++) {
      var c = str.charCodeAt(i);
      h1 ^= c; h1 = (h1 + ((h1 << 1) + (h1 << 4) + (h1 << 7) + (h1 << 8) + (h1 << 24))) | 0;
      h2 = ((h2 ^ c) + (h2 << 5) + (h2 << 3) - h2) | 0;
    }
    var p = function (n) { return ('00000000' + (n >>> 0).toString(16)).slice(-8); };
    return p(h1) + p(h2);
  }

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  /* ================= 渲染 ================= */

  function trace(ratio) {
    if (bar) bar.style.width = Math.round(Math.max(0, Math.min(1, ratio)) * 100) + '%';
  }

  function render(html) {
    stage.style.animation = 'none';
    stage.innerHTML = html;
    void stage.offsetHeight;   // 强制重排，让淡入动画每块都重播
    stage.style.animation = '';
    window.scrollTo(0, 0);
  }

  var FINAL_HEAD =
    '<p class="meta">海防档案室 · 1920 年冬</p>' +
    '<h1>终 局</h1>' +
    '<p class="env">你读完了那些材料。窗外阴着天，像要下雪。</p>' +
    '<p class="env">照片。泛黄的，画面上是隔着海湾的两点：近处一扇窗，窗台一盆枯了的矢车菊；远处一座灯塔。背面一行小字，墨水洇开了一点：1917 十月，最后一次互望。</p>' +
    '<p class="env">油灯。铜的，灯罩上全是划痕，灯罩底部刻着 274。你握住它，它凉着。</p>' +
    '<p class="env">红绳。打了五个结。五年，五个结。</p>' +
    '<p class="env">信。一叠，没有拆封。收件人都写着同一个名字。邮戳从 1912 到 1917。</p>' +
    '<p class="env">钥匙。铜的，用红绳穿着，红绳上五个结。卡在一扇锈死的闸门上。门锁着。她没有进来。</p>' +
    '<p class="env">你在桌前坐了很长时间。窗外，天阴着，像要下雪。</p>' +
    '<p class="env">你握着那盏油灯。灯里没有油，灯芯还在——烧过，烧得只剩一小截。你看着那截灯芯，忽然觉得，它在等你把它点亮。</p>';

  /* ---------- 开场 ---------- */

  function openingPage(withWarn) {
    trace(0);
    render(
      '<p class="meta">海防档案室 · 1920 年冬</p>' +
      '<h1>灯 塔</h1>' +
      '<p class="view">一段被战争吞没的往事，从一只樟木箱开始。</p>' +
      '<p class="env">1920 年冬，海防档案室。你被派来整理最后一批战时旧物。桌上是一只樟木箱，箱面墨迹写着三个字：灯塔·遗物。</p>' +
      '<p class="env">你打开它。照片、油灯、红绳、信、钥匙——五样东西，静静地躺在箱底，像等着谁来读它们。</p>' +
      '<p class="env">你想知道，这是谁的故事。</p>' +
      '<p><button class="cont" data-act="open">翻开第一页</button></p>' +
      '<p class="note">建议找个安静的时候，慢慢读完。这不是一个需要"通关"的东西。</p>'
    );
    if (withWarn) warnOverlay();
  }

  function warnOverlay() {
    var d = document.createElement('div');
    d.id = 'warn';
    d.innerHTML =
      '<div class="card">' +
      '<p class="t">⚠ 请 认 真 游 玩</p>' +
      '<p>这个游戏里，<b>一旦做出的选择，就无法回头——没有反悔药。</b></p>' +
      '<p><b>走过的路，不能重选。</b>每一个路口的选择，都会把故事带向一条不同的时间线，通向完全不同的结局。</p>' +
      '<p>请像读一本小说一样，慢慢地、认真地读每一幕，在每一个路口，真心地做出你的选择。</p>' +
      '<p class="sm">进度会自动存在这台设备上，关掉页面下次能接着读。要清空重来，得自己回到底部点「重头开始」。</p>' +
      '<button type="button">我明白了，认真游玩</button>' +
      '</div>';
    d.querySelector('button').addEventListener('click', function () { d.remove(); });
    document.body.appendChild(d);
  }

  /* ---------- 时间块 ---------- */

  function beatPage(i) {
    st.i = i;
    save();
    trace(i / BEATS.length);

    var b = BEATS[i], html = '', j;
    html += '<p class="meta">' + esc(b.time) + ' · ' + esc(b.view) + ' 视角</p>';
    html += '<h1>' + esc(b.title) + '</h1>';
    for (j = 0; j < b.body.length; j++) {
      if (segMatch(b.body[j].cond, st.choices)) html += b.body[j].html;
    }

    var ch = b.choice;
    if (ch) {
      var chosen = st.choices[ch.id];
      if (chosen) {
        var text = chosen;
        for (j = 0; j < ch.options.length; j++) if (ch.options[j].id === chosen) text = ch.options[j].text;
        html += '<div class="choices"><p class="prompt">（你当时选择了——）</p>' +
                '<p class="opt chosen">' + esc(text) + '</p>' +
                '<p class="note">抉择已定，不可更改。你可以继续往前读。</p></div>';
      } else {
        var prompt = ch.prompt || '';
        if (ch.prompts) {
          for (j = 0; j < ch.prompts.length; j++) {
            if (segMatch(ch.prompts[j].cond, st.choices)) { prompt = ch.prompts[j].text; break; }
          }
        }
        if (ch.when && !segMatch(ch.when, st.choices)) {
          html += '<p><button class="cont" data-act="go">继续</button></p>';
        } else {
          var opts = '';
          for (j = 0; j < ch.options.length; j++) {
            opts += '<a class="opt" data-act="pick" data-arg="' + esc(ch.options[j].id) + '">' +
                    esc(ch.options[j].text) + '</a>';
          }
          html += '<div class="choices"><p class="prompt">' + esc(prompt) + '</p>' + opts + '</div>';
        }
      }
    } else {
      html += '<p><button class="cont" data-act="go">继续</button></p>';
    }
    render(html);
  }

  function advance() {
    var nxt = nextIdx(st.i);
    st.i = nxt;
    save();
    if (nxt >= BEATS.length) finalPage(); else beatPage(nxt);
  }

  function pick(optId) {
    var b = BEATS[st.i], ch = b.choice;
    if (!ch || st.choices[ch.id]) return;           // 已抉择 / 无抉择点：忽略
    var ok = false;
    for (var i = 0; i < ch.options.length; i++) if (ch.options[i].id === optId) ok = true;
    if (!ok) return;
    st.choices[ch.id] = optId;
    st.decisions.push({ t: Date.now(), point: ch.id, option: optId });
    advance();
  }

  function go() {
    var b = BEATS[st.i], ch = b.choice;
    var blocked = ch && !st.choices[ch.id] && !(ch.when && !segMatch(ch.when, st.choices));
    if (blocked) return;
    advance();
  }

  /* ---------- 终局 ---------- */

  function finalPage() {
    trace(1);
    st.i = BEATS.length;
    save();
    if (st.sealed) {
      var key0 = st.ending || endingKey(st.choices);
      var t0 = timelineOf(st.choices);
      var tail0 = (ENDINGS[key0] || {}).text_tail || '';
      render(FINAL_HEAD + '<p class="env">' + esc(t0[1]) + '</p>' + tail0 +
             '<p class="note">故事编号：' + esc(st.sealed) + '</p>' +
             '<p><button class="cont" data-act="ach">查看你走过的路 →</button></p>');
      return;
    }
    render(FINAL_HEAD +
      '<div class="choices"><p class="prompt">（你要做什么？）</p>' +
      '<a class="opt" data-act="seal" data-arg="light">你点亮了它。</a>' +
      '<a class="opt" data-act="seal" data-arg="dark">你把它放回箱子里，合上箱盖。</a></div>');
  }

  function sealPage(action) {
    if (action !== 'light' && action !== 'dark') return;
    var key = endingKey(st.choices);
    var ending = ENDINGS[key] || { text_tail: '' };
    var t = timelineOf(st.choices);
    var text = '<p class="env">' + esc(t[1]) + '</p>' + (ending.text_tail || '');
    if (action === 'dark') text = text.replace('你让它亮着。', '你吹灭了它，把它放回箱里，合上箱盖。');

    var sealId = 'seal-' + hash16(text);
    st.sealed = sealId;
    st.ending = key;
    st.tname = t[0];
    save();

    var dname = dispName(key, st.choices);
    render(FINAL_HEAD + text +
      '<p class="note">《' + esc(t[0]) + '》 · ' + esc(dname) + ' · 故事编号：' + esc(sealId) + '</p>' +
      '<p><button class="cont" data-act="ach">查看你的故事线 →</button></p>');
  }

  /* ---------- 故事线 ---------- */

  var BADGE_LINES = {
    full: '灯，不该灭。',
    miss: '差一点，就是差一点。',
    vain: '有人的力气，用错了地方。',
    plain: '有些人活着，灯却灭了。'
  };

  function achievementPage() {
    if (!st.sealed) return;
    trace(1);
    var key = st.ending || endingKey(st.choices);
    var ending = ENDINGS[key] || { name: '' };
    var t = timelineOf(st.choices);
    var dname = dispName(key, st.choices);
    var elapsed = Math.max(1, Math.round((Date.now() - (st.startTs || Date.now())) / 1000));
    var mins = Math.floor(elapsed / 60), secs = elapsed % 60;
    var used = mins > 0 ? (mins + ' 分 ' + secs + ' 秒') : (secs + ' 秒');
    var nChoices = 0, k;
    for (k in st.choices) nChoices++;

    var blocks = buildFullStory(st.choices), novel = '';
    for (var i = 0; i < blocks.length; i++) {
      for (var j = 0; j < blocks[i].length; j++) novel += '<p>' + esc(blocks[i][j]) + '</p>';
    }

    var via = '', path = pathOf(st.choices);
    for (var p = 0; p < path.length; p++) {
      var b = BEATS[path[p]];
      var cls = b.view === '马林' ? 'm' : b.view === '伊莎贝尔' ? 'i' : 'o';
      var seg = '<div class="path ' + cls + '"><span class="bt">' + esc(b.time) + '</span> <b>' + esc(b.title) + '</b>';
      if (b.choice && st.choices[b.choice.id]) {
        var opt = '';
        for (var q = 0; q < b.choice.options.length; q++) {
          if (b.choice.options[q].id === st.choices[b.choice.id]) opt = b.choice.options[q].text;
        }
        seg += '<div class="chosen">你选择了：' + esc(opt) + '</div>';
      }
      via += seg + '</div>';
    }

    render(
      '<p class="meta">海防档案室 · 1920 年冬 · 你的故事</p>' +
      '<h1>你 走 过 的 路</h1>' +
      '<div class="badge">' +
        '<div class="bn">' + esc(t[0]) + ' · ' + esc(dname) + '</div>' +
        '<div class="bt">' + esc(BADGE_LINES[key] || '') + '</div>' +
      '</div>' +
      '<p class="meta">故事编号：' + esc(st.sealed) + ' · 用时 ' + used + ' · 抉择 ' + nChoices + ' 个 · 走过 ' + path.length + ' 幕</p>' +
      '<div class="story"><div class="st">—— 完 整 小 说 ——</div>' + novel + '</div>' +
      '<p class="view">——你走过的路——</p>' + via +
      '<p class="note">这个故事有 4 档结局、' + Object.keys(TIMELINES).length + ' 条命运线。你只走完了其中一条。</p>' +
      '<p><button class="cont" data-act="again">走 另 一 条 路</button></p>'
    );
  }

  /* ================= 事件 ================= */

  stage.addEventListener('click', function (e) {
    var el = e.target.closest('[data-act]');
    if (!el) return;
    var act = el.getAttribute('data-act'), arg = el.getAttribute('data-arg');
    if (act === 'open') { st.i = 0; save(); beatPage(0); }
    else if (act === 'go') go();
    else if (act === 'pick') pick(arg);
    else if (act === 'seal') sealPage(arg);
    else if (act === 'ach') achievementPage();
    else if (act === 'again') restart(true);
  });

  document.getElementById('restart').addEventListener('click', function (e) {
    e.preventDefault();
    if (!st || (!st.i && !Object.keys(st.choices).length)) { restart(true); return; }
    if (!window.confirm('这会把存档清空，从第一页重新开始。\n\n已经走过的路——那些选择、那些结局——将无法挽回。\n\n确定重头开始吗？')) return;
    restart(true);
  });

  function restart(withWarn) {
    wipe();
    st = newState();
    save();
    openingPage(!!withWarn);
  }

  /* ================= 启动 ================= */

  st = load();
  if (st && st.i >= BEATS.length) {
    finalPage();
  } else if (st && st.i > 0) {
    beatPage(st.i);            // 接着上次读的地方
  } else {
    st = st || newState();
    save();
    openingPage(true);
  }

  // 供调试 / 统计
  window.__MAZE__ = {
    stats: function () {
      return {
        beats: BEATS.length,
        choiceBlocks: BEATS.filter(function (b) { return !!b.choice; }).length,
        endings: Object.keys(ENDINGS).length,
        timelines: Object.keys(TIMELINES).length,
        chars: BEATS.reduce(function (n, b) {
          return n + b.body.reduce(function (m, s) { return m + s.html.length; }, 0);
        }, 0)
      };
    },
    state: function () { return st; }
  };
})();
