#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 raw CDP 驱动 headless chromium，把 MyMaze 全流程点一遍（只用 websockets 库）。

用法：
    # 本地
    python3 tools/e2e_test.py
    # 线上（部署后验收）
    MAZE_URL=https://maze.hoper.eu.org/index.html python3 tools/e2e_test.py
"""
import asyncio, json, os, subprocess, sys, time, urllib.request

CHROME = "/home/hoper/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome"
PORT = 9333
URL = os.environ.get("MAZE_URL", "http://127.0.0.1:18080/index.html")
errors = []


async def main():
    proc = subprocess.Popen([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                             "--remote-debugging-port=%d" % PORT,
                             "--user-data-dir=/tmp/mymaze-chrome",
                             "--window-size=900,1200", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws_url = None
        for _ in range(60):
            try:
                data = json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % PORT, timeout=1))
                for t in data:
                    if t.get("type") == "page":
                        ws_url = t["webSocketDebuggerUrl"]
                        break
                if ws_url:
                    break
            except Exception:
                pass
            time.sleep(0.2)
        if not ws_url:
            sys.exit("无法连上 chromium CDP")

        import websockets
        async with websockets.connect(ws_url, max_size=20 * 1024 * 1024) as ws:
            mid = [0]

            async def send(method, params=None):
                mid[0] += 1
                await ws.send(json.dumps({"id": mid[0], "method": method, "params": params or {}}))
                while True:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=30))
                    if msg.get("id") == mid[0]:
                        if "error" in msg:
                            raise RuntimeError(f"{method}: {msg['error']}")
                        return msg.get("result", {})
                    if msg.get("method") == "Runtime.exceptionThrown":
                        errors.append(str(msg["params"]["exceptionDetails"].get("text")))

            await send("Runtime.enable")
            await send("Page.enable")

            async def js(expr):
                r = await send("Runtime.evaluate", {"expression": expr, "returnByValue": True,
                                                    "awaitPromise": True, "userGesture": True})
                if r.get("exceptionDetails"):
                    errors.append(json.dumps(r["exceptionDetails"], ensure_ascii=False)[:400])
                    return None
                return r.get("result", {}).get("value")

            async def nav():
                # 打一个旧文档标记：新文档上它不存在，用来避免"导航还没生效就 evaluate 到旧页面"的竞态
                try:
                    await js("window.__navMark = 1")
                except Exception:
                    pass
                await send("Page.navigate", {"url": URL})
                for _ in range(120):
                    ok = await js("(typeof window.__navMark === 'undefined') && "
                                  "document.readyState === 'complete' && !!window.__MAZE__")
                    if ok:
                        return
                    await asyncio.sleep(0.05)
                raise RuntimeError("页面没加载起来")

            STEP_JS = r"""
            (function(mode){
              var st = window.__MAZE__.state();
              var els = Array.prototype.slice.call(document.querySelectorAll('[data-act="pick"]'));
              if (els.length) {
                var b = window.STORY.BEATS[st.i], ch = b.choice, id = null, i;
                if (mode === 'random') { id = ch.options[Math.floor(Math.random()*ch.options.length)].id; }
                else { for (i=0;i<ch.options.length;i++){ if (ch.options[i].side === mode){ id = ch.options[i].id; break; } } }
                if (!id) id = ch.options[0].id;
                document.querySelector('[data-act="pick"][data-arg="'+id+'"]').click();
                return {act:'pick', point:ch.id, id:id};
              }
              var g = document.querySelector('[data-act="go"]');
              if (g) { g.click(); return {act:'go'}; }
              if (document.querySelector('[data-act="seal"]')) return {act:'seal_ready'};
              return {act:'none', tail:(document.getElementById('stage').innerText||'').slice(-60)};
            })
            """

            async def run_path(mode, label):
                await nav()
                await js("try{localStorage.clear()}catch(e){}")
                await nav()   # 清档后重载，回到开场
                await js("var w=document.querySelector('#warn button'); if(w) w.click();")
                await js("var o=document.querySelector('[data-act=\"open\"]'); if(o) o.click();")
                steps = 0
                while steps < 200:
                    steps += 1
                    r = await js("(%s)(%s)" % (STEP_JS, json.dumps(mode)))
                    if r is None:
                        raise RuntimeError(f"[{label}] step 执行失败")
                    if r.get("act") == "seal_ready":
                        break
                    if r.get("act") == "none":
                        raise RuntimeError(f"[{label}] 卡住了：{r}")
                state = await js("window.__MAZE__.state()")
                txt = await js("document.getElementById('stage').innerText") or ""
                ok_final = "终 局" in txt
                await js("document.querySelector('[data-act=\"seal\"][data-arg=\"light\"]').click()")
                seal_txt = await js("document.getElementById('stage').innerText") or ""
                seal_id = None
                for line in seal_txt.split("\n"):
                    if "故事编号" in line:
                        seal_id = line.split("故事编号：")[-1].strip()
                await js("document.querySelector('[data-act=\"ach\"]').click()")
                n_path = await js("document.querySelectorAll('.path').length")
                n_novel = await js("document.querySelectorAll('.story p').length")
                badge = await js("(document.querySelector('.badge .bn')||{}).innerText")
                print(f"[{label}] steps={steps} 终局={ok_final} 编号={seal_id} 徽章={badge} "
                      f"路径条={n_path} 小说段={n_novel} 抉择数={len(state['choices'])} 块={state['i']}")
                return {"label": label, "final": ok_final, "seal": seal_id, "badge": badge,
                        "paths": n_path, "novel": n_novel, "choices": len(state["choices"]),
                        "state": state}

            results = []
            results.append(await run_path("善", "全善路线"))
            results.append(await run_path("安", "全安路线"))
            results.append(await run_path("错", "全错路线"))
            for i in range(3):
                results.append(await run_path("random", f"随机{i+1}"))

            # 存档续玩
            await nav()
            await js("try{localStorage.clear()}catch(e){}")
            await nav()   # 清档后重载 → 回到开场
            await js("var w=document.querySelector('#warn button'); if(w) w.click();")
            await js("var o=document.querySelector('[data-act=\"open\"]'); if(o) o.click();")
            for _ in range(3):
                await js("(%s)('random')" % STEP_JS)
            s1 = await js("window.__MAZE__.state()")
            await nav()
            s2 = await js("window.__MAZE__.state()")
            same = (s1["i"] == s2["i"] and s1["choices"] == s2["choices"])
            reopened = (await js("(document.getElementById('stage').innerText||'').slice(0,40)")) or ""
            print(f"[续玩] 重开后位置 {s1['i']} → {s2['i']} 一致={same} 首屏='{reopened.strip()[:26]}'")

            # 布局体检
            await nav()
            layout = await js("""(function(){
              var out = {vw: window.innerWidth, sw: document.documentElement.scrollWidth};
              var s = getComputedStyle(document.body);
              out.font = s.fontFamily.slice(0,40) + ' / ' + s.fontSize + ' / lh ' + s.lineHeight;
              out.bg = s.backgroundColor; out.color = s.color;
              out.overflowX = document.documentElement.scrollWidth > window.innerWidth + 1;
              return out;
            })()""")
            print("[布局·桌面]", layout)
            await send("Emulation.setDeviceMetricsOverride", {"width": 375, "height": 812,
                                                             "deviceScaleFactor": 2, "mobile": True})
            mob = await js("""(function(){
              var over = [];
              document.querySelectorAll('#stage > *').forEach(function(el){
                var r = el.getBoundingClientRect();
                if (r.right > window.innerWidth + 1 || r.left < -1) over.push(el.tagName + ':' + Math.round(r.left) + '~' + Math.round(r.right));
              });
              return {vw: window.innerWidth, sw: document.documentElement.scrollWidth,
                      overflowX: document.documentElement.scrollWidth > window.innerWidth + 1, bad: over.slice(0,5)};
            })()""")
            print("[布局·移动 375]", mob)
            await send("Emulation.clearDeviceMetricsOverride")

            print("\n==== 汇总 ====")
            bad = [] if same else [{"label": "续玩"}]
            for r in results:
                if not r["final"] or not r["seal"] or not r["paths"] or not r["novel"]:
                    bad.append(r)
            print("❌ 有问题：" + json.dumps(bad, ensure_ascii=False)[:900] if bad
                  else "✅ 全部路径通关、编号生成、故事线渲染正常")
            if errors:
                print("❌ 页面错误：")
                for e in errors[:10]:
                    print("   ", e)
            else:
                print("✅ 无 JS 异常")
            with open("/home/hoper/Hoper/MyMaze/.test-result.json", "w") as f:
                json.dump({"results": results, "reopen_same": same, "errors": errors},
                          f, ensure_ascii=False, indent=1)
    finally:
        proc.terminate()


asyncio.run(main())
