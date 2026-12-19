#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""あかりの会話モードの自動テスト（ネットワーク・実サーバーなし）。

実行: python3 tests/test_chat_mode.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chat_mode import (AkariChat, empty_memory, extract_memory,  # noqa: E402
                       load_memory, memory_block, save_memory)


class FakeEngine:
    def __init__(self):
        self.seen = []

    def chat(self, messages):
        self.seen.append(messages)
        last = messages[-1]["content"]
        return {"ok": True, "answer": f"うん、「{last}」だね。",
                "route": "fake", "provider_name": "Fake", "model": "fake-1",
                "attempts": [{"route": "fake", "status": "ok", "detail": ""}]}

    def route_info(self):
        return [{"route": "fake", "name": "Fake", "model": "fake-1",
                 "kind": "fake"}]


def main():
    n = 0

    def ok(cond, label):
        nonlocal n
        assert cond, label
        n += 1
        print(f"  ok: {label}")

    # 記憶の抽出
    mem = empty_memory()
    mem, learned = extract_memory(mem, "私の名前は幸雄です")
    ok(mem["user_name"] == "幸雄" and learned, "名前を覚える")
    mem, learned = extract_memory(mem, "ユキと呼んでください")
    ok(mem["call_name"] == "ユキ", "呼び方を覚える")
    mem, learned = extract_memory(mem, "私はアニメが好きです")
    ok("アニメ" in mem["likes"], "好きな物を覚える")
    mem, _ = extract_memory(mem, "アニメが好きです")
    ok(mem["likes"].count("アニメ") == 1, "好きな物は重ねない")
    mem, learned = extract_memory(mem, "覚えておいて：明日は病院の日です")
    ok(any("病院" in x for x in mem["notes"]), "メモを覚える")
    mem, _ = extract_memory(mem, "今日は天気がいいね")
    ok(mem["recent_topics"], "最近の話題が残る")
    ok(len(mem["recent_topics"]) <= 5, "最近の話題は最大5件")

    # 記憶ブロックとプロンプト
    block = memory_block(mem)
    ok("ユキ" in block and "アニメ" in block, "記憶ブロックに載る")
    ok(memory_block(empty_memory()) == "", "空の記憶はブロックなし")

    # 保存と読み戻し
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "mem.json")
        save_memory(mem, p)
        ok(load_memory(p)["user_name"] == "幸雄", "記憶の保存と読み戻し")
        ok(load_memory(os.path.join(d, "none.json")) == empty_memory(),
           "無い記憶は空で始まる")

    # 会話（FakeEngine）
    with tempfile.TemporaryDirectory() as d:
        chat = AkariChat(engine=FakeEngine(),
                         memory_path=os.path.join(d, "mem.json"),
                         history_path=os.path.join(d, "hist.jsonl"))
        res = chat.say("こんにちは")
        ok(res["ok"] and "こんにちは" in res["answer"], "会話が返る")
        sysmsg = chat.engine.seen[0][0]
        ok(sysmsg["role"] == "system" and "あかり" in sysmsg["content"],
           "人格の文が先頭に入る")
        res = chat.say("私の名前は幸雄です")
        ok(res["learned"], "会話中に覚えた事が返る")
        sysmsg = chat.engine.seen[1][0]
        ok("幸雄" in sysmsg["content"], "覚えた名前が次の文に入る")
        ok(len(chat.turns) == 4, "往復が積まれる")
        res = chat.say("　")
        ok(not res["ok"], "空の発話は断る")
        with open(os.path.join(d, "hist.jsonl"), encoding="utf-8") as f:
            lines = f.read().strip().split("\n")
        ok(len(lines) == 4, "記録が往復分残る")

    # VLM の統合が「分からない」に倒した時は、会話では通常の返事になる
    class FakeVlmUnknown:
        def chat(self, messages):
            return {"ok": False, "error": "材料が引けなかったため分からない",
                    "provider_name": "仮想大規模モデル", "model": "vlm-0",
                    "attempts": [{"route": "local-grounded",
                                  "status": "ok", "detail": ""}],
                    "vlm": {"answer": None, "display_answer": "分からない",
                            "chosen_route": None,
                            "candidates": [{"route": "local-grounded",
                                            "status": "ok"}]}}

        def route_info(self):
            return []

    class FakeVlmAllFail:
        def chat(self, messages):
            return {"ok": False, "error": "全滅",
                    "provider_name": "仮想大規模モデル", "model": "vlm-0",
                    "attempts": [{"route": "gemini", "status": "error",
                                  "detail": ""}],
                    "vlm": {"answer": None, "display_answer": "分からない",
                            "chosen_route": None,
                            "candidates": [{"route": "gemini",
                                            "status": "error"}]}}

        def route_info(self):
            return []

    with tempfile.TemporaryDirectory() as d:
        chat = AkariChat(engine=FakeVlmUnknown(),
                         memory_path=os.path.join(d, "mem.json"),
                         history_path=os.path.join(d, "hist.jsonl"))
        res = chat.say("私の飼い猫の体重は何キロですか？")
        ok(res["ok"] and "分かりません" in res["answer"],
           "VLMの「分からない」は会話では通常の返事になる")
        ok(res.get("unknown_via_vlm"), "変換の印が残る")
        chat2 = AkariChat(engine=FakeVlmAllFail(),
                          memory_path=os.path.join(d, "mem.json"),
                          history_path=os.path.join(d, "hist.jsonl"))
        res2 = chat2.say("こんにちは")
        ok(not res2["ok"], "経路の全滅は従来どおり失敗のまま")

    # 連装先の切り替え（v0.2.0〜：既定は仮想大規模モデル）
    import chat_mode as cm
    if cm.VirtualLargeEngine is not None:
        with tempfile.TemporaryDirectory() as d:
            chat = AkariChat(memory_path=os.path.join(d, "mem.json"),
                             history_path=os.path.join(d, "hist.jsonl"))
            ok(isinstance(chat.engine, cm.VirtualLargeEngine),
               "既定の連装先は仮想大規模モデル")
            ok(chat.engine_kind == "vlm", "engine_kind の既定は vlm")
    with tempfile.TemporaryDirectory() as d:
        chat = AkariChat(engine_kind="legacy",
                         memory_path=os.path.join(d, "mem.json"),
                         history_path=os.path.join(d, "hist.jsonl"))
        ok(type(chat.engine).__name__ == "ConversationEngine",
           "legacy 指定で従来の会話エンジンに戻る")

    print(f"\n{n}件合格")
    return 0


if __name__ == "__main__":
    sys.exit(main())
