from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.services.clarifier import _load_clarify_config, check_clarification_needed

GOLD_PATH = REPO_ROOT / "eval" / "gold.jsonl"
DEV_PATH = REPO_ROOT / "eval" / "gold_dev.jsonl"
TEST_PATH = REPO_ROOT / "eval" / "gold_test.jsonl"
OUT_PATH = REPO_ROOT / "results" / "E10_clarifier_splits.json"


def _eval_split(name: str, items: List[Dict]) -> Dict:
    tp = fp = fn = tn = 0
    fp_ids, fn_ids = [], []
    for it in items:
        asked = check_clarification_needed(it["query"], chat_history=[], enabled=True) is not None
        need = bool(it.get("needs_clarification"))
        if asked and need:
            tp += 1
        elif asked and not need:
            fp += 1
            fp_ids.append(it["id"])
        elif not asked and need:
            fn += 1
            fn_ids.append(it["id"])
        else:
            tn += 1
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    false_ask = fp / (fp + tn) if (fp + tn) else 0.0
    return {
        "split": name,
        "n": len(items),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "ask_rate": round((tp + fp) / len(items), 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "false_ask_rate": round(false_ask, 4),
        "fp_ids": fp_ids,
        "fn_ids": fn_ids,
    }


def main() -> None:
    _load_clarify_config.cache_clear()
    items = [json.loads(l) for l in GOLD_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    pos = [x for x in items if x.get("needs_clarification")]
    neg = [x for x in items if not x.get("needs_clarification")]
    rng = random.Random(42)
    rng.shuffle(pos)
    rng.shuffle(neg)

    dev = pos[: len(pos) // 2] + neg[: len(neg) // 2]
    test = pos[len(pos) // 2 :] + neg[len(neg) // 2 :]

    DEV_PATH.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in dev) + "\n", encoding="utf-8")
    TEST_PATH.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in test) + "\n", encoding="utf-8")

    out = {
        "dev": _eval_split("dev", dev),
        "heldout_test": _eval_split("heldout_test", test),
        "full": _eval_split("full", items),
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2), encoding="utf-8")
    for k, v in out.items():
        print(f"[{k}] n={v['n']} recall={v['recall']:.3f} precision={v['precision']:.3f} false_ask={v['false_ask_rate']:.3f} FP={v['fp_ids']} FN={v['fn_ids']}")


if __name__ == "__main__":
    main()
