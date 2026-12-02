"""Tests for the evaluation service."""

from app.services.evaluation_service import evaluation_service


def test_evaluation_runs_all_products():
    report = evaluation_service.run_evaluation(include_samples=True)
    overall = report["overall"]
    by_product = report["by_product"]

    assert len(by_product) == 8  # 2 samples + 6 synthetic
    assert 0.0 <= overall["precision"] <= 1.0
    assert 0.0 <= overall["recall"] <= 1.0
    assert overall["total_findings"] > 0
    assert "by_category" in overall
