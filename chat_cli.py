#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""あかりの会話モードのコマンドライン版。

使い方:
  python3 chat_cli.py "こんにちは"          1回だけ話しかけて答えを表示
  python3 chat_cli.py --voice "こんにちは"  答えを表示し、音声ファイル(mp3)も作る
  python3 chat_cli.py                       対話モード（終了は Ctrl-D / exit）
  python3 chat_cli.py --offline "…"         手元の小モデルだけで会話
  python3 chat_cli.py --status              連装の経路一覧を表示
  python3 chat_cli.py --memory              覚えている事を表示

会話の記録は data/chat_history.jsonl、記憶は data/chat_memory.json
（どちらも手元のみ）へ残す。読み上げの音声は会話ソフトウェアの
data/voice/ に置かれる。
"""
import sys

from chat_mode import AkariChat, load_memory, memory_block


def main():
    argv = sys.argv[1:]
    offline = "--offline" in argv
    voice_on = "--voice" in argv
    chat = AkariChat(offline=offline)
    if "--status" in argv:
        print("連装の順:")
        for i, r in enumerate(chat.engine.route_info(), 1):
            print(f"  {i}. {r['name']}（{r['model']}）")
        return 0
    if "--memory" in argv:
        block = memory_block(load_memory())
        print(block if block else "（まだ何も覚えていません）")
        return 0

    def ask(text):
        res = chat.say(text)
        if res.get("ok"):
            print(f"\nあかり: {res['answer']}")
            print(f"（回答: {res['provider_name']} / {res['model']}）")
            for learned in res.get("learned", []):
                print(f"（覚えました：{learned}）")
            if voice_on:
                v = chat.speak(res["answer"])
                if v.get("ok"):
                    print(f"（音声: {v['path']} / 声: {v['voice']} / {v['engine']}）")
                else:
                    print(f"（音声化できませんでした: {v.get('error')}）",
                          file=sys.stderr)
            return 0
        print(f"\n答えられませんでした: {res.get('error')}", file=sys.stderr)
        for a in res.get("attempts", []):
            print(f"  - {a['route']}: {a['status']} {a['detail']}",
                  file=sys.stderr)
        return 2

    args = [a for a in argv if not a.startswith("--")]
    if args:
        return ask(" ".join(args))
    print("あかりの会話モード。終了は exit または Ctrl-D。")
    while True:
        try:
            line = input("\nあなた: ").strip()
        except EOFError:
            print()
            return 0
        if line in ("exit", "quit", "終了"):
            return 0
        if line:
            ask(line)


if __name__ == "__main__":
    sys.exit(main())
