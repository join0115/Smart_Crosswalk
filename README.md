# 🚦 Smart Crosswalk

> YOLO11 + ByteTrack 기반 횡단보도 **보행자·차량 위험도 실시간 분석** 시스템

[![CI](https://github.com/join0115/Smart_Crosswalk/actions/workflows/ci.yml/badge.svg)](https://github.com/join0115/Smart_Crosswalk/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![YOLO11](https://img.shields.io/badge/YOLO11-Ultralytics-111F68)
![OpenCV](https://img.shields.io/badge/OpenCV-4.x-5C3EE8?logo=opencv&logoColor=white)
![Tests](https://img.shields.io/badge/tests-62%20passed-brightgreen?logo=pytest&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

<br>

## 📌 프로젝트 개요

탑뷰 CCTV 영상에서 횡단보도를 **자동으로 찾고**, 그 위의 보행자와 다가오는 차량을 추적해
**"지금 이 횡단보도가 얼마나 위험한가"를 0~4단계 점수로 매 프레임 계산**합니다.
보행자의 대기 여부, 차량의 속도·감속·접근 방향, 그리고 **신호등 상태**까지 함께 고려합니다.

![실행 화면](신호등.png)

| 항목 | 내용 |
|---|---|
| 🗓 기간 | 2026 (GitHub 공개 2026.07) |
| 👤 구성 | 개인 프로젝트 (AI 코딩 도구를 활용해 개발, 설계·검증·튜닝은 직접) |
| 🎯 입력 | 탑뷰 CCTV 영상 파일 (`--source`) |
| ✅ 테스트 | pytest **62개** · GitHub Actions에서 Python 3.10/3.11/3.12 자동 검사 |

<br>

## 🏗 시스템 아키텍처

```mermaid
graph TB
    A["🎥 영상 입력<br/>main.py --source"] --> B["🦓 횡단보도 자동 탐지<br/>커스텀 YOLO · detector.py"]
    B -->|성공| C["📐 ROI 자동 생성<br/>횡단보도 + 대기 구역 · roi_manager.py"]
    B -.->|실패 시 마우스로 지정| C
    A --> D["🧍🚗 객체 탐지·추적<br/>YOLO11 + ByteTrack · detector.py"]
    C --> E{"ROI 판정<br/>하단 중심점 기준"}
    D --> E
    E -->|보행자| F["⏱ 대기 판단<br/>wait_tracker.py"]
    E -->|차량| G["🏎 속도·감속·접근<br/>speed_tracker.py"]
    S["🚥 가상 신호등<br/>signal_controller.py"] --> H
    F --> H["⚠️ 위험도 계산 + 스무딩<br/>risk_service.py"]
    G --> H
    H --> I["🖥 화면 표시<br/>visualizer.py"]
```

<br>

## ⚙ 핵심 기능

### 1. 횡단보도 자동 탐지 (`detector.py`)
- 횡단보도만 학습시킨 **커스텀 YOLO 모델**로 첫 프레임에서 위치를 찾고, 대기 구역(`waiting_roi`)은 그 위쪽에 자동 생성
- 탐지에 실패하면 **마우스 드래그로 직접 지정**하는 화면으로 자동 전환 (멈추지 않고 계속 진행)

### 2. 객체 탐지·추적 (`detector.py`)
- YOLO11 (`conf 0.2`, `iou 0.45`, `imgsz 960`) + **ByteTrack**으로 프레임 간 같은 사람/차량에 같은 ID 부여
- 대상 클래스: person, car / motorcycle / bus / truck(→ vehicle)
- 탑뷰 영상이라 박스 **하단 중심점(발 위치)** 으로 구역 안/밖을 판단 — 머리만 걸친 사람은 제외

### 3. 보행자 대기 판단 (`wait_tracker.py`)
- 대기 구역 안에서 **3초 동안 15px 이내로만 움직이면** "대기 중"
- 추적 ID별 히스토리를 두고, 90프레임 이상 안 보인 ID는 주기적으로 정리 (메모리 누수 방지)

### 4. 차량 속도·감속·접근 (`speed_tracker.py`)
- 최근 10프레임 이동량으로 속도(px/s → km/h) 계산
- 속도 히스토리의 **선형 회귀 기울기**로 감속 여부, 횡단보도까지 거리의 기울기로 **접근/이탈** 판단
- 데이터가 부족한 초반엔 `None`을 돌려주고, 위험도 계산 쪽에서 **거리 기준(200px)으로 대체** 판단

### 5. 위험도 점수 (`risk_service.py`)

| 상황 | 점수 |
|---|---|
| 횡단보도 위 사람 있음 | +10 |
| 대기 인원 1명당 | +5 |
| 움직이는 차량 1대당 | +10 |
| 접근 중인 차량 1대당 | +10 |
| 감속 없이 접근 | +15 |
| 2대 이상 동시 접근 | +10 |
| 차량이 횡단보도 안에 진입 | +20 |
| 횡단보도에 사람 없음 | −10 |
| 감속 차량 1대당 / 정지 차량 1대당 | −5 / −10 |

| 점수(최근 5프레임 평균) | 0~10 | 11~25 | 26~40 | 41~55 | 56+ |
|---|---|---|---|---|---|
| 단계 | 🟢 안전 | 🟡 주의 | 🟠 경고 | 🔴 위험 | ⛔ 매우 위험 |

> 점수는 최근 5프레임 평균으로 **스무딩**해서 탐지가 한 프레임 튀어도 단계가 깜빡이지 않게 했습니다.
> 모든 가중치는 `config.py`에서 조절할 수 있습니다.

### 6. 신호등 연동 (`risk_service.py`, `signal_controller.py`) 🆕

| 신호 | 상황 | 점수 |
|---|---|---|
| 🚶 보행자 신호 | 차량이 **감속 없이 접근**하거나 **횡단보도 안에서 움직임** → 신호위반 의심 | 1대당 +25 |
| 🚗 차량 신호 | 횡단보도 위에 사람 있음 → 무단횡단 의심 | +20 |
| 없음 | 기존 로직 그대로 | — |

실제 신호등 하드웨어 없이 시연할 수 있도록 **가상 신호**를 넣었습니다.
실행 중 `s` 키로 전환하거나, `--signal-cycle 10`처럼 주기를 주면 자동으로 바뀝니다.
실제 신호등을 붙일 때는 `SignalController.current()`만 바꾸면 됩니다.

> 예) 사람 1명이 건너는 중 + 대기 1명 + 감속 없이 다가오는 차 1대
> → 신호 없음 **50점(위험)** · 보행자 신호 **75점(매우 위험)** · 차량 신호 **70점(매우 위험)**

<br>

## 👤 개발 과정과 기여

AI 코딩 도구를 적극적으로 활용한 개인 프로젝트입니다. 코드 생성은 도구의 도움을 받았고,
**무엇을 만들지 정하고, 결과가 맞는지 확인하고, 틀린 걸 찾아 고치는 일**은 직접 했습니다.

- ✅ 위험 요소와 점수 체계 설계, 실제 영상을 보며 가중치·임계값 튜닝
- ✅ 탑뷰 영상 특성에 맞춰 ROI 판정을 "박스 하단 중심점" 기준으로 결정
- ✅ 탐지 실패 시 수동 지정으로 넘어가는 흐름 설계
- ✅ 신호등 연동 로직과 가상 신호 입력기 구현
- ✅ 테스트 62개 작성 + CI 구축
- ✅ 테스트 작성 중 **실제 버그 발견·수정** (아래 🐛 참고)

### 🐛 테스트로 찾은 버그

`speed_tracker`가 "접근 중"을 파이썬 `True`가 아니라 numpy의 `np.True_`로 돌려주고 있었고,
`risk_service`는 `is True`로 비교하고 있었습니다. `np.True_ is True`는 항상 거짓이라
**방향 기반 "접근 중" 판정이 실제 실행에서는 한 번도 점수에 반영되지 않고** 있었습니다
(거리 기준 보조 판정만 동작). tracker의 반환값을 `bool()`로 바꿔 근본 원인을 고쳤고,
같은 버그가 다시 생기지 않도록 tracker 출력을 그대로 위험도 계산에 넣는 회귀 테스트를 추가했습니다.

<br>

## ✅ 테스트 현황

```
tests/
├── test_risk_service.py       # 30개 — 점수→단계 경계값, 가산/감산, 스무딩, 신호 연동, 회귀 테스트
├── test_speed_tracker.py      # 11개 — 거리 계산, km/h 변환, 감속·접근·이탈 판정, 히스토리 정리
├── test_signal_controller.py  #  9개 — 수동 전환, 주기 전환, 잘못된 입력
├── test_roi_manager.py        #  7개 — 하단 중심점 판정, 경계값, 대기 구역 생성
└── test_wait_tracker.py       #  5개 — 정지/미세 흔들림/보행 판정, 히스토리 정리
                               # 합계 62개
```

```bash
pip install -r requirements-dev.txt   # YOLO 없이 가벼운 의존성만
pytest -v
```

push·PR마다 GitHub Actions가 Python 3.10 / 3.11 / 3.12에서 자동으로 테스트합니다.

<br>

## 🗂 디렉토리 구조

```
Smart_Crosswalk/
├── main.py                # 실행 진입점 (--source, --signal-cycle)
├── config.py              # 경로·임계값·점수 가중치 (튜닝은 여기서)
├── detector.py            # 횡단보도 탐지 + 객체 탐지/추적 (YOLO, ByteTrack)
├── roi_manager.py         # ROI 판정, 대기 구역 생성, 마우스 지정 화면
├── wait_tracker.py        # 보행자 대기 판단
├── speed_tracker.py       # 차량 속도·감속·접근 판단
├── signal_controller.py   # 가상 신호등 (s 키 / 주기 전환)
├── risk_service.py        # 위험도 점수 계산 + 스무딩
├── visualizer.py          # 화면 표시 (한글 폰트 지원)
├── tests/                 # pytest 62개
├── .github/workflows/     # CI
├── requirements.txt       # 실행용
├── requirements-dev.txt   # 테스트용 (YOLO 제외)
├── models/                # (미포함) YOLO 가중치
└── videos/                # (미포함) 테스트 영상
```

<br>

## 🚀 실행 방법

### 사전 요구사항
- Python 3.10 이상
- `models/crosswalk_best.pt` — 횡단보도 커스텀 모델 (저장소 미포함, 아래 참고)
- 테스트할 탑뷰 영상

### 설치 및 실행

```bash
# 1. 클론
git clone https://github.com/join0115/Smart_Crosswalk.git
cd Smart_Crosswalk

# 2. 가상환경 (Windows: .venv\Scripts\activate)
python -m venv .venv
source .venv/bin/activate

# 3. 설치
pip install -r requirements.txt

# 4. 실행 — s 키로 신호 전환, q 키로 종료
python main.py --source videos/test.mp4

# 4-1. 10초마다 보행자/차량 신호 자동 전환
python main.py --source videos/test.mp4 --signal-cycle 10
```

ROI 설정 화면에서 차량 구역을 마우스로 드래그한 뒤 Enter를 누르면 분석이 시작됩니다.

### 저장소에 포함하지 않은 파일

| 파일 | 이유 | 준비 방법 |
|---|---|---|
| `models/yolo11l.pt` | 용량 | 없으면 ultralytics가 첫 실행 때 자동 다운로드 |
| `models/crosswalk_best.pt` | 직접 학습한 커스텀 모델 | 별도 보관본을 `models/`에 넣기 |
| `videos/test.mp4` | 사람 얼굴이 나오는 CCTV 영상 → **초상권** | 직접 촬영했거나 사용 권한이 있는 영상만 사용 |

<br>

## 🔧 기술적 의사결정

| 결정 | 선택 | 이유 |
|---|---|---|
| 객체 추적 | ByteTrack | 같은 차량을 프레임마다 같은 ID로 묶어야 속도·감속을 계산할 수 있음. 낮은 신뢰도 박스도 활용해 가림에 강함 |
| 구역 판정 기준 | 박스 하단 중심점 | 탑뷰에선 머리가 아니라 **발 위치**가 실제 서 있는 곳 |
| 감속·접근 판정 | 최근 N프레임 선형 회귀 기울기 | 두 프레임 차이만 보면 탐지 박스 흔들림에 너무 민감함 |
| 위험도 출력 | 5프레임 평균 스무딩 | 한 프레임 오탐으로 단계가 깜빡이는 것 방지 |
| 횡단보도 ROI | 자동 탐지 + 실패 시 수동 | 자동만 쓰면 실패 시 멈추고, 수동만 쓰면 매번 번거로움 |
| 신호등 | 인터페이스 분리 + 가상 입력 | 하드웨어 없이 로직을 먼저 검증하고, 나중에 `current()`만 교체 |
| 테스트 범위 | 계산 로직만 (YOLO 제외) | 모델·영상 없이도 CI에서 빠르게(0.1초) 핵심 판단 로직 검증 |

<br>

## ⚠️ 알려진 제한사항

- **속도 미캘리브레이션**: `PIXEL_TO_METER`(0.025)는 실측 없이 정한 추정치라 화면의 km/h는 참고용입니다.
  실제 설치 환경에서는 차선 폭 등 길이를 아는 기준물로 보정이 필요합니다.
- **신호등은 가상 입력**: 실제 신호등(GPIO·통신) 연동은 아직 없습니다.
- 영상 파일 입력만 지원하며, 웹캠/RTSP 실시간 입력은 없습니다.
- 위험도 가중치는 테스트 영상 기준으로 튜닝한 값이라, 다른 교차로에서는 재조정이 필요할 수 있습니다.

<br>

## 📈 개선 방향

- 기준물을 이용한 **픽셀→미터 캘리브레이션** 도구 추가
- 웹캠/RTSP 실시간 입력 지원
- 위험 이벤트(신호위반·무단횡단) **로그 저장** 및 시간대별 통계
- 실제 신호등 상태 입력(시리얼/GPIO) 연동

<br>

## 🛠 Tech Stack

| 분류 | 기술 |
|---|---|
| Language | Python 3.10+ |
| Detection | Ultralytics YOLO11 (+ 커스텀 학습 횡단보도 모델) |
| Tracking | ByteTrack |
| Vision / 화면 | OpenCV, Pillow (한글 표시) |
| Numeric | NumPy (선형 회귀 기울기) |
| Test / CI | pytest, GitHub Actions |
