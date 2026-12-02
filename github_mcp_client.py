"""Upload ONLY synthetic aggregate NarrativeAI evaluation summaries via GitHub Remote MCP.

Safe by default: without --upload, print an allowlisted preview and send nothing.
The v1.2 pilot refuses live/participant data. No raw narratives or score-level evidence.
The official *remote MCP* is used, not Git CLI or the GitHub REST API.
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from getpass import getpass
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any
from uuid import uuid4

OWNER = "KoreanJay"
REPO = "NarrativeAI"
BRANCH = "main"
MCP_URL = "https://api.githubcopilot.com/mcp/"
ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "results" / "multi_agent_summary_local.json"
MAX_INPUT_BYTES = 128_000
MAX_REPORT_BYTES = 20_000
MODE = "deterministic_mock_NOT_REAL_AI"
SAFE_IDENTIFIER = re.compile(r"^[a-zA-Z0-9_./:+-]{1,100}$")
SAFE_DIMENSION = re.compile(r"^[a-z][a-z0-9_]{0,49}$")


class UploadError(Exception):
    """Expected failure, with a safe-to-display error message."""


def nonnegative_int(value: Any, name: str) -> int:
    if type(value) is not int or value < 0 or value > 1_000_000:
        raise UploadError(f"잘못된 집계 수치: {name}")
    return value


def metric(value: Any, name: str, max_value: float) -> float | None:
    if value is None:
        return None
    if type(value) not in (float, int) or not 0 <= value <= max_value:
        raise UploadError(f"잘못된 지표: {name}")
    return round(float(value), 4)


def safe_id(value: Any, name: str) -> str:
    if not isinstance(value, str) or not SAFE_IDENTIFIER.fullmatch(value):
        raise UploadError(f"허용되지 않는 버전/모델 식별자: {name}")
    return value


def prepare_report(raw: Any) -> dict[str, Any]:
    """Build a strict allowlist; never forward extra source fields or free text."""
    if not isinstance(raw, dict) or raw.get("mode") != MODE:
        raise UploadError("v1.2는 가상 시뮬레이션 집계 결과만 업로드할 수 있습니다")
    models = raw.get("models")
    dims = raw.get("by_dimension")
    if not isinstance(models, dict) or set(models) != {"A", "B"}:
        raise UploadError("모델 정보가 예상한 구조와 다릅니다")
    if not isinstance(dims, dict) or not (1 <= len(dims) <= 20):
        raise UploadError("차원별 집계 정보가 없거나 잘못됐습니다")
    safe_dims: dict[str, dict[str, int]] = {}
    for dimension, values in sorted(dims.items()):
        if not isinstance(dimension, str) or not SAFE_DIMENSION.fullmatch(dimension):
            raise UploadError("평정 차원 이름이 안전한 형식이 아닙니다")
        if not isinstance(values, dict):
            raise UploadError("차원별 집계 형식 오류")
        cases = nonnegative_int(values.get("cases"), "cases")
        review = nonnegative_int(values.get("needs_review"), "needs_review")
        if review > cases:
            raise UploadError("검토 건수가 사례 수를 초과합니다")
        safe_dims[dimension] = {"cases": cases, "needs_review": review}
    total_dimensions = nonnegative_int(raw.get("total_case_dimensions"), "total_case_dimensions")
    attempts = nonnegative_int(raw.get("total_rating_attempts"), "total_rating_attempts")
    complete = nonnegative_int(raw.get("completed_rating_attempts"), "completed_rating_attempts")
    matched = nonnegative_int(raw.get("matched_a_b_runs"), "matched_a_b_runs")
    reviews = nonnegative_int(raw.get("human_review_queue_count"), "human_review_queue_count")
    repeats = nonnegative_int(raw.get("repeats_per_agent"), "repeats_per_agent")
    if (total_dimensions < 1 or attempts < 1 or repeats < 1 or complete > attempts
            or sum(x["cases"] for x in safe_dims.values()) != total_dimensions
            or sum(x["needs_review"] for x in safe_dims.values()) != reviews):
        raise UploadError("집계 값 사이에 모순이 있습니다")
    timestamp = raw.get("created_at_utc")
    if not isinstance(timestamp, str):
        raise UploadError("실행 시각이 누락됐습니다")
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("no timezone")
        utc_time = parsed.astimezone(timezone.utc).isoformat()
    except ValueError as exc:
        raise UploadError("실행 시각 형식이 잘못됐습니다") from exc

    return {
        "report_schema": "narrativeai_mock_aggregate_v1",
        "data_classification": "synthetic_aggregate_only",
        "real_model_inference": False,
        "participant_data_included": False,
        "source_mode": MODE,
        "created_at_utc": utc_time,
        "rubric_version": safe_id(raw.get("rubric_version"), "rubric_version"),
        "prompt_version": safe_id(raw.get("prompt_version"), "prompt_version"),
        "model_ids": {"A": safe_id(models["A"], "models.A"), "B": safe_id(models["B"], "models.B")},
        "repeats_per_agent": repeats,
        "total_case_dimensions": total_dimensions,
        "total_rating_attempts": attempts,
        "completed_rating_attempts": complete,
        "matched_a_b_runs": matched,
        "cross_model_exact_agreement_pct": metric(
            raw.get("cross_model_exact_agreement_pct"), "cross_model_exact_agreement_pct", 100
        ),
        "cross_model_mae": metric(raw.get("cross_model_mae"), "cross_model_mae", 4),
        "human_review_queue_count": reviews,
        "by_dimension": safe_dims,
        "note": "Synthetic demonstration; not real AI accuracy, validation, or psychological evidence.",
    }


def read_summary(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise UploadError(f"평가 요약 파일을 찾을 수 없습니다: {path}")
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise UploadError("입력 파일 크기가 안전 제한을 초과했습니다")
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, UnicodeError) as exc:
        raise UploadError("평가 요약 JSON을 읽지 못했습니다") from exc
    return prepare_report(raw)


def report_text(report: dict[str, Any]) -> str:
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if len(text.encode("utf-8")) > MAX_REPORT_BYTES:
        raise UploadError("업로드 요약의 크기가 안전 제한을 초과했습니다")
    return text


def remote_path(text: str, *, now: datetime | None = None, unique: str | None = None) -> str:
    moment = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]
    nonce = unique or uuid4().hex[:8]
    if not re.fullmatch(r"[0-9a-f]{8}", nonce):
        raise UploadError("파일 식별자 형식 오류")
    return f"reports/mock_{moment.strftime('%Y%m%dT%H%M%SZ')}_{digest}_{nonce}.json"


@asynccontextmanager
async def github_session(token: str):
    """Support the official MCP Python SDK's v1 and v2 HTTP transports."""
    try:
        from mcp.client.session import ClientSession
        from mcp.client import streamable_http
    except ImportError as exc:
        raise UploadError("MCP SDK가 없습니다: python -m pip install mcp") from exc

    headers = {"Authorization": f"Bearer {token}", "X-MCP-Tools": "create_or_update_file"}
    # In v2 HTTP headers are supplied via httpx2; in v1 via the transport.
    if hasattr(streamable_http, "streamable_http_client"):
        try:
            import httpx2
        except ImportError as exc:
            raise UploadError("MCP v2의 HTTP 패키지(httpx2)가 설치되지 않았습니다") from exc
        timeout = httpx2.Timeout(30.0, read=300.0)
        async with httpx2.AsyncClient(headers=headers, timeout=timeout) as http_client:
            async with streamable_http.streamable_http_client(MCP_URL, http_client=http_client) as streams:
                async with ClientSession(streams[0], streams[1]) as session:
                    await session.initialize()
                    yield session
    elif hasattr(streamable_http, "streamablehttp_client"):
        async with streamable_http.streamablehttp_client(MCP_URL, headers=headers) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                yield session
    else:
        raise UploadError("지원하지 않는 MCP SDK 버전입니다")


async def send_with_session(session: Any, content: str, destination: str) -> None:
    """Call the *remote MCP tool*; do not use git push or the REST API."""
    tools = await session.list_tools()
    if "create_or_update_file" not in {tool.name for tool in tools.tools}:
        raise UploadError("서버에서 create_or_update_file 도구를 찾지 못했습니다. MCP 권한을 확인하세요")
    result = await session.call_tool("create_or_update_file", {
        "owner": OWNER,
        "repo": REPO,
        "branch": BRANCH,
        "path": destination,
        "message": "Record synthetic NarrativeAI evaluation summary via remote MCP",
        "content": content,
    })
    if getattr(result, "isError", False) or getattr(result, "is_error", False):
        raise UploadError("GitHub MCP가 쓰기 요청을 거절했습니다. 토큰 권한/경로를 확인하세요")


async def connect_and_send(token: str, content: str, destination: str) -> None:
    async with github_session(token) as session:
        await send_with_session(session, content, destination)


async def connect_and_check(token: str) -> list[str]:
    async with github_session(token) as session:
        tools = await session.list_tools()
        return [tool.name for tool in tools.tools]


def get_token() -> str:
    token = os.environ.get("GITHUB_MCP_TOKEN", "").strip()
    if not token:
        token = getpass("GitHub Fine-grained PAT 입력 (화면에 표시되지 않음): ").strip()
    if not token:
        raise UploadError("GitHub 토큰이 필요합니다")
    return token


def main() -> None:
    parser = argparse.ArgumentParser(description="NarrativeAI aggregate GitHub remote MCP pilot")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="로컬 집계 요약 JSON 경로")
    parser.add_argument("--upload", action="store_true", help="검토/승인 후 실제 MCP 업로드")
    parser.add_argument("--check", action="store_true", help="원격 MCP 도구 조회만 수행 (쓰기 없음)")
    args = parser.parse_args()
    try:
        if args.check:
            tools = asyncio.run(connect_and_check(get_token()))
            available = "create_or_update_file" in tools
            print("GitHub 원격 MCP 접속:", "도구 사용 가능" if available else "쓰기 도구 없음")
            print("서버에 노출된 도구:", ", ".join(tools))
            if not available:
                raise UploadError("파일 쓰기 도구를 사용할 수 없습니다")
            return

        report = read_summary(args.input)
        content = report_text(report)
        destination = remote_path(content)
        print("=== GitHub MCP 업로드 미리보기 (가상 집계만) ===")
        print("대상:", f"{OWNER}/{REPO} ({BRANCH})")
        print("경로:", destination)
        print(content)
        if not args.upload:
            print("[DRY RUN] 네트워크 요청/업로드 없음. 실제 업로드: python github_mcp_client.py --upload")
            return
        print("주의: GitHub에 새 커밋을 생성합니다. 공개 저장소라면 보고서도 공개될 수 있습니다.")
        decision = input("내용을 확인했다면 UPLOAD를 정확히 입력: ").strip()
        if decision != "UPLOAD":
            print("사용자가 승인하지 않아 업로드를 취소했습니다")
            return
        token = get_token()
        asyncio.run(connect_and_send(token, content, destination))
        print("MCP 서버가 오류를 반환하지 않았습니다. 업로드 내용은 GitHub에서 확인하세요:")
        print(f"https://github.com/{OWNER}/{REPO}/blob/{BRANCH}/{destination}")
        print("원격 저장소가 변경됐으므로, 다음 로컬 작업 전에 git pull --ff-only 하세요.")
    except UploadError as exc:
        parser.exit(1, f"[오류] {exc}\n")
    except (Exception, KeyboardInterrupt) as exc:
        # Do not echo arbitrary remote responses: they may include secrets.
        parser.exit(1, f"[오류] MCP 연결 또는 인증 실패 ({type(exc).__name__}). 권한/네트워크/SDK를 확인하세요.\n")


if __name__ == "__main__":
    main()
