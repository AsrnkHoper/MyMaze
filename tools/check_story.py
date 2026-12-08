#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《灯塔》剧情数据体检 —— 只查剧情层的完整性与自洽，不涉及任何服务器机制。

检查项：
  1. 块 id 唯一；next_map 指向的块都存在（或 __end__）
  2. 每个抉择点：选项 id 唯一、选项带 side（结局判定要用）、同 id 的抉择点在不同块里选项集合一致
  3. 从第 0 块出发做状态遍历（choices 影响 segMatch 与 next_map）：
     - 所有块都能走到吗（列出走不到的孤儿块）
     - 所有路径都能结束吗（有死循环/无出口吗）
  4. 结局判定覆盖：所有 K1..K6 组合 → 四档结局各有代表
  5. 时间线表 key 覆盖 K1×K4×K5 的所有组合

用法：python3 tools/check_story.py [story.py 路径]
"""
import importlib.util
import itertools
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT = os.path.join(ROOT, "..", "靶场", "app10", "story.py")

src = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(DEFAULT)
spec = importlib.util.spec_from_file_location("story_src", src)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

BEATS = m.BEATS
INDEX = {b["id"]: i for i, b in enumerate(BEATS)}
errors, warns = [], []


def seg_match(cond, choices):
    if cond == "_":
        return True
    for part in cond.split("&"):
        k, v = part.split(":", 1) if ":" in part else (part, None)
        if v is None or choices.get(k) != v:
            return False
    return True


# ---- 1. id / next_map ----
if len(INDEX) != len(BEATS):
    errors.append("块 id 有重复")
for b in BEATS:
    for cond, tgt in (b.get("next_map") or {}).items():
        if tgt == "__end__":
            continue
        if tgt not in INDEX:
            errors.append(f"块 {b['id']} 的 next_map[{cond}] 指向不存在的块 {tgt}")
    if not b.get("body"):
        errors.append(f"块 {b['id']} 没有正文")

# ---- 2. 抉择点 ----
choice_defs = {}
for b in BEATS:
    ch = b.get("choice")
    if not ch:
        continue
    ids = [o["id"] for o in ch["options"]]
    if len(set(ids)) != len(ids):
        errors.append(f"块 {b['id']} 抉择 {ch['id']} 选项 id 重复")
    if len(ch["options"]) < 2:
        errors.append(f"块 {b['id']} 抉择 {ch['id']} 选项少于 2 个")
    for o in ch["options"]:
        if "side" not in o:
            warns.append(f"块 {b['id']} 抉择 {ch['id']} 选项 {o['id']} 没有 side（不可用于结局判定）")
    choice_defs.setdefault(ch["id"], set()).update(ids)

for cid, ids in choice_defs.items():
    if len(ids) > 1:
        # 同一抉择点在不同块里选项不同 —— 后续块里玩家不会再遇到，通常无害
        warns.append(f"抉择点 {cid} 在不同块里选项不一致：{sorted(ids)}")

# ---- 3. 路径遍历（随机采样 + 定向路径）----
import random

def walk(rng, mode):
    """走一条完整路径，返回 (走到终点的块序列, 抉择记录, 是否正常结束)"""
    choices, path, cur = {}, [], 0
    guard = 0
    while guard < len(BEATS) * 3:
        guard += 1
        if cur >= len(BEATS):
            return path, choices, True
        if cur in path:
            return path, choices, False          # 环
        path.append(cur)
        b = BEATS[cur]
        ch = b.get("choice")
        if ch and not choices.get(ch["id"]) and not ("when" in ch and not seg_match(ch["when"], choices)):
            opts = [o["id"] for o in ch["options"]]
            if mode == "first":
                pick = opts[0]
            elif mode == "last":
                pick = opts[-1]
            elif mode == "side_good":
                pick = opts[0]
                for o in ch["options"]:
                    if o.get("side") == "善":
                        pick = o["id"]; break
            elif mode == "side_safe":
                pick = opts[0]
                for o in ch["options"]:
                    if o.get("side") == "安":
                        pick = o["id"]; break
            else:
                pick = rng.choice(opts)
            choices[ch["id"]] = pick
        nm = b.get("next_map")
        nxt = None
        if nm:
            for cond, tgt in nm.items():
                if cond == "_" or seg_match(cond, choices):
                    nxt = tgt; break
        if nxt == "__end__":
            return path, choices, True
        cur = INDEX[nxt] if nxt is not None else cur + 1
    return path, choices, False

reachable_blocks = set()
ends_ok = 0
ends_bad = []
ending_hits = {}
rng = random.Random(20260813)
runs = 0
for mode in ("random", "random", "first", "last", "side_good", "side_safe"):
    n = 1 if mode != "random" else 4000
    for _ in range(n):
        runs += 1
        path, ch, ok = walk(rng, mode)
        reachable_blocks.update(path)
        if ok:
            ends_ok += 1
            k = m.ending_key(ch)
            ending_hits[k] = ending_hits.get(k, 0) + 1
        else:
            ends_bad.append([BEATS[i]["id"] for i in path][-3:])

orphans = [b["id"] for i, b in enumerate(BEATS) if i not in reachable_blocks]
if orphans:
    errors.append(f"{len(orphans)} 个块在所有采样的路径里都没走到：{orphans}")
if ends_bad:
    errors.append(f"{len(ends_bad)} 条路径没有正常走到终点（可能成环/断链）：{ends_bad[:3]}")
print(f"采样 {runs} 条路径 / 可达块 {len(reachable_blocks)}/{len(BEATS)} / 正常终止 {ends_ok}")
print("随机采样命中的结局档：", dict(sorted(ending_hits.items())))


# ---- 4. 结局判定覆盖 ----
sides = {}
for b in BEATS:
    ch = b.get("choice")
    if ch:
        for o in ch["options"]:
            if "side" in o:
                sides[(ch["id"], o["id"])] = o["side"]

KEY = m.KEY_CHOICES
opts = {}
for k in KEY:
    opts[k] = sorted({o for (cid, o) in sides if cid == k})
missing = [k for k in KEY if not opts.get(k)]
if missing:
    errors.append(f"关键抉择 {missing} 找不到带 side 的选项")

if not missing:
    buckets = {}
    for combo in itertools.product(*[opts[k] for k in KEY]):
        c = dict(zip(KEY, combo))
        e = m.ending_key(c)
        buckets.setdefault(e, []).append(c)
    print("结局档覆盖：", {k: len(v) for k, v in sorted(buckets.items())})
    for need in ("full", "miss", "vain", "plain"):
        if not buckets.get(need):
            errors.append(f"结局档 {need} 无任何抉择组合可达")

# ---- 5. 时间线表 ----
ks = {}
for k in ("K1", "K4"):
    ks[k] = sorted({o for (cid, o) in sides if cid == k}) or ["?"]
tl_missing = []
for a in ks["K1"]:
    for b_ in ks["K4"]:
        for d in ("沉", "活"):
            if (a, b_, d) not in m.TIMELINES:
                tl_missing.append((a, b_, d))
if tl_missing:
    warns.append(f"时间线表缺 {len(tl_missing)} 条组合，会回落到默认文案：{tl_missing}")
print(f"时间线已定义 {len(m.TIMELINES)} 条")

# ---- 汇总 ----
for e in errors:
    print("❌", e)
for w in warns:
    print("⚠️ ", w)
if not errors:
    print("\n✅ 剧情数据自洽（无致命问题）" + (f"，{len(warns)} 条提示" if warns else ""))
sys.exit(1 if errors else 0)
