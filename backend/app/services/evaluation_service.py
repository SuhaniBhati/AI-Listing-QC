"""Evaluation service for measuring QC agent performance per category and split."""

from __future__ import annotations

import json
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from app.agents.qc_agent import qc_agent
from app.core.config import settings
from app.core.logging import get_logger
from app.services.parser_service import listing_parser
from app.services.routing_service import calculate_listing_status
from app.services.verification_service import verification_service

logger = get_logger(__name__)

# Published Groq per-1M token pricing (USD): (input_per_m, output_per_m)
MODEL_PRICING_PER_M: dict[str, tuple[float, float]] = {
    "openai/gpt-oss-20b": (0.17, 0.36),
    "llama-3.3-70b-versatile": (0.59, 0.79),
}
DEFAULT_INPUT_COST_PER_M = 0.17
DEFAULT_OUTPUT_COST_PER_M = 0.36

TUNED_PRODUCTS = {
    "NVB-X2-BLK",
    "NVB-X2-BLK-appendix",
    "product_01",
    "product_02",
    "product_03",
    "product_04",
    "product_05",
}
UNTUNED_PRODUCTS = {"product_06_pb10k"}


def resolve_token_pricing(
    input_cost_per_m: float | None = None,
    output_cost_per_m: float | None = None,
) -> tuple[float, float]:
    """Resolve ($/1M input, $/1M output) from explicit args, Settings, or model lookup."""
    default_in, default_out = MODEL_PRICING_PER_M.get(
        settings.EFFECTIVE_MODEL,
        (DEFAULT_INPUT_COST_PER_M, DEFAULT_OUTPUT_COST_PER_M),
    )
    in_rate = (
        input_cost_per_m
        if input_cost_per_m is not None
        else (settings.LLM_INPUT_COST_PER_M if settings.LLM_INPUT_COST_PER_M > 0 else default_in)
    )
    out_rate = (
        output_cost_per_m
        if output_cost_per_m is not None
        else (settings.LLM_OUTPUT_COST_PER_M if settings.LLM_OUTPUT_COST_PER_M > 0 else default_out)
    )
    return in_rate, out_rate


def _findings_match(detected, expected: dict[str, Any]) -> bool:
    """Match rule: category matches AND (evidence path or quote overlaps)."""
    det_cat = detected.category.value if hasattr(detected.category, "value") else str(detected.category)
    if det_cat != expected.get("category", ""):
        return False

    exp_path = (expected.get("evidence_path") or "").lower()
    exp_quote = (expected.get("quote") or "").lower()
    exp_pol = (expected.get("policy_id") or "").lower()

    if not exp_path and not exp_quote and not exp_pol:
        return True

    det_paths = {(e.path or "").lower() for e in detected.evidence if e.path}
    det_pols = {(e.policy_id or "").lower() for e in detected.evidence if e.policy_id}
    det_quote = (detected.listing_location.quote or "").lower()

    if exp_path and any(exp_path in dp or dp in exp_path for dp in det_paths):
        return True
    if exp_pol and exp_pol in det_pols:
        return True
    if exp_quote and det_quote and (exp_quote in det_quote or det_quote in exp_quote):
        return True
    # Also match if quote tokens overlap substantially
    if exp_quote and det_quote:
        eq_toks = set(exp_quote.split())
        dq_toks = set(det_quote.split())
        if eq_toks and dq_toks and len(eq_toks & dq_toks) / min(len(eq_toks), len(dq_toks)) >= 0.5:
            return True
    return False


class EvaluationService:
    """Runs QC on sample & synthetic datasets and calculates per-category precision/recall."""

    def run_evaluation(
        self,
        db=None,
        data_dir: Path | None = None,
        include_samples: bool = True,
        include_holdout: bool = False,
        verify: bool = True,
        mode: str | None = None,
        pause_sec: float = 0.0,
        cache_llm: bool = False,
        input_cost_per_m: float | None = None,
        output_cost_per_m: float | None = None,
    ) -> dict[str, Any]:
        """Run evaluation in one of 3 ablation modes: 'no_verify', 'repair_only', or 'full'."""
        import app.agents.qc_agent as qc_agent_mod
        from app.agents.groq_client import CachedAIClient

        orig_get_client = qc_agent_mod.get_ai_client
        if cache_llm:
            cache_dir = settings.DATA_DIR / ".llm_cache"
            qc_agent_mod.get_ai_client = lambda: CachedAIClient(orig_get_client(), cache_dir)
        try:
            return self._run_evaluation_inner(
                db=db,
                data_dir=data_dir,
                include_samples=include_samples,
                include_holdout=include_holdout,
                verify=verify,
                mode=mode,
                pause_sec=pause_sec,
                input_cost_per_m=input_cost_per_m,
                output_cost_per_m=output_cost_per_m,
            )
        finally:
            qc_agent_mod.get_ai_client = orig_get_client

    def _run_evaluation_inner(
        self,
        db=None,
        data_dir: Path | None = None,
        include_samples: bool = True,
        include_holdout: bool = False,
        verify: bool = True,
        mode: str | None = None,
        pause_sec: float = 0.0,
        input_cost_per_m: float | None = None,
        output_cost_per_m: float | None = None,
    ) -> dict[str, Any]:
        eval_mode = mode or ("full" if verify else "no_verify")
        enable_repair = eval_mode in ("repair_only", "full")
        enable_verify_gate = eval_mode == "full"

        product_dirs: list[Path] = []

        if data_dir is not None:
            if data_dir.exists():
                product_dirs.extend(sorted(p for p in data_dir.iterdir() if p.is_dir()))
        else:
            if include_samples:
                samples_dir = settings.DATA_DIR / "samples"
                if samples_dir.exists():
                    product_dirs.extend(sorted(p for p in samples_dir.iterdir() if p.is_dir()))
            synth_dir = settings.DATA_DIR / "synthetic"
            if synth_dir.exists():
                product_dirs.extend(sorted(p for p in synth_dir.iterdir() if p.is_dir()))
            if include_holdout:
                holdout_dir = settings.DATA_DIR / "holdout"
                if holdout_dir.exists():
                    product_dirs.extend(sorted(p for p in holdout_dir.iterdir() if p.is_dir()))

        all_metrics: list[dict[str, Any]] = []
        cat_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
        total_tp = total_fp = total_fn = 0
        total_fabricated = total_verified = total_findings = 0
        total_prompt_tokens = total_completion_tokens = 0
        total_time = 0.0
        total_det_ms = total_llm_ms = total_verify_ms = 0.0
        category_counts: Counter[str] = Counter()

        for product_dir in product_dirs:
            spec_path = product_dir / "spec_sheet.json"
            listing_path = product_dir / "listing.md"
            expected_path = product_dir / "expected_findings.json"

            if not spec_path.exists() or not listing_path.exists():
                continue

            start = time.perf_counter()
            try:
                spec = json.loads(spec_path.read_text(encoding="utf-8"))
                listing_text = listing_path.read_text(encoding="utf-8")
                expected: list[dict[str, Any]] = []
                if expected_path.exists():
                    expected = json.loads(expected_path.read_text(encoding="utf-8"))

                listing_id = spec.get("sku", product_dir.name)
                parsed = listing_parser.parse(listing_text)
                skip_verification = eval_mode == "no_verify"
                findings = qc_agent.run(
                    parsed,
                    spec,
                    listing_id,
                    enable_repair=enable_repair,
                    skip_verification=skip_verification,
                )
                llm_status = getattr(qc_agent, "last_llm_status", "ok")

                usage = getattr(qc_agent, "last_usage", {})
                timings = getattr(qc_agent, "last_timings", {})
                total_prompt_tokens += usage.get("prompt_tokens", 0)
                total_completion_tokens += usage.get("completion_tokens", 0)
                total_det_ms += timings.get("det_ms", 0.0)
                total_llm_ms += timings.get("llm_ms", 0.0)

                # Always run verifier to measure fabricated-evidence rate truthfully
                tv0 = time.perf_counter()
                vr_results = verification_service.verify_findings(
                    findings, spec, listing_text, parsed_listing=parsed
                )
                verify_ms = round((time.perf_counter() - tv0) * 1000, 2)
                total_verify_ms += verify_ms

                verified_count = sum(1 for vr in vr_results if vr.is_verified)
                unverified_count = len(vr_results) - verified_count
                qc_status = (
                    calculate_listing_status(vr_results, llm_status=llm_status)
                    if enable_verify_gate
                    else eval_mode
                )

                elapsed = time.perf_counter() - start
                total_time += elapsed

                for f in findings:
                    cat = f.category.value if hasattr(f.category, "value") else str(f.category)
                    category_counts[cat] += 1

                # Greedy bipartite matching between detected findings and expected labels
                matched_exp: set[int] = set()
                matched_det: set[int] = set()
                for di, det in enumerate(findings):
                    for ei, exp in enumerate(expected):
                        if ei in matched_exp:
                            continue
                        if _findings_match(det, exp):
                            matched_exp.add(ei)
                            matched_det.add(di)
                            cat = exp.get("category", "")
                            cat_stats[cat]["tp"] += 1
                            break

                fp_list = []
                for di, det in enumerate(findings):
                    if di not in matched_det:
                        cat = det.category.value if hasattr(det.category, "value") else str(det.category)
                        cat_stats[cat]["fp"] += 1
                        fp_list.append({
                            "category": cat,
                            "section": det.listing_location.section,
                            "quote": det.listing_location.quote,
                            "explanation": det.explanation,
                        })

                fn_list = []
                for ei, exp in enumerate(expected):
                    if ei not in matched_exp:
                        cat = exp.get("category", "")
                        cat_stats[cat]["fn"] += 1
                        fn_list.append({
                            "category": cat,
                            "description": exp.get("description", ""),
                        })

                tp = len(matched_det)
                fp = len(fp_list)
                fn = len(fn_list)

                total_tp += tp
                total_fp += fp
                total_fn += fn
                total_fabricated += unverified_count
                total_verified += verified_count
                total_findings += len(findings)

                precision = tp / (tp + fp) if (tp + fp) > 0 else (1.0 if len(expected) == 0 else 0.0)
                recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0

                split = (
                    "true_holdout"
                    if product_dir.parent.name == "holdout"
                    else "untuned"
                    if product_dir.name in UNTUNED_PRODUCTS
                    else "tuned"
                )

                all_metrics.append({
                    "product": product_dir.name,
                    "split": split,
                    "llm_status": llm_status,
                    "findings_detected": len(findings),
                    "expected_findings": len(expected),
                    "expected_labels": [
                        f"[{e.get('category', '')}] {e.get('description', '')}"
                        for e in expected
                    ],
                    "verified_findings": verified_count,
                    "unverified_findings": unverified_count,
                    "true_positives": tp,
                    "false_positives": fp,
                    "false_negatives": fn,
                    "fp_details": fp_list,
                    "fn_details": fn_list,
                    "precision": round(precision, 3),
                    "recall": round(recall, 3),
                    "processing_time_sec": round(elapsed, 4),
                    "qc_status": qc_status,
                })
                if pause_sec > 0 and product_dir != product_dirs[-1]:
                    time.sleep(pause_sec)
            except Exception as e:
                logger.error("Evaluation failed for %s: %s", product_dir.name, e)
                all_metrics.append({"product": product_dir.name, "error": str(e)})

        per_category = {}
        for cat, st in sorted(cat_stats.items()):
            p = st["tp"] / (st["tp"] + st["fp"]) if (st["tp"] + st["fp"]) > 0 else 0.0
            r = st["tp"] / (st["tp"] + st["fn"]) if (st["tp"] + st["fn"]) > 0 else 0.0
            per_category[cat] = {
                "tp": st["tp"], "fp": st["fp"], "fn": st["fn"],
                "precision": round(p, 3), "recall": round(r, 3),
            }

        overall_precision = total_tp / (total_tp + total_fp) if (total_tp + total_fp) > 0 else 0.0
        overall_recall = total_tp / (total_tp + total_fn) if (total_tp + total_fn) > 0 else 0.0
        fabricated_rate = total_fabricated / total_findings if total_findings > 0 else 0.0

        in_rate, out_rate = resolve_token_pricing(input_cost_per_m, output_cost_per_m)
        n_products = max(len(all_metrics), 1)
        avg_latency = total_time / n_products
        cost_total = (total_prompt_tokens / 1e6) * in_rate + (total_completion_tokens / 1e6) * out_rate
        cost_per_1000 = (cost_total / n_products) * 1000

        degraded = any(m.get("llm_status") != "ok" or "error" in m for m in all_metrics)

        def _agg(items: list[dict[str, Any]]) -> dict[str, Any]:
            valid_items = [x for x in items if "error" not in x]
            s_tp = sum(x["true_positives"] for x in valid_items)
            s_fp = sum(x["false_positives"] for x in valid_items)
            s_fn = sum(x["false_negatives"] for x in valid_items)
            s_unv = sum(x["unverified_findings"] for x in valid_items)
            s_det = sum(x["findings_detected"] for x in valid_items)
            return {
                "products": len(valid_items),
                "tp": s_tp,
                "fp": s_fp,
                "fn": s_fn,
                "precision": round(s_tp / (s_tp + s_fp), 3) if (s_tp + s_fp) > 0 else 0.0,
                "recall": round(s_tp / (s_tp + s_fn), 3) if (s_tp + s_fn) > 0 else 0.0,
                "fabricated_evidence_rate": round(s_unv / s_det, 3) if s_det > 0 else 0.0,
            }

        tuned_items = [x for x in all_metrics if x.get("split") == "tuned"]
        untuned_items = [x for x in all_metrics if x.get("split") == "untuned"]
        true_holdout_items = [x for x in all_metrics if x.get("split") == "true_holdout"]

        return {
            "overall": {
                "degraded": degraded,
                "precision": round(overall_precision, 3),
                "recall": round(overall_recall, 3),
                "fabricated_evidence_rate": round(fabricated_rate, 3),
                "total_findings": total_findings,
                "verified_findings": total_verified,
                "unverified_findings": total_fabricated,
                "by_category": dict(category_counts),
                "per_category_metrics": per_category,
                "latency_per_1000_sec": round(avg_latency * 1000, 2),
                "avg_det_ms": round(total_det_ms / n_products, 2),
                "avg_llm_ms": round(total_llm_ms / n_products, 2),
                "avg_verify_ms": round(total_verify_ms / n_products, 2),
                "cost_per_1000_usd": round(cost_per_1000, 4),
                "pricing_per_1m_usd": {"input": in_rate, "output": out_rate},
                "prompt_tokens": total_prompt_tokens,
                "completion_tokens": total_completion_tokens,
                "total_tokens": total_prompt_tokens + total_completion_tokens,
            },
            "splits": {
                "tuned": _agg(tuned_items),
                "untuned": _agg(untuned_items),
                "true_holdout": _agg(true_holdout_items),
            },
            "by_product": all_metrics,
        }


evaluation_service = EvaluationService()
