"""NarrativeAI: 기본 Python 실행 환경 점검 (추가 라이브러리 불필요)."""
from pathlib import Path
import sys


def main() -> None:
    project_dir = Path(__file__).resolve().parent
    print("Narrative AI 준비 완료!")
    print(f"Python 버전: {sys.version.split()[0]}")
    print(f"프로젝트 폴더: {project_dir}")
    evaluation_file = project_dir / "evaluate.py"
    print(f"평가 프로그램: {'확인됨' if evaluation_file.is_file() else '찾을 수 없음'}")


if __name__ == "__main__":
    main()
