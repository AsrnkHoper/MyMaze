# MyMaze · 《灯塔》1917

> 一个**纯网页**的互动叙事（"剧情杀"）：没有服务器、没有账号、没有靶场、没有 flag。
> 你要做的只有两件事——读，和在路口做出无法反悔的选择。

**线上地址**：**https://maze.hoper.eu.org**
**怎么玩**：直接开线上地址；或本地双击 `index.html`（三种方式见下）。约 30–45 分钟一条路；故事有 4 档结局、14 条命运线，一条一次只能走一条。

---

## 一、它是什么

从原靶场工作区里把《灯塔》的**纯剧情部分**蒸馏出来，剥掉全部靶场属性，重做成一个零后端、零依赖的静态网页。玩家扮演 1920 年海防档案室里翻旧物的人，读一段 1912–1917 的海港往事：灯塔守与电报员，隔着海湾，用灯光说了五年的话，然后在 1917 年 11 月 3 日那一夜，各自做了一个"当时看起来对"的选择。

**核心是不可逆**：

- 每个抉择点提交即写入存档并推进，页面上没有回退按钮。
- 进度自动存在浏览器（`localStorage`），关掉页面下次能接着读。
- 想重来只能回到底部点「重头开始」，会明确问一次——因为重来就是另一条命了。

## 二、怎么打开

| 方式 | 操作 | 说明 |
|---|---|---|
| 直接打开 | 双击 `index.html` | 最省事（已在 chromium 实测：正文、推进、存档全部正常）。唯一注意：`file://` 下所有本地网页共用一个 origin，清浏览器数据会一起清掉 |
| 本地服务 | `python3 -m http.server 18080` 后访问 `http://127.0.0.1:18080/` | **推荐**，存档正常 |
| 静态托管 | 整个目录丢 GitHub Pages / Cloudflare Pages | 纯静态，无需任何构建 |

## 三、文件结构

```
MyMaze/
├── index.html          外壳（一份空舞台 + 顶栏进度线 + 页脚）
├── style.css           排版层：暗色档案纸、衬线、宽行距、克制的金线
├── app.js              引擎：状态机 / 渲染 / 结局判定 / 存档
├── story.js            ★ 剧情数据层（65 块 / 48 个抉择块 / 2.7 万字）—— 自动生成，勿手改
├── docs/
│   ├── 剧本-灯塔小说体.md    完整剧本（小说体母本）
│   ├── 分叉树设计-灯塔.md    叙事设计：时间线、抉择点、结局判定、因果延迟
│   ├── 原始创作档案.txt      最早的剧本梗概与改版记录
│   └── 蒸馏说明.md          从哪来、剥了什么、怎么重新蒸馏
└── tools/
    ├── extract_from_range.py  从原靶场 story.py 重新生成 story.js
    ├── check_story.py         剧情体检：可达性 / 断链 / 结局档覆盖 / 时间线缺口
    └── e2e_test.py            无头浏览器全流程自测（通关 6 条路线 + 续玩 + 布局）
```

## 四、剧情规模

| 项 | 量 |
|---|---|
| 时间块（幕） | 65 |
| 抉择块 | 48（关键抉择 K1–K6 决定结局档；其余是次级抉择与细节岔路） |
| 玩家单条路径 | 14–34 幕（取决于选择） |
| 正文 | 27,230 字 |
| 视角 | 马林（灯塔守）/ 伊莎贝尔（电报员）/ 上帝 / 海港 |
| 结局档 | 4（忧郁的悲剧 / 错过的悲剧 / 无谓的悲剧 / 平淡余生） |
| 命运线 | 14 条（K1×K4×K5 组合，各有独立结局文本与名目） |

结局判定：K1–K6 六个关键抉择各记一侧（`善` / `安` / `错`），全善 → 忧郁的悲剧；善 ≥3 → 错过的悲剧；善 =2 → 无谓的悲剧；否则平淡余生。判定逻辑全在 `app.js` 的 `endingKey()`，玩家界面看不到任何标签。

## 五、怎么改剧情

剧情全在 `story.js`（结构来自 `story.py` 的数据层）：

```js
BEATS[i] = {
  id, title, time, view,
  body: [ { cond: "_" | "K4:A" | "K4:A&K5:B", html: "<p class='env'>…</p>" } ],
  choice: { id, prompt, options: [{ id, text, side }] },   // side 仅内部判定用，界面不显示
  next_map: { "K1:A": "n_k1a", "K1:B": "n2b", "_": "__end__" }  // 缺省则顺序下一块
}
```

- `body` 的条件段按已记录抉择挑选渲染 —— 同一幕在不同前史下可以有不同文字。
- `next_map` 是真正的分叉：`cond` 命中即跳转；`"_"` 兜底；`"__end__"` 直接进终局。
- 终局文本在 `ENDINGS`（4 档），每条命运线的收束句在 `TIMELINES`（键形如 `"A|A|沉"` = K1|K4|生死）。

改完跑一遍体检：

```bash
python3 tools/check_story.py        # 可达性 / 断链 / 结局档覆盖（不用浏览器）
python3 tools/e2e_test.py           # 真跑 6 条路线（需要先起 http 服务 + 本地 chromium）
```

如果改动应该落回原始 `story.py`（剧情母本仍在那儿），改完再执行：

```bash
python3 tools/extract_from_range.py   # 重新蒸馏出 story.js
```

## 六、已知瑕疵（原剧本自带，蒸馏未改动）

1. **4 条命运线没有独立文案**：`K1=B`（他上了船）与 `K4=A/C` 组合、`K5=沉/活` 共 4 条，会回落到 `"B|B|…"` 的「海角的灯」，文字里"她以为你还在，点了一夜的烛"在 `K4=A`（她跑去找他）时略有错位。要补就在 `TIMELINES` 加键。
2. **结局页还有两份没用上的素材**：`ENDINGS.*.text`（结局开场段）和 `ENDINGS.*.scenes`（按抉择条件附的细节段落）在原版就没接进渲染，`story.js` 里完整保留着，想加彩蛋直接取用。
3. **同一抉择 id 在不同块里复现**（K5、S2 等）：`K5` 两处选项与 `side` 完全一致，判定安全；`S2` 只影响氛围，不影响结局。
4. **剧情全在前端**：静态站的代价是脚本可被翻看，剧透者能直接读 `story.js`。单机叙事接受这一点。

## 七、和原靶场的关系

原靶场是一个需要沙箱隔离、公网隧道、防枚举路径、flag 校验的"AI 密室"。MyMaze **只继承了剧情**，其余全部丢弃：

| 原靶场有 | MyMaze |
|---|---|
| Flask 服务端 + session 状态机 | 前端状态机 + `localStorage` |
| sha256 哈希块路径（防枚举） | 无 URL 路由，单页推进 |
| 限速熔断 / 一致性 404 / access.jsonl 日志 | 无 |
| 封存章 = 服务端 sha256 校验凭证 | 故事编号 = 前端确定性哈希，纯仪式 |
| bwrap 沙箱 / rangeuser / iptables / CF Worker 隧道 | 无（不需要部署任何东西） |
| 给 Agent 的 AI_RULES（"不得替玩家选择""无漏洞可扫"） | 改为面向真人的开场提示：请认真游玩 |

详细清单与重新蒸馏方式见 `docs/蒸馏说明.md`。

---

## 八、部署（maze.hoper.eu.org）

**四段链路**：`eu.org`（顶级域）→ `Cloudflare`（DNS/CDN + 证书边缘）→ `Vercel`（静态托管 + 签发证书）→ `GitHub`（源码，push 即部署）

| 环节 | 配置 |
|---|---|
| 源码 | https://github.com/AsrnkHoper/MyMaze（public，`main`） |
| Vercel 项目 | `mymaze` · `prj_HZjMf8YYgD0btb7urwpaHyYp1Wsf`（Hobby，无框架，根目录直接静态托管） |
| Git 集成 | GitHub App 已连，`main` 分支 = production 分支；**push 到 main 自动部署**，无需 CLI |
| 自定义域名 | `maze.hoper.eu.org`（Vercel 侧 `verified: true`） |
| DNS | Cloudflare zone `hoper.eu.org`：`*.hoper.eu.org` 通配 A → Vercel anycast IP（`216.198.79.1` / `64.29.17.1`），橙云 proxied，走 CF CDN |
| 证书 | Vercel 自动签发（Let's Encrypt；zone 的 CAA 已放行 `letsencrypt.org`） |

### 日常更新

```bash
cd ~/Hoper/MyMaze
python3 tools/extract_from_range.py   # 如果动了剧情母本
python3 tools/check_story.py
git add -A && git commit -m "..." && git push      # 推完等 1 分钟上线
MAZE_URL=https://maze.hoper.eu.org/index.html python3 tools/e2e_test.py   # 线上验收
```

### 换域名 / 重建项目时的坑

1. **本机直连 `api.vercel.com` 超时、`*.vercel.app` 也不可达**（本机是 SNI 白名单防火墙）。调 Vercel API 必须走自建 CF 代理：
   `curl -H "X-Auth: <AUTH>" "https://proxy.hoper.eu.org/?url=<urlencode(目标)>"`，POST 带 body 也能转发。
2. **新建项目后不会自动部署**：调 `POST /v13/deployments` 时必须带 `?skipAutoDetectionConfirmation=1`，否则报 `missing_project_settings`。
3. **绑域名会"报错但其实成功"**：`POST /v10/projects/{id}/domains` 第二次调用返回 409 `domain_already_in_use`，先 `GET .../domains` 确认，别重复加。
4. **不需要在 Cloudflare 单独加 `maze` 记录**：zone 已有 `*.hoper.eu.org` 通配 A 指向 Vercel IP，Vercel 侧一绑域名即可通过验证（与 `lx-pro.hoper.eu.org` 同一套路）。要更"直连"也可以改成 `maze → cname.vercel-dns.com` 灰云，但橙云经 CF 更稳且已实测 200。
