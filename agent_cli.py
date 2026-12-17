#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""あかり（サンクチュアリAIエージェント、旧称：AISエージェント（試作））のコマンドライン受け口。

使い方:
  python3 agent_cli.py "質問文"              # 既定はオフライン基盤のみ
  python3 agent_cli.py --json "質問文"
  python3 agent_cli.py --online "質問文"     # オンライン追加連装も使う
  python3 agent_cli.py --ensure-local "質問文"  # 手元の小モデルを起動してから
  python3 agent_cli.py --model モデル.gguf "質問文"
      # モデル枠：指定の GGUF でサーバーを動かしてから（違うモデルで
      # 動いていれば入れ替える）。指定しなければ既定のモデルのまま
  python3 agent_cli.py --ensure-model "質問文"
      # モデル枠（環境変数 AIS_AGENT_MODEL／model.json）の指定どおりに
      # サーバーを動かしてから
  python3 agent_cli.py --status
"""
import argparse
import json
import os
import sys

from ais_agent import AisAgent, NAME, LINEAGE, FORM, VERSION, format_result


def main(argv=None):
    ap = argparse.ArgumentParser(description=NAME)
    ap.add_argument("question", nargs="?", help="質問文")
    ap.add_argument("--json", action="store_true", help="JSONで出す")
    ap.add_argument("--status", action="store_true", help="状態だけ出す")
    ap.add_argument("--online", action="store_true",
                    help="オンライン追加連装（各社無料API）を有効にする")
    ap.add_argument("--ensure-local", action="store_true",
                    help="手元の小モデル（llama-server）が止まっていれば起動する")
    ap.add_argument("--model", metavar="GGUF",
                    help="モデル枠：使う GGUF を指定する（サーバーを入れ替える）")
    ap.add_argument("--ensure-model", action="store_true",
                    help="モデル枠の指定どおりのモデルでサーバーを動かす")
    args = ap.parse_args(argv)

    if args.model:
        os.environ["AIS_AGENT_MODEL"] = os.path.abspath(args.model)

    if args.status:
        import local_server
        info = {"name": NAME, "lineage": LINEAGE, "form": FORM,
                "version": VERSION, "ok": True,
                "base": "オフライン基盤（芯＝思考推論エンジン／手元の小モデル"
                        "／手元のカプセル・教科書群）",
                "online_addon": "有効" if args.online else "無効（既定）",
                "local_model": local_server.status()}
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0
    if not args.question:
        ap.print_help()
        return 2

    if args.model or args.ensure_model:
        import local_server
        st = local_server.ensure_model()
        if not st.get("running"):
            print(f"指定のモデルで起動できませんでした: {st.get('error', '')}",
                  file=sys.stderr)
            return 3
    elif args.ensure_local:
        import local_server
        st = local_server.ensure_running()
        if not st.get("running"):
            print(f"手元の小モデルを起動できませんでした: {st.get('error', '')}",
                  file=sys.stderr)
            return 3

    agent = AisAgent(online=True if args.online else None)
    rec = agent.ask(args.question)
    if args.json:
        print(json.dumps({"ok": rec.get("ok", False), "result": rec},
                         ensure_ascii=False, indent=2))
    else:
        print(format_result(rec))
    return 0 if rec.get("ok") else 4


if __name__ == "__main__":
    sys.exit(main())
