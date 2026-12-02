"""Evaluation script for the AI Product Listing QC Agent.

Usage (from backend/):
    $env:MOCK_AI="true"; python scripts/evaluate_agent.py
    $env:MOCK_AI="false"; python scripts/evaluate_agent.py --no-verify
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

if not os.environ.get("GROQ_API_KEY") and "MOCK_AI" not in os.environ:
    os.environ["MOCK_AI"] = "true"

from app.core.config import settings
from app.services.evaluation_service import evaluation_service


def _summarize_split(items: list[dict], split_name: str) -> None:
    sub = [x for x in items if x.get("split") == split_name and "error" not in x]
    if not sub:
        return
    tp = sum(x["true_positives"] for x in sub)
    fp = sum(x["false_positives"] for x in sub)
    fn = sum(x["false_negatives"] for x in sub)
    p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    print(f"  {split_name:<10} | products={len(sub)} | TP={tp:>2} FP={fp:>2} FN={fn:>2} | P={p:.3f} R={r:.3f}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the AI Product Listing QC Agent")
    parser.add_argument("--no-verify", action="store_true", help="Alias for --mode no_verify")
    parser.add_argument(
        "--mode",
        choices=["no_verify", "repair_only", "full"],
        default=None,
        help="Ablation mode: no_verify, repair_only, or full (default: full)",
    )
    parser.add_argument("--include-holdout", action="store_true", help="Include data/holdout/* (11 products total)")
    parser.add_argument("--pause", type=float, default=0.0, help="Seconds to pause between products")
    parser.add_argument("--cache-llm", action="store_true", help="Cache/replay LLM responses on disk by prompt hash")
    parser.add_argument("--input-cost-per-m", type=float, default=None, help="Override input token price ($ per 1M tokens)")
    parser.add_argument("--output-cost-per-m", type=float, default=None, help="Override output token price ($ per 1M tokens)")
    parser.add_argument("--json-out", type=str, default=None, help="Optional path to save full JSON evaluation report")
    args = parser.parse_args()

    eval_mode = args.mode or ("no_verify" if args.no_verify else "full")
    print("=" * 78)
    print("AI Product Listing QC Agent - Evaluation Report")
    print(f"Mode: {'MOCK_AI' if settings.EFFECTIVE_MOCK_AI else f'Groq ({settings.EFFECTIVE_MODEL})'} | Ablation: {eval_mode} | Cache: {args.cache_llm}")
    print("=" * 78)

    report = evaluation_service.run_evaluation(
        include_samples=True,
        include_holdout=args.include_holdout,
        mode=eval_mode,
        pause_sec=args.pause,
        cache_llm=args.cache_llm,
        input_cost_per_m=args.input_cost_per_m,
        output_cost_per_m=args.output_cost_per_m,
    )
    overall = report["overall"]

    print("\n--- Overall Metrics ---")
    if overall.get("degraded"):
        print("STATUS: DEGRADED (one or more products had llm_status != 'ok'; excluded from clean P/R)")
    print(f"Precision:                {overall['precision']:.3f}")
    print(f"Recall:                   {overall['recall']:.3f}")
    print(f"Fabricated Evidence Rate: {overall['fabricated_evidence_rate']:.3f}")
    print(f"Total Findings:           {overall['total_findings']} (verified={overall['verified_findings']}, unverified={overall['unverified_findings']})")
    print(f"Avg Breakdown (ms):       det={overall['avg_det_ms']}ms | llm={overall['avg_llm_ms']}ms | verify={overall['avg_verify_ms']}ms")
    print(f"Extrapolated Latency/1k:  {overall['latency_per_1000_sec']:.1f}s")
    print(f"Extrapolated Cost/1k:     ${overall['cost_per_1000_usd']:.4f} (in=${overall['pricing_per_1m_usd']['input']}/1M, out=${overall['pricing_per_1m_usd']['output']}/1M, tokens={overall['total_tokens']})")

    print("\n--- Dev vs Holdout Summary ---")
    for name, s in report["splits"].items():
        print(f"  {name:<10} | products={s['products']} | TP={s['tp']:>2} FP={s['fp']:>2} FN={s['fn']:>2} | P={s['precision']:.3f} R={s['recall']:.3f} | fab={s['fabricated_evidence_rate']:.3f}")

    if args.json_out:
        import json
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nSaved JSON report to {out_path}")

    print("\n--- Per-Category Precision & Recall ---")
    for cat, m in overall["per_category_metrics"].items():
        print(f"  {cat:<24} TP={m['tp']:>2} FP={m['fp']:>2} FN={m['fn']:>2} | P={m['precision']:.3f} R={m['recall']:.3f}")

    print("\n--- Split Summary (Tuned vs Untuned vs True Holdout) ---")
    for sp in ("tuned", "untuned", "true_holdout"):
        _summarize_split(report["by_product"], sp)

    print("\n--- Per-Product Results ---")
    for item in report["by_product"]:
        if "error" in item:
            print(f"  {item['product']}: ERROR - {item['error']}")
            continue
        print(
            f"  {item['product']:<20} [{item['split']:<7}] | llm={item.get('llm_status','?'):<6} | status={item['qc_status']:<16} | "
            f"det={item['findings_detected']:>2} exp={item['expected_findings']:>2} | "
            f"TP={item['true_positives']:>2} FP={item['false_positives']:>2} FN={item['false_negatives']:>2} | "
            f"P={item['precision']:.2f} R={item['recall']:.2f} | unv={item['unverified_findings']} | {item['processing_time_sec']:.3f}s"
        )
        if item.get("expected_labels"):
            print(f"      Expected ({len(item['expected_labels'])}): " + "; ".join(item["expected_labels"]))
        for fp_item in item.get("fp_details", []):
            print(f"      FP [{fp_item['category']}] ({fp_item['section']}): {fp_item['quote']!r} - {fp_item['explanation'][:80]}")
        for fn_item in item.get("fn_details", []):
            print(f"      FN [{fn_item['category']}]: {fn_item['description']}")

    print("=" * 78)


if __name__ == "__main__":
    main()
