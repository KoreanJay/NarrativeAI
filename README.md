# NarrativeAI — 서사정체성 자동 평정 연구 (시작용 프로젝트)

**목표:** 서사 자료를 AI로 평정하고, 인간 전문가의 평정과 비교하여 신뢰도·타당도를 평가하는 연구 프로그램을 단계적으로 개발한다.

지금 버전은 **Python 실행 확인 + 기초 평가 코드**만 포함한다. Ollama, 모델 API, 외부 라이브러리는 아직 연결하지 않았다.

## 프로젝트 구조

```text
NarrativeAI/
├─ test.py                    # Python 실행 테스트
├─ evaluate.py                # 인간/AI 점수 비교 평가 (기초 지표)
├─ examples/
│  └─ synthetic_ratings.csv   # 허구의 평가 점수 (실제 데이터 아님)
├─ EVALUATION_PLAN.md         # AI/심리측정 평가 필수 설계
├─ .gitignore                 # 개인정보/비밀키/결과 폴더 업로드 방지
└─ README.md
```

## Windows 11에서 실행

VS Code에서 이 폴더를 열고 `터미널 > 새 터미널`로 PowerShell을 실행한다.

```powershell
python test.py
python evaluate.py
```

`python` 명령으로 원하는 Python이 실행되지 않으면 `py -3.15 test.py`처럼 버전을 지정한다. 설치된 Python은 3.15.2여도 괜찮다. 이 시작용 코드는 추가 라이브러리를 쓰지 않는다.

`evaluate.py`는 가상 데이터에 대해 각 차원별 사례 수, MAE, 정확 일치율을 출력하고 `results/evaluation_latest.json`에 전체 지표를 저장한다. `results/`는 Git에 업로드되지 않는다.

원한다면 다른 파일로 평가할 수 있다.

```powershell
python evaluate.py --input examples/synthetic_ratings.csv --model-name demo --prompt-version pilot-v0
```

## 데스크톱과 노트북에서 공유하기: GitHub 비공개 저장소

**먼저** [GitHub](https://github.com/new)에서 이름이 `NarrativeAI`인 **Private** 저장소를 하나 만들고, `Add a README`, `.gitignore`, license 생성 옵션은 선택하지 않는다(빈 저장소 생성).

첫 번째 PC에서 압축파일을 해제한 `NarrativeAI` 폴더를 VS Code로 열고 PowerShell에서:

```powershell
git init
git branch -M main
git add README.md EVALUATION_PLAN.md test.py evaluate.py .gitignore examples/synthetic_ratings.csv
git commit -m "Initial NarrativeAI scaffold with evaluation"
git remote add origin https://github.com/YOUR_USERNAME/NarrativeAI.git
git push -u origin main
```

`YOUR_USERNAME`은 본인의 GitHub ID로 바꾼다. 최초 커밋 때 사용자 정보가 필요하다면 `git config --global user.name "이름"` 및 `git config --global user.email "GitHub에 등록한 이메일"`을 설정한다. 로그인 창이 뜨면 브라우저에서 인증한다.

두 번째 PC에서는 Git/Python/VS Code 설치 후 원하는 폴더에서:

```powershell
git clone https://github.com/YOUR_USERNAME/NarrativeAI.git
cd NarrativeAI
python test.py
python evaluate.py
```

두 기기를 번갈아 쓸 때는 작업 **전** `git pull`, 작업을 저장한 뒤 변경된 코드 파일만 `git add <파일명>` → `git commit -m "설명"` → `git push`를 실행한다. 이미 열린 프로젝트에 수정된 내용이 있으면 `git status` 확인 후 충돌을 해결해야 한다.

> **주의**: GitHub는 저장 후 자동 동기화가 아니다. 두 기기의 데이터를 자동 백업하거나 연구자료를 안전하게 공유해 주는 서비스도 아니다. `data/`, `.env`, `results/`는 업로드하지 않는다.

## 실제 연구 전 확정할 내용

- 교수님이 사용하는 서사정체성 평정 매뉴얼과 차원·점수 범위
- 연구자 2인 이상 평정 및 인간 간 신뢰도 평가 방식
- 참가자 개인정보·동의·IRB/기관 정책과 저장 위치
- API 또는 로컬 추론 모델 선정과 반복 평정 실험
- 논문 제출 수준의 신뢰도·타당도 지표와 통계 분석

관련 내용은 [`EVALUATION_PLAN.md`](EVALUATION_PLAN.md)에 정리했다.
