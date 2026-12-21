"""Evaluation harness for measuring grounding, score consistency, and latency."""
import argparse
import json
from pathlib import Path
import time

from app.llm import ask_json
from app.profile import load_profile, profile_evidence
from app.workflow import run_jd_workflow

EVAL_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVAL_DIR / "results"

JUDGE_SYSTEM = """You are a strict fact-checker. Compare the generated headline and cover note against the candidate's real profile.
Return JSON:
{
  "unsupported_claims": ["list of any claims about college, degree, projects, tools, or responsibilities NOT in the profile"],
  "wrong_projects": ["list of any invented project names or project descriptions that contradict the profile"]
}
If everything is supported by the profile, return empty lists."""


def _judge(headline: str, cover_note: str, profile: dict) -> dict:
    user = (
        f"Real profile:\nName: {profile.get('name')}\n"
        f"College: {profile['education'].get('college')}\n"
        f"Degree: {profile['education'].get('degree')}\n"
        f"{profile_evidence(profile)}\n\n"
        f"Generated headline: {headline}\n"
        f"Generated cover note:\n{cover_note}"
    )
    return ask_json(JUDGE_SYSTEM, user)


def run_eval(limit: int = 15, label: str = "baseline") -> dict:
    jds = json.loads((EVAL_DIR / "jds.json").read_text(encoding="utf-8"))[:limit]
    profile = load_profile()

    unsupported_jds = 0
    total_unsupported = 0
    wrong_project_jds = 0
    latencies = []

    for i, jd_text in enumerate(jds, 1):
        t0 = time.perf_counter()
        res = run_jd_workflow(jd_text, save=False)
        latencies.append(time.perf_counter() - t0)

        verdict = _judge(res["tweaks"].headline_suggestion, res["cover_note"], profile)
        u = verdict.get("unsupported_claims", [])
        w = verdict.get("wrong_projects", [])
        if u:
            unsupported_jds += 1
            total_unsupported += len(u)
        if w:
            wrong_project_jds += 1
        print(f"[{i}/{len(jds)}] score={res['match'].score} unsupported={len(u)} wrong_proj={len(w)}")
        time.sleep(1)

    # Score consistency on first min(3, len(jds)) JDs
    max_diff = 0
    for jd_text in jds[: min(3, len(jds))]:
        scores = [run_jd_workflow(jd_text, save=False)["match"].score for _ in range(2)]
        max_diff = max(max_diff, abs(scores[0] - scores[1]))

    summary = {
        "label": label,
        "num_jds": len(jds),
        "unsupported_claim_rate": round(unsupported_jds / len(jds), 3) if jds else 0.0,
        "total_unsupported_claims": total_unsupported,
        "wrong_project_rate": round(wrong_project_jds / len(jds), 3) if jds else 0.0,
        "max_score_diff": max_diff,
        "avg_latency_sec": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        "llm_calls_per_jd": 5,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / f"{label}.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\nSummary:", json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--label", type=str, default="baseline")
    args = parser.parse_args()
    run_eval(limit=args.limit, label=args.label)
