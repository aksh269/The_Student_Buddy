from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from app.agents.orchestrator import Orchestrator  # noqa: E402
from app.agents.rag_agent import retrieve_node  # noqa: E402
from app.services import rag_service  # noqa: E402


def _read_xlsx_rows(xlsx_path: Path) -> List[Dict[str, str]]:
    """Parse the first worksheet of an .xlsx file using Python stdlib only."""
    ns_uri = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with zipfile.ZipFile(xlsx_path) as zf:
        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall(f"{{{ns_uri}}}si"):
                shared_strings.append(
                    "".join(t.text or "" for t in si.iter(f"{{{ns_uri}}}t"))
                )

        sheet_name = sorted(
            n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
        )[0]
        ws_root = ET.fromstring(zf.read(sheet_name))

        raw_rows: List[List[str]] = []
        for row_el in ws_root.findall(f".//{{{ns_uri}}}row"):
            vals: List[str] = []
            for cell in row_el.findall(f"{{{ns_uri}}}c"):
                ctype = cell.attrib.get("t")
                v_el = cell.find(f"{{{ns_uri}}}v")
                is_el = cell.find(f"{{{ns_uri}}}is")
                if ctype == "s" and v_el is not None and v_el.text is not None:
                    vals.append(shared_strings[int(v_el.text)])
                elif ctype == "inlineStr" and is_el is not None:
                    vals.append("".join(x.text or "" for x in is_el.iter(f"{{{ns_uri}}}t")))
                elif v_el is not None and v_el.text is not None:
                    vals.append(v_el.text)
                else:
                    vals.append("")
            if any(str(v).strip() for v in vals):
                raw_rows.append(vals)

    if not raw_rows:
        return []

    headers = [h.strip() for h in raw_rows[0]]
    # Locate ID and Query columns flexibly
    id_idx = next(
        (i for i, h in enumerate(headers) if h.lower() in {"sr no", "sr_no", "id", "no", "qno"}),
        0 if len(headers) >= 2 else None,
    )
    q_idx = next(
        (i for i, h in enumerate(headers) if "query" in h.lower() or "question" in h.lower()),
        1 if len(headers) >= 2 else 0,
    )
    bucket_idx = next(
        (i for i, h in enumerate(headers) if h.lower() in {"bucket", "category", "topic"}),
        None,
    )

    items: List[Dict[str, str]] = []
    for seq, r in enumerate(raw_rows[1:], start=1):
        query_val = r[q_idx].strip() if q_idx < len(r) else ""
        if not query_val:
            continue
        qid = r[id_idx].strip() if (id_idx is not None and id_idx < len(r) and r[id_idx].strip()) else str(seq)
        bucket = r[bucket_idx].strip() if (bucket_idx is not None and bucket_idx < len(r)) else ""
        items.append({"id": qid, "bucket": bucket, "query": query_val, "history_json": "[]"})
    return items


def load_questions(dataset_path: Path) -> List[Dict[str, str]]:
    if dataset_path.suffix.lower() == ".xlsx":
        return _read_xlsx_rows(dataset_path)
    with dataset_path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _clean_markdown_answer(answer: str) -> str:
    """Normalize indentation, trailing spaces, and list spacing for clean Markdown rendering."""
    text = (answer or "").replace("\r\n", "\n").strip()
    lines = [ln.rstrip() for ln in text.splitlines()]
    # Collapse 3+ consecutive blank lines into 2
    cleaned_lines: List[str] = []
    blank_run = 0
    for ln in lines:
        if not ln.strip():
            blank_run += 1
            if blank_run <= 1:
                cleaned_lines.append("")
        else:
            blank_run = 0
            # Ensure blank line before top-level bullets if immediately preceded by a non-list line
            if (
                cleaned_lines
                and cleaned_lines[-1].strip()
                and re.match(r"^(?:[-*]|\d+\.)\s+", ln)
                and not re.match(r"^(?:[-*]|\d+\.)\s+", cleaned_lines[-1])
            ):
                cleaned_lines.append("")
            cleaned_lines.append(ln)
    return "\n".join(cleaned_lines).strip() or "_No answer generated._"


def _evaluate_one(
    row: Dict[str, str],
    idx: int,
    orch: Orchestrator,
    top_k: int,
    rerank: bool,
) -> Dict[str, Any]:
    qid = str(row.get("id") or idx)
    bucket = (row.get("bucket") or "").strip()
    query = row["query"].strip()
    history: List[Dict[str, str]] = json.loads(row.get("history_json") or "[]")

    t0 = time.perf_counter()
    eval_decision = orch.evaluate(query) if hasattr(orch, "evaluate") else {"selected_agent": "rag"}
    selected_agent_id = eval_decision["selected_agent"]
    selected_agent = orch.resolve_agent(query)

    with patch("app.memory.redis_store.RedisMemoryManager.get_history", return_value=history):
        if selected_agent_id in ("rag", "sbg_events"):
            state_out = retrieve_node(
                {
                    "query": query,
                    "top_k": top_k,
                    "rerank": rerank,
                    "collection_name": rag_service.CHROMA_COLLECTION_NAME,
                    "chat_history": history,
                }
            )
        else:
            state_out = selected_agent._gather_node(
                {
                    "query": query,
                    "top_k": top_k,
                    "rerank": rerank,
                    "collection_name": rag_service.CHROMA_COLLECTION_NAME,
                    "chat_history": history,
                }
            )

    context = state_out.get("context") or ""
    rewritten = state_out.get("rewritten_query") or query
    docs = state_out.get("retrieved_documents") or []
    sources: List[str] = []
    seen_src: set[str] = set()
    for d in docs:
        sp = str((d.get("metadata") or {}).get("source_path") or d.get("id") or "").strip()
        if sp and sp not in seen_src:
            seen_src.add(sp)
            sources.append(sp)
        if len(sources) >= 5:
            break

    try:
        answer = rag_service._generate_answer(
            query=query,
            context=context,
            chat_history=history,
        )
    except Exception as exc:
        answer = f"[LLM_ERROR: {exc}]"

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {
        "qid": qid,
        "bucket": bucket,
        "query": query,
        "rewritten": rewritten,
        "agent": selected_agent_id,
        "sources": sources,
        "answer": _clean_markdown_answer(answer),
        "latency_ms": elapsed_ms,
    }


def generate_qa_markdown(
    dataset_path: Path,
    output_path: Path,
    top_k: int = 5,
    rerank: bool = False,
    limit: int | None = None,
    workers: int = 3,
) -> Path:
    rows = load_questions(dataset_path)
    if limit is not None and limit > 0:
        rows = rows[:limit]

    orch = Orchestrator()
    rag_service._get_query_embedder()
    # Warm BM25 corpus cache once before spawning worker threads
    rag_service._lexical_documents("warmup", rag_service.CHROMA_COLLECTION_NAME)
    model_name = rag_service._get_generation_model()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as out:
        out.write("# StudentBuddy Evaluation Answers\n\n")
        out.write(f"- **Dataset:** `{dataset_path.name}` ({len(rows)} questions)\n")
        out.write(f"- **Model:** `{model_name}`\n")
        out.write(f"- **Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        out.write("---\n\n")
        out.flush()

        def _write_item(item: Dict[str, Any]) -> None:
            title_prefix = f"Q{item['qid']}" if str(item["qid"]).isdigit() else str(item["qid"])
            bucket_tag = f" (`{item['bucket']}`)" if item["bucket"] else ""
            out.write(f"### {title_prefix}{bucket_tag}: {item['query']}\n\n")
            out.write("| Metadata | Value |\n")
            out.write("| :--- | :--- |\n")
            out.write(f"| **Agent** | `{item['agent']}` |\n")
            out.write(f"| **Latency** | `{item['latency_ms']} ms` |\n")
            if item["rewritten"] and item["rewritten"] != item["query"]:
                safe_rw = item["rewritten"].replace("|", "\\|")
                out.write(f"| **Query Expansion** | {safe_rw} |\n")
            if item["sources"]:
                src_list = ", ".join(f"`{s}`" for s in item["sources"])
                out.write(f"| **Top Sources** | {src_list} |\n")
            out.write(f"\n**Answer:**\n\n{item['answer']}\n\n---\n\n")
            out.flush()

        if workers > 1:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for item in pool.map(
                    lambda pair: _evaluate_one(pair[1], pair[0], orch, top_k, rerank),
                    enumerate(rows, start=1),
                ):
                    _write_item(item)
        else:
            for i, r in enumerate(rows, start=1):
                _write_item(_evaluate_one(r, i, orch, top_k, rerank))

    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Run evaluation questions (.xlsx or .csv) and export aligned Question & Answer markdown.")
    parser.add_argument("--dataset", type=Path, default=Path(__file__).resolve().parent / "dataset.csv")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "evaluation_answers.md")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()

    out = generate_qa_markdown(
        dataset_path=args.dataset,
        output_path=args.output,
        top_k=args.top_k,
        rerank=args.rerank,
        limit=args.limit,
        workers=args.workers,
    )
    print(f"Wrote evaluation Q&A markdown to: {out}")


if __name__ == "__main__":
    main()
