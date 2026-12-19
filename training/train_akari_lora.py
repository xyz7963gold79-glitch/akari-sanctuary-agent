#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""あかり（Qwen2.5-1.5B-Instruct）へ LoRA 追加学習（CPU・小規模）。

ハルカの増幅ブースターで実績のある方式（haruka-local/ml/train_lora.py）
を、あかりの学習ペア（training/pairs/pairs_v1.jsonl）に合わせた物。
学習は assistant の応答部分だけを対象にする。狙いは知識の丸暗記では
なく、あかりの型（出典つきで答える／材料の無い事実は「分からない」／
数値を勝手に作らない／思想哲学を穏やかに説明する）を学ばせる事。

前提:
  - 土台の HF 形式モデル（Qwen2.5-1.5B-Instruct、Apache-2.0）が
    --hf の場所に置いてある事（GGUF からは直接学習できない）。
  - torch / transformers / peft が入った環境（ハルカの ml/venv が前例）。

使い方:
  python3 train_akari_lora.py --hf <HFモデルへのパス> [--max-examples N]
                              [--epochs E] [--out DIR] [--probe-steps N]

注意（2026-12-19時点）:
  このVM（共有CPU・メモリ約8GB）では、1.5B の学習は1ステップに
  数分かかる見込みで、本番の学習は大きめの環境（ミニPC等）で行う
  想定。ここでは手順の用意までで、実行は環境が整ってから。
"""
import argparse, json, math, os, random, resource, time  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--hf", required=True, help="土台のHF形式モデルのパス")
ap.add_argument("--pairs", default=os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "pairs", "pairs_v1.jsonl"))
ap.add_argument("--max-examples", type=int, default=0,
                help="使うペア数の上限（0=全部）")
ap.add_argument("--epochs", type=float, default=2.0)
ap.add_argument("--seq", type=int, default=512)
ap.add_argument("--batch", type=int, default=2)
ap.add_argument("--accum", type=int, default=2)
ap.add_argument("--lr", type=float, default=1e-4)
ap.add_argument("--out", default=os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "lora-out"))
ap.add_argument("--probe-steps", type=int, default=0,
                help="Nステップだけ試して止める（手順の確認用）")
args = ap.parse_args()

import torch  # noqa: E402
from torch.utils.data import Dataset, DataLoader  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402
from peft import LoraConfig, get_peft_model  # noqa: E402

torch.set_num_threads(4)
tok = AutoTokenizer.from_pretrained(args.hf)

rows = [json.loads(l) for l in open(args.pairs, encoding="utf-8")]
# refusal（分からないの型）は全部入れ、残りを上限まで使う（ハルカの流儀）
ref = [r for r in rows if r["kind"] == "refusal"]
rest = [r for r in rows if r["kind"] != "refusal"]
random.seed(42)
random.shuffle(rest)
if args.max_examples:
    rest = rest[: max(0, args.max_examples - len(ref))]
data = rest + ref
random.shuffle(data)
print(f"train examples: {len(data)} (refusal={len(ref)})", flush=True)


class DS(Dataset):
    def __init__(self, rows_):
        self.items = []
        skipped = 0
        for r in rows_:
            msgs = r["messages"]
            prompt = tok.apply_chat_template(
                msgs[:-1], tokenize=False, add_generation_prompt=True)
            p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
            a_ids = tok(msgs[-1]["content"] + "<|im_end|>",
                        add_special_tokens=False)["input_ids"]
            ids = (p_ids + a_ids)[:args.seq]
            labels = ([-100] * len(p_ids) + a_ids)[:args.seq]
            if len(ids) <= len(p_ids):
                skipped += 1
                continue
            self.items.append((ids, labels))
        print(f"tokenized: {len(self.items)} (skipped {skipped})",
              flush=True)

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        return self.items[i]


def collate(batch):
    mx = max(len(x[0]) for x in batch)
    pad = tok.pad_token_id or tok.eos_token_id
    ii, ll, am = [], [], []
    for ids, labels in batch:
        d = mx - len(ids)
        ii.append(ids + [pad] * d)
        ll.append(labels + [-100] * d)
        am.append([1] * len(ids) + [0] * d)
    return (torch.tensor(ii), torch.tensor(ll), torch.tensor(am))


ds = DS(data)
model = AutoModelForCausalLM.from_pretrained(args.hf,
                                             torch_dtype=torch.bfloat16)
model.config.use_cache = False
model.gradient_checkpointing_enable()
cfg = LoraConfig(r=8, lora_alpha=16, lora_dropout=0.0, bias="none",
                 task_type="CAUSAL_LM",
                 target_modules=["q_proj", "v_proj"])
model = get_peft_model(model, cfg)
model.print_trainable_parameters()

opt = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad),
                        lr=args.lr)
steps_per_epoch = math.ceil(len(ds) / (args.batch * args.accum))
total_steps = int(steps_per_epoch * args.epochs)
print(f"optimizer steps planned: {total_steps}", flush=True)

dl = DataLoader(ds, batch_size=args.batch, shuffle=True, collate_fn=collate)
model.train()
step = 0
micro = 0
t0 = time.time()
loss_acc = 0.0
done = False
for _epoch in range(math.ceil(args.epochs)):
    if done:
        break
    for ii, ll, am in dl:
        out = model(input_ids=ii, labels=ll, attention_mask=am)
        (out.loss / args.accum).backward()
        loss_acc += out.loss.item() / args.accum
        micro += 1
        if micro % args.accum == 0:
            torch.nn.utils.clip_grad_norm_(
                (p for p in model.parameters() if p.requires_grad), 1.0)
            opt.step()
            opt.zero_grad(set_to_none=True)
            step += 1
            el = time.time() - t0
            rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
            print(f"step {step}/{total_steps} loss={loss_acc:.4f} "
                  f"elapsed={el:.0f}s rss={rss}MB", flush=True)
            loss_acc = 0.0
            if args.probe_steps and step >= args.probe_steps:
                done = True
                break

os.makedirs(args.out, exist_ok=True)
model.save_pretrained(args.out)
tok.save_pretrained(args.out)
print(f"saved adapter -> {args.out}", flush=True)
