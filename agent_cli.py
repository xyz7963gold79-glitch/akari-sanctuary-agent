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

ネットワーク（改良第7版。既定は無効で、data/net/net_config.json で
利用者が有効にした種類だけが動きます）:
  python3 agent_cli.py --net-status       # 設定・登録・溜まっている物の数
  python3 agent_cli.py --net-register 個体番号   # 配布時の登録（受け口が必要）
  python3 agent_cli.py --net-sync         # 回線がある時に同期する
  python3 agent_cli.py --net-answer-pending  # 仲間の質問に答えて溜める
  python3 agent_cli.py --net-inbox        # 仲間から届いた答えを見る
  python3 agent_cli.py --net-summary      # 働きの記録の要約（回数だけ）を溜める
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
    ap.add_argument("--net-status", action="store_true",
                    help="ネットワークの状態だけ出す")
    ap.add_argument("--net-register", metavar="個体番号",
                    help="配布時の登録（受け口から鍵をもらう）")
    ap.add_argument("--net-sync", action="store_true",
                    help="ネットワーク同期（溜めた物を送り、受け取る）")
    ap.add_argument("--net-answer-pending", action="store_true",
                    help="引き受けた仲間の質問に答えて溜める")
    ap.add_argument("--net-inbox", action="store_true",
                    help="仲間から届いた答えを出す")
    ap.add_argument("--net-summary", action="store_true",
                    help="働きの記録の要約（回数だけ）を溜める")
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

    # ネットワーク（改良第7版）。対象は、あかりを採用した場合のみで、
    # 採用の確認は接続登録（--net-register）をもって行います。
    if (args.net_status or args.net_register or args.net_sync
            or args.net_answer_pending or args.net_inbox or args.net_summary):
        from net_client import NetClient, NetNotConfigured
        agent = AisAgent(online=True if args.online else None)
        net = agent._net()
        if net is None:
            print("ネットワーク窓口が使えません", file=sys.stderr)
            return 3
        try:
            if args.net_register:
                hub = net.resolve_hub()
                node_id = net.register(hub, args.net_register)
                print(f"登録しました（採用の確認）: {node_id}")
                return 0
            if args.net_status:
                print(json.dumps(net.status(), ensure_ascii=False, indent=2))
                return 0
            if args.net_sync:
                res = net.sync()
                print(json.dumps(res, ensure_ascii=False, indent=2))
                return 0
            if args.net_answer_pending:
                n = agent.net_answer_pending()
                print(f"仲間の質問に{n}件答えて、送り物に溜めました")
                return 0
            if args.net_inbox:
                print(json.dumps(agent.net_answers(),
                                 ensure_ascii=False, indent=2))
                return 0
            if args.net_summary:
                got = agent.net_queue_work_summary()
                print(json.dumps(got, ensure_ascii=False, indent=2)
                      if got else "要約は溜めませんでした"
                                  "（無効か、設定でオフです）")
                return 0
        except NetNotConfigured as e:
            print(f"同期できません: {e}", file=sys.stderr)
            return 3
        except Exception as e:  # noqa: BLE001
            print(f"ネットワークで失敗しました: {e}", file=sys.stderr)
            return 3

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
