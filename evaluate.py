"""서사정체성 AI 평정 파일럿 평가 도구.

Python 표준 라이브러리만 사용합니다. AI 평정을 수행하는 모델은 아직 연결되지 않았습니다.
인간 및 AI 평정 점수가 포함된 CSV를 읽어 기초 일치도/오차 지표를 계산합니다.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
REQUIRED = {"case_id", "dimension", "human_score", "ai_score"}


def read_ratings(path: Path) -> list[dict[str, object]]:
    if not path.is_file():
        raise FileNotFoundError(f"평가용 CSV 파일을 찾을 수 없습니다: {path}")

    rows: list[dict[str, object]] = []
    seen: set[tuple[str, str]] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV 열이 부족합니다: {', '.join(sorted(missing))}")

        for line_number, record in enumerate(reader, start=2):
            case_id = (record["case_id"] or "").strip()
            dimension = (record["dimension"] or "").strip()
            if not case_id or not dimension:
                raise ValueError(f"{line_number}행: case_id, dimension이 비어 있습니다")
            key = case_id, dimension
            if key in seen:
                raise ValueError(f"{line_number}행: 중복된 case_id × dimension: {key}")
            seen.add(key)
            try:
                human = float(record["human_score"])
                ai = float(record["ai_score"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{line_number}행: 점수를 숫자로 입력해 주세요") from exc
            if not math.isfinite(human) or not math.isfinite(ai):
                raise ValueError(f"{line_number}행: NaN/무한대는 허용되지 않습니다")
            rows.append({"case_id": case_id, "dimension": dimension,
                         "human_score": human, "ai_score": ai})

    if not rows:
        raise ValueError("평가할 데이터가 없습니다")
    return rows


def metrics(rows: list[dict[str, object]]) -> dict[str, object]:
    if not rows:
        raise ValueError("비어 있는 데이터")
    diffs = [float(r["ai_score"]) - float(r["human_score"]) for r in rows]
    eps = 1e-9
    return {
        "n": len(rows),
        "mae": round(mean(abs(d) for d in diffs), 4),
        "rmse": round(math.sqrt(mean(d * d for d in diffs)), 4),
        "mean_bias_ai_minus_human": round(mean(diffs), 4),
        "exact_agreement_pct": round(100 * mean(abs(d) < eps for d in diffs), 2),
        "within_one_point_pct": round(100 * mean(abs(d) <= 1 + eps for d in diffs), 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="AI와 인간 평정 비교: 파일럿 평가")
    parser.add_argument("--input", type=Path, default=ROOT / "examples" / "synthetic_ratings.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "evaluation_latest.json")
    parser.add_argument("--model-name", default="demo-no-model")
    parser.add_argument("--prompt-version", default="pilot-v0")
    args = parser.parse_args()
    ratings = read_ratings(args.input)
    groups: dict[str, list[dict[str, object]]] = {}
    for row in ratings:
        groups.setdefault(str(row["dimension"]), []).append(row)

    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "input_filename": args.input.name,
        "model_name": args.model_name,
        "prompt_version": args.prompt_version,
        "warning": "기초 평가만 계산합니다. ICC/가중 kappa/타당도 검증은 별도로 필요합니다. 샘플 점수는 가상 데이터입니다.",
        "overall": metrics(ratings),
        "by_dimension": {name: metrics(group) for name, group in sorted(groups.items())},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("서사정체성 AI 평정 - 파일럿 평가")
    print("※ 현재 파일은 AI 모델을 호출하지 않습니다. 제공된 두 점수를 비교합니다.")
    for name, result in report["by_dimension"].items():
        print(f"- {name}: n={result['n']}, MAE={result['mae']}, "
              f"정확히 일치={result['exact_agreement_pct']}%")
    print(f"평가 결과 저장: {args.output.resolve()}")


if __name__ == "__main__":
    main()
