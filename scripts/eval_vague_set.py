from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.services.clarifier import _load_clarify_config, check_clarification_needed, merge_clarification_reply

VAGUE_PATH = REPO_ROOT / "qa" / "vague_set.jsonl"
OUT_PATH = REPO_ROOT / "results" / "vague_set_eval.json"


def _eval_subset(name: str, items: List[Dict], use_llm: bool = False) -> Dict:
    vague_items = [x for x in items if x["vague"]]
    spec_items = [x for x in items if not x["vague"]]

    vague_asked = 0
    merge_ok = 0
    missed_vague = []
    for it in vague_items:
        c = check_clarification_needed(it["query"], chat_history=[], enabled=True, use_llm=use_llm)
        if c is not None:
            vague_asked += 1
            hist = [
                {"role": "user", "content": it["query"]},
                {"role": "assistant", "content": c["question"]},
            ]
            merged = merge_clarification_reply(hist, it["reply"])
            if it["query"] in merged and merged != it["query"]:
                merge_ok += 1
        else:
            missed_vague.append(it["id"])

    false_asks = []
    for it in spec_items:
        c = check_clarification_needed(it["query"], chat_history=[], enabled=True, use_llm=use_llm)
        if c is not None:
            false_asks.append({"id": it["id"], "query": it["query"], "reason": c["reason"]})

    return {
        "split": name,
        "n_vague": len(vague_items),
        "n_specific": len(spec_items),
        "vague_ask_rate": round(vague_asked / len(vague_items), 4) if vague_items else 0.0,
        "false_ask_rate": round(len(false_asks) / len(spec_items), 4) if spec_items else 0.0,
        "reply_merge_accuracy": round(merge_ok / vague_asked, 4) if vague_asked else 0.0,
        "missed_vague_ids": missed_vague,
        "false_asks": false_asks,
    }


def main() -> None:
    _load_clarify_config.cache_clear()
    items = [json.loads(l) for l in VAGUE_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    vagues = [x for x in items if x["vague"]]
    specs = [x for x in items if not x["vague"]]
    rng = random.Random(42)
    rng.shuffle(vagues)
    rng.shuffle(specs)

    dev = vagues[: len(vagues) // 2] + specs[: len(specs) // 2]
    test = vagues[len(vagues) // 2 :] + specs[len(specs) // 2 :]

    out = {
        "dev": _eval_subset("dev", dev, use_llm=True),
        "heldout_test": _eval_subset("heldout_test", test, use_llm=True),
        "full": _eval_subset("full", items, use_llm=True),
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2), encoding="utf-8")
    for k, v in out.items():
        print(f"[{k}] vague_ask={v['vague_ask_rate']:.3f} false_ask={v['false_ask_rate']:.3f} "
              f"merge_acc={v['reply_merge_accuracy']:.3f} missed={v['missed_vague_ids']} fp={[x['id'] for x in v['false_asks']]}")


if __name__ == "__main__":
    main()
