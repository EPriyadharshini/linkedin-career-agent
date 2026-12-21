"""Compare baseline vs RAG evaluation results."""
import json
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def compare(baseline_name: str = "baseline.json", rag_name: str = "rag.json") -> None:
    b = json.loads((RESULTS_DIR / baseline_name).read_text(encoding="utf-8"))
    r = json.loads((RESULTS_DIR / rag_name).read_text(encoding="utf-8"))

    rows = [
        ("JDs evaluated", b["num_jds"], r["num_jds"]),
        ("Unsupported-claim rate", b["unsupported_claim_rate"], r["unsupported_claim_rate"]),
        ("Total unsupported claims", b["total_unsupported_claims"], r["total_unsupported_claims"]),
        ("Wrong-project rate", b["wrong_project_rate"], r["wrong_project_rate"]),
        ("Max score diff", b["max_score_diff"], r["max_score_diff"]),
        ("Avg latency (sec/JD)", b["avg_latency_sec"], r["avg_latency_sec"]),
        ("LLM calls per JD", b["llm_calls_per_jd"], r["llm_calls_per_jd"]),
    ]
    print(f"{'Metric':<28} | {'Baseline':<10} | {'RAG':<10}")
    print("-" * 54)
    for name, bv, rv in rows:
        print(f"{name:<28} | {str(bv):<10} | {str(rv):<10}")


if __name__ == "__main__":
    compare()
