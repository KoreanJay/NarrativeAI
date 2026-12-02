# NarrativeAI v1.2 — 외부 GitHub MCP 연동 (가상 데이터 전용)

**목표:** 기존 프로젝트의 가상 다중 LLM 평정 *집계 요약*을 GitHub의 **공식 원격 MCP**를 이용해 `KoreanJay/NarrativeAI`의 `reports/` 폴더에 저장합니다.

압축 해제 후 `github_mcp_client.py`, `GITHUB_MCP_SETUP.md`, `tests/test_github_mcp.py`, `tests/__init__.py`만 기존 프로젝트에 **추가**하세요. 기존 `agents.py`, `evaluate.py`, `run_multi_agent.py`, `.gitignore` 등을 교체하지 마세요.

## 기능과 한계

- GitHub 공식 Remote MCP: `https://api.githubcopilot.com/mcp/`
- 실제 MCP 도구 `create_or_update_file` 호출 (Git REST API나 `git push`로 대체하지 않음)
- 허용 목록의 집계 수치로만 JSON 재구성; 자유 텍스트/개별 서사/개인별 근거를 원격으로 보내지 않음
- **현재 버전은 `mode=deterministic_mock_NOT_REAL_AI`인 가상 파일만 허용. 실제 참가자 자료는 거부**
- 별도 플래그 없이 실행하면 **미리보기만** 수행. 실제 업로드는 `--upload` 실행 후 사용자 `UPLOAD` 입력이 필요
- 보고서에는 **가상 시뮬레이션임을 명시**. 모델 간 일치율은 인간 기준 정확도가 아님
- 실제 GitHub 인증/원격 서버까지의 엔드투엔드 테스트는 사용자 PC에서 수행해야 함

## 1. 파일 추가 및 로컬 테스트

PowerShell에서 현재 GitHub 프로젝트 루트로 이동한 상태에서 실행:

```powershell
python run_multi_agent.py
python -m unittest discover -s tests -v
python github_mcp_client.py
```

마지막 명령은 GitHub 로그인, 라이브러리 설치, 네트워크 연결 없이 **미리보기만** 출력합니다. `results/multi_agent_summary_local.json`이 없다면 먼저 `python run_multi_agent.py`를 실행하세요.

## 2. 먼저 새 코드만 GitHub에 저장

Git에 포함되는 파일을 확인한 뒤 다음을 실행합니다.

```powershell
git status
git add github_mcp_client.py GITHUB_MCP_SETUP.md tests/test_github_mcp.py tests/__init__.py
git diff --cached --name-only
git commit -m "Add GitHub remote MCP mock report uploader"
git push origin main
```

`results/`는 `.gitignore`에 의해 제외돼 있어야 합니다. `git status`에서 민감한 파일이 나타나면 진행하지 마세요.

## 3. GitHub 토큰 생성 (한 번만)

<https://github.com/settings/personal-access-tokens/new>

- **Fine-grained personal access token** 생성
- Resource owner: `KoreanJay`
- Repository access: **Only select repositories → NarrativeAI**
- Repository permissions: **Contents → Read and write** (Metadata 기본 읽기)
- 유효기간은 짧게 설정하고 사용하지 않으면 폐기

**토큰을 ChatGPT, .py 파일, README, GitHub 커밋, 터미널 명령어에 직접 붙여넣지 마세요.** 프로그램의 가려진 입력창에서만 입력하세요. Git `push` 인증과 MCP 토큰은 별개입니다. GitHub 저장소가 **Private**인지 확인하세요.

## 4. MCP SDK 설치 및 연결 점검

```powershell
python -m pip install mcp
python github_mcp_client.py --check
```

`--check`는 로그인용 토큰을 가려서 입력받고 서버에서 도구 목록을 조회합니다. **새 파일을 쓰지 않습니다.** GitHub 정책/네트워크/토큰 권한에 따라 연결에 실패할 수 있습니다.

## 5. 실제로 *가상 평가 요약* 한 파일 업로드

```powershell
python github_mcp_client.py --upload
```

1. 화면에 나온 요약 내용과 대상 경로 `reports/mock_...json` 확인
2. `UPLOAD`를 정확히 입력할 때만 진행 (다른 입력은 취소)
3. GitHub 토큰을 가려진 입력창에서 입력
4. 프로그램이 안내하는 저장소 링크에 접속해 파일 생성 여부를 확인

서버에서 오류가 보고되지 않았어도 웹페이지에서 결과를 확인해야 합니다. 네트워크 문제로 요청 결과가 불확실할 때는 새로 실행하기 전 저장소의 `reports/`를 확인하세요.

외부 MCP 업로드는 GitHub 저장소에 **새 커밋**을 만듭니다. 따라서 다음 로컬 작업 전에 **반드시 동기화**하세요.

```powershell
git pull --ff-only
```

## 향후 실제 연구 자료 관련

참가자 서사, 개별 평정 결과, 근거 문장, 이름 및 식별자는 GitHub로 전송하지 않습니다. 집계라도 작은 집단에서는 재식별 위험이 있으므로, 추후 실제 데이터 업로드는 연구윤리·승인·데이터 처리 정책과 집계 셀 크기를 검토한 뒤 **별도 설계**로 진행합니다.

## 구조

```text
NarrativeAI/
  github_mcp_client.py     # 신규: 원격 MCP 미리보기·체크·업로드
  GITHUB_MCP_SETUP.md     # 신규: 사용 안내
  tests/
    __init__.py           # 신규: 테스트 패키지 마커
    test_github_mcp.py    # 신규: 오프라인 안전성 테스트
  run_multi_agent.py      # 기존 파일 보존
  results/                # 로컬 전용; Git 추적 제외
```
