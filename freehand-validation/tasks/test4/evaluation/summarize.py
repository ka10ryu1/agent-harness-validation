"""Tabulate Test 4 runs (accuracy + cost + behaviour) for the report.

    .tools/gen-venv/bin/python -I tasks/test4/evaluation/summarize.py <run> [<run> ...]   (run names under runs/)
    a name ending in '*' aggregates several runs (e.g. 'test4-C-single-*' = the per-document sessions, summed / pooled)
"""
import json
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parents[3] / "runs"


def load(name):
    r = RUNS / name
    m = json.loads((r / "metrics.json").read_text())
    e = json.loads((r / "evaluation.json").read_text()) if (r / "evaluation.json").exists() else {}
    b = json.loads((r / "behavior.json").read_text()) if (r / "behavior.json").exists() else {}
    return m, e, b


def codex_ctx(name):
    """Largest per-request input (= context) in a Codex rollout; Codex's exec --json does not report it."""
    ro = RUNS / name / "raw/codex_rollout.jsonl"
    best = 0
    if ro.exists():
        for l in ro.read_text().splitlines():
            p = json.loads(l).get("payload") or {}
            if p.get("type") == "token_count":
                best = max(best, ((p.get("info") or {}).get("last_token_usage") or {}).get("input_tokens", 0))
    return best or None


# USD per token (input, cached input, output): Freehand v0.1.1's table (runtime/agent.py PRICING, standard rates), so
# that Codex's estimate is comparable to Freehand's own cost_usd. Every request in these runs is below 272k tokens.
PRICES = {"gpt-6.2-astra": (8e-6, 0.4e-6, 40e-6), "gpt-6.2-sol": (2e-6, 0.1e-6, 10e-6)}


def usage(m):
    u = m.get("usage") or {}
    inp = u.get("input_tokens", 0)
    cached = u.get("cached_tokens", u.get("cached_input_tokens", 0))
    out = u.get("output_tokens", 0)
    cost = u.get("cost_usd")
    if cost is None:   # Codex does not report a cost: the same per-model list prices as Freehand's estimate
        pin, pcached, pout = PRICES[m.get("model", "gpt-6.2-astra")]
        cost = (inp - cached) * pin + cached * pcached + out * pout
    return inp, cached, out, cost


def row(names):
    ms, es, bs = zip(*(load(n) for n in names))
    files = sum(e.get("files", 0) for e in es)
    inp = sum(usage(m)[0] for m in ms); cached = sum(usage(m)[1] for m in ms); out = sum(usage(m)[2] for m in ms)
    cost = sum(usage(m)[3] for m in ms)
    # pooled accuracy: weight per-run rates by documents (exact) / slots (fields)
    def pooled(key, sub=None, w="files"):
        num = den = 0
        for e in es:
            v = e.get(key) if sub is None else (e.get(key) or {}).get(sub)
            if v is None:
                continue
            k = e.get(w, 0) if w == "files" else (e["fields"]["billed_amount"]["slots"] if w == "slots" else 1)
            num += v * k; den += k
        return num / den if den else None
    # runs with no in-scope field slots (e.g. only an out-of-scope document) have accuracy None: skip them
    ok = [e for e in es if e and e["field_micro"]["accuracy"] is not None]
    acc_num = sum(e["field_micro"]["accuracy"] * sum(f["slots"] for f in e["fields"].values()) for e in ok)
    acc_den = sum(sum(f["slots"] for f in e["fields"].values()) for e in ok)
    return {
        "runs": len(names), "docs": files,
        "wall_s": sum(float(m.get("wall_s", 0)) for m in ms),
        "status": ",".join(sorted({str(m.get("status")) for m in ms})),
        "doc_exact": pooled("doc_exact_match_rate"), "doc_exact_wo_items": pooled("doc_exact_match_rate_excluding_line_items"),
        "status_acc": pooled("status_accuracy"),
        "field_acc": acc_num / acc_den if acc_den else None,
        "halluc": sum(e["hallucination"]["non_null_where_truth_null"] for e in es),
        "spurious": sum(e["hallucination"]["spurious_records"] for e in es),
        "item_omission": (sum(e["line_items"]["truth"] - e["line_items"]["matched"] for e in es) / max(1, sum(e["line_items"]["truth"] for e in es))),
        "evidence_page": pooled("evidence", "page_accuracy"),
        "schema_valid": all(e.get("schema_file_valid") for e in es),
        "silent": sum(len(e["bpo"]["silent_error_docs"]) for e in es),
        "false_review": sum(len(e["bpo"]["false_review_docs"]) for e in es),
        "reduction": pooled("bpo", "human_review_reduction_rate"),
        "input": inp, "cached": cached, "output": out, "cost": cost, "cost_per_doc": cost / files if files else None,
        "ctx_max": max((m.get("context_max_tokens") or codex_ctx(n) or 0) for m, n in zip(ms, names)) or None,
        "tool_calls": sum(m.get("tool_calls_completed", 0) for m in ms),
        "nonzero": sum(m.get("tool_calls_nonzero_exit", 0) for m in ms),
        "ctx_edits": sum(m.get("context_self_edits", 0) or 0 for m in ms),
        "images": sum((b.get("images_viewed", 0) if b.get("agent") == "codex" else (m.get("images_viewed", 0) or 0)) for b, m in zip(bs, ms)),
        "ocr_calls": sum((b.get("category_counts") or {}).get("ocr_tesseract", 0) for b in bs),
    }


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def main():
    rows = []
    for a in sys.argv[1:]:
        names = sorted(p.name for p in RUNS.glob(a)) if a.endswith("*") else [a]
        rows.append((a, row(names)))
    cols = [("docs", "docs"), ("wall_s", "time s"), ("doc_exact", "doc exact"), ("doc_exact_wo_items", "doc exact (no items)"),
            ("status_acc", "status"), ("field_acc", "field acc"), ("halluc", "halluc."), ("spurious", "spurious rec"),
            ("item_omission", "item omission"), ("evidence_page", "evid. page"), ("schema_valid", "schema"),
            ("silent", "silent err"), ("false_review", "false review"), ("reduction", "review reduction"),
            ("input", "input tok"), ("cached", "cached"), ("output", "output tok"), ("cost", "est. $"), ("cost_per_doc", "$/doc"),
            ("ctx_max", "max ctx"), ("tool_calls", "tools"), ("nonzero", "nonzero"), ("ctx_edits", "ctx edits"),
            ("images", "images viewed"), ("ocr_calls", "OCR cmds")]
    print("| metric | " + " | ".join(n for n, _ in rows) + " |")
    print("|---|" + "---:|" * len(rows))
    for k, lab in cols:
        vals = []
        for _, r in rows:
            v = r[k]
            if k in ("doc_exact", "doc_exact_wo_items", "status_acc", "field_acc", "item_omission", "evidence_page", "reduction"):
                vals.append(pct(v))
            elif k in ("cost", "cost_per_doc"):
                vals.append(f"${v:.2f}" if v is not None else "n/a")
            elif isinstance(v, float):
                vals.append(f"{v:,.0f}")
            elif isinstance(v, int) and not isinstance(v, bool):
                vals.append(f"{v:,}")
            else:
                vals.append(str(v))
        print(f"| {lab} | " + " | ".join(vals) + " |")


if __name__ == "__main__":
    main()
