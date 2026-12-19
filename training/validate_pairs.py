#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""学習ペアの点検：形と、型が守られているかを確かめる。

実行: python3 training/validate_pairs.py [pairs.jsonl]
確かめる事:
  - 1行1JSONで、messages が system/user/assistant の順に揃っている
  - refusal の答えに「分かりません」が含まれる
  - grounded の答えに「出典:」が含まれる
  - grounded / numeric_guard の答えの数値が、渡された参考資料の中に在る
    （あかり本体の数値照合と同じ考え方。資料に無い数値を作っていないか）
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ais_agent import ungrounded_numbers  # noqa: E402

PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(__file__), "pairs", "pairs_v1.jsonl")


def main():
    rows = []
    with open(PATH, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception as e:
                print(f"NG line {i}: JSONとして読めません: {e}")
                return 1
    problems = []
    from collections import Counter
    kinds = Counter()
    for i, r in enumerate(rows, 1):
        kinds[r.get("kind")] += 1
        msgs = r.get("messages") or []
        roles = [m.get("role") for m in msgs]
        if roles != ["system", "user", "assistant"]:
            problems.append(f"line {i}: messages の並びが {roles}")
            continue
        user, ans = msgs[1]["content"], msgs[2]["content"]
        if r["kind"] == "refusal" and "分かりません" not in ans:
            problems.append(f"line {i}: refusal なのに「分かりません」が無い")
        if r["kind"] == "grounded":
            if "出典:" not in ans:
                problems.append(f"line {i}: grounded なのに出典が無い")
            ung = ungrounded_numbers(ans, user)
            if ung:
                problems.append(f"line {i}: 資料に無い数値 {ung} が答えにある")
        if r["kind"] == "numeric_guard":
            ung = ungrounded_numbers(ans, user)
            if ung:
                problems.append(f"line {i}: 資料に無い数値 {ung} が答えにある")
    print(f"pairs: {len(rows)}  kinds: {dict(kinds)}")
    if problems:
        for p in problems:
            print("NG:", p)
        return 1
    print("点検OK：形と型は守られています")
    return 0


if __name__ == "__main__":
    sys.exit(main())
