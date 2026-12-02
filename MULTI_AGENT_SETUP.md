# NarrativeAI — 두 독립 LLM 평정 에이전트 파일럿 v1.1

> 이 업데이트는 **기존 GitHub 저장소의 파일을 지우거나 교체하지 않고 새 파일만 추가**합니다.
> Python **표준 라이브러리만** 사용합니다. Ollama, Ragas, MCP 패키지는 설치하지 않습니다.

## 포함된 파일

- `agents.py` — Agent A(OpenAI Responses API), Agent B(Anthropic Messages API) 별도 호출. 모의(Mock) 모드도 지원
- `run_multi_agent.py` — 독립 반복평정, 모델 간 점수 비교, 사람 검토 큐 생성
- `examples/synthetic_narratives.csv` — 실제 사람과 무관한 **가상 서사** 3개
- `tests/test_multi_agent.py` — API 구조를 가짜 응답으로 검사하는 오프라인 단위 테스트

기존 `test.py`, `evaluate.py`, `README.md`, `.gitignore`, `EVALUATION_PLAN.md`는 그대로 둡니다.

## 1. 기존 프로젝트에 파일 복사

ZIP을 풀어 보이는 파일과 폴더를 현재 로컬 저장소 루트에 복사해 넣습니다.

예: `C:\Users\user\Desktop\에이전트기말\NarrativeAI_starter\NarrativeAI`

**주의:** `NarrativeAI_update_v1_1` 폴더 전체를 프로젝트 *안*에 중첩해 두지 말고, 그 안의 `agents.py`, `run_multi_agent.py`, `examples/`, `tests/`, `MULTI_AGENT_SETUP.md`를 프로젝트 폴더로 합칩니다.

## 2. 인터넷 연결 없이 처음 실행하기 (권장)

VS Code의 PowerShell에서 (현재 위치가 `NarrativeAI`일 때):

```powershell
python -m unittest discover -s tests -v
python run_multi_agent.py
```

- 첫 명령은 5개 단위 테스트를 실행합니다.
- 둘째 명령은 **진짜 AI를 호출하지 않고**, A/B 각각 2회씩 가상 점수를 부여하고 비교합니다.
- `results/multi_agent_raw_local.json`: 개별 시행 기록(점수, 근거 인용 포함)
- `results/multi_agent_summary_local.json`: 모델 간 일치도 및 검토 건수 요약
- `results/human_review_queue_local.csv`: 사람에게 평정을 요청할 사례 목록
- `results/`는 기존 `.gitignore`에 의해 Git 업로드에서 제외됩니다.

**절대 오해하면 안 되는 점:** 이 모의 점수는 인간 평정 자료나 실제 LLM의 추론 결과가 아닙니다. 계산·저장·검토 라우팅 기능만 확인하기 위한 데이터입니다.

## 3. 실제 서로 다른 두 LLM 호출 (추후, 선택적)

모의 테스트가 통과하고, 제공자별 계정/API 비용을 확인한 뒤에만 실행하세요.

1. 각 서비스에서 사용 가능한 모델 ID를 확인해 본인이 지정합니다. 코드에서 특정 모델 ID를 임의로 고정하지 않았습니다.
2. PowerShell에서 해당 세션에 모델 ID만 입력합니다 (아래는 형식 예시이며 실제 모델 ID로 변경):

```powershell
$env:OPENAI_MODEL_ID = "실제로-사용할-OpenAI-모델-ID"
$env:ANTHROPIC_MODEL_ID = "실제로-사용할-Anthropic-모델-ID"
```

3. **가상 서사만**을 대상으로 다음 명령을 실행합니다.

```powershell
python run_multi_agent.py --live --allow-external --limit 1 --repeats 1
```

- OpenAI API 키와 Anthropic API 키는 터미널에서 보이지 않게 입력하도록 요청합니다. 키를 파일이나 GitHub에 저장하지 않습니다.
- 이 명령은 서사 1개 × 2차원 × 2모델 × 1회 = **4번의 원격 API 호출**을 수행합니다. **요금이 발생할 수 있습니다.**
- 실제 연구 참가자의 서사를 보내지 마세요. 필요한 IRB/동의/기관 정책과 제공자 데이터 처리를 먼저 검토해야 합니다.
- 새 Python/VS Code 세션에서 필요한 모델 ID는 다시 지정해야 할 수 있습니다.

## 4. 연구 설계와 현재 구현의 경계

| 기능 | 현재 상태 |
|---|---|
| 독립 Agent A·B 실행 | 구현: OpenAI / Anthropic API 어댑터, 모의 모드 |
| 반복 평정 | 구현: `--repeats`로 횟수 지정 |
| 교차 비교 | 구현: 모델 간 동점률과 점수차(MAE), 모델 내 변동 탐지 |
| 인간 검토 | 구현: 불일치·모델 내 변동·오류·일부 일치 사례를 CSV로 기록 |
| 근거 확인 | **문자열 포함 여부만 검증**. 근거의 심리학적 타당성 검증 아님 |
| 평정 매뉴얼 | **가상 0~4 점수 예시**. 교수님 공식 매뉴얼 적용 전 연구에 사용 불가 |
| LLM Judge (별도 평가 모델) | 아직 미구현 |
| 인간 전문가와의 일치도 | 기존 `evaluate.py`만 별도 제공. 연구 자료 연계는 다음 단계 |
| GitHub **외부 MCP** | 아직 미구현; 기존 `git push`는 MCP와 다름 |

## 5. GitHub에 **새 코드만** 저장하기

실행 테스트 후 파일을 확인한 다음 다음처럼 선택적으로 스테이징합니다:

```powershell
git status
git add agents.py run_multi_agent.py MULTI_AGENT_SETUP.md examples/synthetic_narratives.csv tests/test_multi_agent.py
git -c core.pager=cat diff --cached --name-only
git commit -m "Add independent dual-LLM pilot with review queue"
git push
```

`data/`, `results/`, 개인 서사 원문, `.env`, API 키는 커밋하지 않습니다. 다른 PC에서 `git pull`로 코드를 가져올 수 있습니다.

## 6. 다음 개발 단계

- **실제 평정 매뉴얼**의 점수 정의를 적용하고 단위 테스트로 고정
- 세 번째 **독립 근거 평가 모델**의 평가 기준을 정하고 인간 평가와 대조
- 인간 블라인드 평정 결과와 연결하여 일치도/ICC/가중 κ 등을 적절히 검토
- **외부 GitHub MCP**로 집계 요약을 업로드하되, 사람의 업로드 승인과 내용 검사를 필수 단계로 구성
- 요청 오류·평정 실패를 평가에서 누락하지 않고 보고, 실제 자료는 별도 승인된 저장소에만 저장

### 참고 문서

- [OpenAI Responses API](https://platform.openai.com/docs/api-reference/responses/create)
- [Anthropic Messages API](https://platform.claude.com/docs/en/api/messages/create)
- [GitHub Remote MCP 공식 문서](https://docs.github.com/en/copilot/how-tos/copilot-in-your-ide/customize-copilot/extend-copilot-with-tools-and-context/set-up-the-github-mcp-server)
