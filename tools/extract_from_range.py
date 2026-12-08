#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把《灯塔》靶场（Hoper/靶场/app10/story.py）的**纯剧情数据层**蒸馏成 MyMaze/story.js。

蒸馏原则（"取消靶场属性"）：
  只取剧情 → BEATS / ENDINGS / TIMELINES / KEY_CHOICES
  丢弃     → 服务器机制（Flask 路由、会话、SALT、哈希块 ID、限速、fake_404、access.jsonl）
             → 沙箱/隧道/防火墙（bwrap、rangeuser、iptables、CF Worker）
             → flag 校验、观战席、Agent 代选检测

用法：
    python3 tools/extract_from_range.py            # 默认读 ../靶场/app10/story.py
    python3 tools/extract_from_range.py <src.py>   # 指定源文件

产物：story.js（window.STORY = {...}，普通 script，可直接 file:// 打开）
"""
import hashlib
import importlib.util
import json
import os
import sys
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_SRC = os.path.abspath(os.path.join(ROOT, "..", "靶场", "app10", "story.py"))

src = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SRC
if not os.path.exists(src):
    sys.exit(f"源文件不存在：{src}")

raw = open(src, "rb").read()
digest = hashlib.sha256(raw).hexdigest()

spec = importlib.util.spec_from_file_location("story_src", src)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

# ---- 数据清洗：只留剧情字段，去掉任何服务器端语义 ----
BEATS = []
for b in m.BEATS:
    nb = {"id": b["id"], "title": b["title"], "time": b["time"], "view": b.get("view", "")}
    nb["body"] = [{"cond": s["cond"], "html": s["html"]} for s in b["body"]]
    if b.get("choice"):
        ch = {"id": b["choice"]["id"], "prompt": b["choice"].get("prompt", "")}
        ch["options"] = [
            {k: o[k] for k in ("id", "text", "side") if k in o}
            for o in b["choice"]["options"]
        ]
        for extra in ("prompts", "when"):          # 抉择情境随前置选择变化
            if extra in b["choice"]:
                ch[extra] = b["choice"][extra]
        nb["choice"] = ch
    if b.get("next_map"):
        nb["next_map"] = b["next_map"]
    BEATS.append(nb)

ENDINGS = {}
for k, v in m.ENDINGS.items():
    e = {"name": v.get("name", ""), "text": v.get("text", ""),
         "text_tail": v.get("text_tail", "")}
    if v.get("scenes"):
        e["scenes"] = v["scenes"]
    ENDINGS[k] = e

TIMELINES = {"|".join(k): v for k, v in m.TIMELINES.items()}

data = {
    "_meta": {
        "source": os.path.relpath(src, os.path.join(ROOT, "..")),
        "source_sha256": digest,
        "extracted_at": datetime.date.today().isoformat(),
        "beats": len(BEATS),
        "choice_blocks": sum(1 for b in BEATS if b.get("choice")),
        "chars": sum(len(s["html"]) for b in BEATS for s in b["body"]),
    },
    "KEY_CHOICES": list(m.KEY_CHOICES),
    "BEATS": BEATS,
    "ENDINGS": ENDINGS,
    "TIMELINES": TIMELINES,
}

out = os.path.join(ROOT, "story.js")
body = json.dumps(data, ensure_ascii=False, indent=1)
with open(out, "w", encoding="utf-8") as f:
    f.write("/* 《灯塔》剧情数据层 —— 由 tools/extract_from_range.py 从靶场 story.py 蒸馏，勿手改。\n"
            f"   源：{data['_meta']['source']}  sha256:{digest[:16]}\n"
            f"   块 {data['_meta']['beats']} / 抉择块 {data['_meta']['choice_blocks']} / "
            f"正文 {data['_meta']['chars']} 字 */\n")
    f.write("window.STORY = ")
    f.write(body)
    f.write(";\n")

print(f"✅ 生成 {out}")
print(f"   块 {len(BEATS)} / 抉择块 {data['_meta']['choice_blocks']} / "
      f"正文 {data['_meta']['chars']} 字 / 结局 {len(ENDINGS)} 档 / 时间线 {len(TIMELINES)} 条")
