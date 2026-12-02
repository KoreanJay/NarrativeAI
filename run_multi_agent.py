"""Independent dual-rater pilot + repeatability + local human-review queue.

No third-party Python libraries. Demo mode never contacts an external API.
Live mode requires explicit opt-in and performs billable calls to two providers.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from statistics import mean

from agents import AgentError, PILOT_RUBRIC, PROMPT_VERSION, RUBRIC_VERSION, rate

ROOT = Path(__file__).resolve().parent


def load_cases(path: Path, limit: int) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not {"case_id", "narrative"} <= set(reader.fieldnames or []):
            raise ValueError("CSV에 case_id,narrative 열이 필요합니다")
        cases: list[dict[str, str]] = []
        seen: set[str] = set()
        for record in reader:
            case_id = (record.get("case_id") or "").strip()
            narrative = (record.get("narrative") or "").strip()
            if not case_id or not narrative or case_id in seen:
                raise ValueError("case_id 중복 또는 비어 있는 원문이 있습니다")
            seen.add(case_id)
            cases.append({"case_id": case_id, "narrative": narrative})
            if len(cases) >= limit:
                break
    if not cases:
        raise ValueError("입력 서사가 없습니다")
    return cases


def review_and_summary(rows: list[dict[str, object]]) -> tuple[list[dict[str, str]], dict[str, object]]:
    """Decide escalation from *independent* scores; keep raw evidence local."""
    groups: dict[tuple[str, str], list[dict[str, object]]] = {}
    for row in rows:
        groups.setdefault((str(row["case_id"]), str(row["dimension"])), []).append(row)
    queue: list[dict[str, str]] = []
    agreement_n = 0
    pair_count = 0
    model_differences: list[float] = []
    by_dimension: dict[str, dict[str, int]] = {}
    for (case_id, dimension), group in sorted(groups.items()):
        g = by_dimension.setdefault(dimension, {"cases": 0, "needs_review": 0})
        g["cases"] += 1
        valid = [r for r in group if r.get("status") == "ok"]
        a = [int(r["score"]) for r in valid if r["agent"] == "A"]
        b = [int(r["score"]) for r in valid if r["agent"] == "B"]
        reasons: list[str] = []
        if len(valid) != len(group) or not a or not b:
            reasons.append("missing_or_invalid_rating")
        if a and b:
            if len(set(a)) > 1 or len(set(b)) > 1:
                reasons.append("within_model_inconsistency")
            if abs(mean(a) - mean(b)) > 0:
                reasons.append("between_model_disagreement")
            # Paired runs compare like-for-like repetition numbers.
            a_r = {int(r["repeat"]): int(r["score"]) for r in valid if r["agent"] == "A"}
            b_r = {int(r["repeat"]): int(r["score"]) for r in valid if r["agent"] == "B"}
            for index in sorted(set(a_r) & set(b_r)):
                pair_count += 1
                agreement_n += (a_r[index] == b_r[index])
                model_differences.append(abs(a_r[index] - b_r[index]))
        # Predefined 10% deterministic audit sample of otherwise agreed cases.
        if not reasons and int(hashlib.sha256(f"{case_id}|{dimension}".encode()).hexdigest()[:8], 16) % 10 == 0:
            reasons.append("agreement_audit_sample")
        if reasons:
            g["needs_review"] += 1
            queue.append({"case_id": case_id, "dimension": dimension,
                          "reason": ";".join(reasons), "status": "pending_human_review"})
    summary = {
        "total_case_dimensions": len(groups),
        "total_rating_attempts": len(rows),
        "completed_rating_attempts": sum(r.get("status") == "ok" for r in rows),
        "matched_a_b_runs": pair_count,
        "cross_model_exact_agreement_pct": round(100 * agreement_n / pair_count, 2) if pair_count else None,
        "cross_model_mae": round(mean(model_differences), 4) if model_differences else None,
        "human_review_queue_count": len(queue),
        "by_dimension": by_dimension,
        "warning": "모델 간 비교이며 인간 기준 점수와의 타당도 평가가 아닙니다. Ragas/LLM judge/MCP 미연결.",
    }
    return queue, summary


def main() -> None:
    parser = argparse.ArgumentParser(description="NarrativeAI dual-agent pilot")
    parser.add_argument("--input", type=Path, default=ROOT / "examples" / "synthetic_narratives.csv")
    parser.add_argument("--limit", type=int, default=2)
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--live", action="store_true", help="실제 OpenAI + Anthropic API 호출(유료 가능)")
    parser.add_argument("--allow-external", action="store_true", help="외부로 입력 원문 전송을 명시적으로 승인")
    args = parser.parse_args()
    if not (1 <= args.limit <= 100) or not (1 <= args.repeats <= 10):
        parser.error("limit는 1~100, repeats는 1~10으로 설정해야 합니다")
    if args.live and not args.allow_external:
        parser.error("실제 API 호출에는 --allow-external을 함께 지정하세요")
    if args.live and args.limit * args.repeats * len(PILOT_RUBRIC) * 2 > 20:
        parser.error("파일럿 실수 방지를 위해 한 번에 최대 20개 API 요청만 허용합니다")
    if args.live:
        # The caller must pick concrete, currently supported models and approve prices.
        model_a = os.environ.get("OPENAI_MODEL_ID", "").strip()
        model_b = os.environ.get("ANTHROPIC_MODEL_ID", "").strip()
        if not model_a or not model_b:
            parser.error("OPENAI_MODEL_ID와 ANTHROPIC_MODEL_ID 환경변수를 지정하세요")
    else:
        model_a, model_b = "MOCK_A_NO_LLM", "MOCK_B_NO_LLM"
    cases = load_cases(args.input, args.limit)
    records: list[dict[str, object]] = []
    for case in cases:
        for dimension in PILOT_RUBRIC:
            for agent, provider, model_id in (("A", "openai", model_a), ("B", "anthropic", model_b)):
                for repetition in range(1, args.repeats + 1):
                    row: dict[str, object] = {
                        "case_id": case["case_id"], "dimension": dimension,
                        "agent": agent, "provider": provider, "model_id": model_id,
                        "repeat": repetition, "status": "ok",
                    }
                    try:
                        row.update(rate(case_id=case["case_id"], narrative=case["narrative"],
                                        dimension=dimension, provider=provider,
                                        model_id=model_id, repeat=repetition, live=args.live))
                    except AgentError as exc:
                        row["status"] = "error"
                        row["error"] = str(exc)
                    records.append(row)
    queue, summary = review_and_summary(records)
    result_dir = ROOT / "results"
    result_dir.mkdir(parents=True, exist_ok=True)
    raw_path = result_dir / "multi_agent_raw_local.json"
    summary_path = result_dir / "multi_agent_summary_local.json"
    queue_path = result_dir / "human_review_queue_local.csv"
    raw_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "live_api" if args.live else "deterministic_mock_NOT_REAL_AI",
        "rubric_version": RUBRIC_VERSION, "prompt_version": PROMPT_VERSION,
        "models": {"A": model_a, "B": model_b}, "repeats_per_agent": args.repeats,
        **summary,
    }
    summary_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    with queue_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["case_id", "dimension", "reason", "status"])
        writer.writeheader()
        writer.writerows(queue)
    print("NarrativeAI 두 모델 독립 평정 파일럿")
    print("실행 모드:", "실제 API" if args.live else "가상 시뮬레이션(LLM 미호출)")
    print("평정 요청:", len(records), "회 / 성공:", summary["completed_rating_attempts"])
    print("모델 간 정확 일치율:", summary["cross_model_exact_agreement_pct"], "%")
    print("인간 검토 대기:", len(queue), "건")
    print("로컬 결과 저장:", result_dir)
    print("주의: 현재 예시 평정 규칙으로는 심리학적 타당도를 주장할 수 없습니다.")


if __name__ == "__main__":
    main()
