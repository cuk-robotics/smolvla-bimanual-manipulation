# SmolVLA Bimanual Beverage Manipulation

SO-101 팔로워 2대·리더 2대·카메라 3대로 음료 제조 시연을 수집하고, 학습된 정책으로 단일 작업 추론을 실행합니다. 조작·기록·추론은 설치된 LeRobot에 위임합니다.

학습·평가·최종 추론의 통합 대상은 [beverage-autonomy](https://github.com/cuk-robotics/beverage-autonomy)입니다. [저장소 역할과 이전 기준](docs/repository.md#repositories)

## 시작하기

1. [환경 준비](docs/dependencies.md)에 따라 Python·LeRobot 환경을 준비합니다.
2. `configs/hardware/so101_bimanual.example.json`을 `configs/local/hardware.json`으로 복사하고 실제 포트·카메라 번호를 입력합니다.
3. 사용할 장치에서 얻은 보정 파일 4개를 `calibration/so101/`에 준비합니다.
4. 환경을 활성화하고 저장소 루트에서 아래 검사를 실행합니다. **CMD와 PowerShell 공통**이며 장치 연결은 없습니다.

```text
python scripts/check_config.py
python scripts/run_robot.py practice --validate-only
python scripts/run_robot.py record --validate-only
```

실제 실행은 [운영 안내](docs/operations.md)와 [시작 자세·종료 절차](docs/safety.md)를 따릅니다.

## 정책 추론

공통 실행기는 `scripts/infer_policy.py`입니다. 기본 모델은 [2chan/beverage-smolvla-20261128-best](https://huggingface.co/2chan/beverage-smolvla-20261128-best/tree/d68c533b15f6f0a2a889cb9044d93d09253d6a4e)입니다. W14 모델은 `--model w14-02` 또는 `--model w14-03`으로 선택합니다. 한 번에 커피 가루(`coffee`), 말차라떼 가루(`matcha`), 물(`water`), 머들러 삽입(`insert`), 회수·반납(`retrieve`) 중 한 작업을 실행합니다.

SmolVLA를 실행할 수 있는 CUDA·LeRobot 환경에서 저장소 루트로 이동한 뒤 실행합니다. 아래 명령은 CMD와 PowerShell에서 동일합니다.

```text
python scripts/infer_policy.py list
python scripts/infer_policy.py prepare
python scripts/infer_policy.py check water --offline
```

`prepare`는 로컬 파일과 Hugging Face 캐시를 먼저 확인하고, 모델과 검증용 메타데이터 중 필요한 파일만 고정 revision에서 받습니다. `check`는 모터·카메라 연결 없이 선택 작업의 관측·행동 규격과 장치 설정을 검사합니다. `--offline`을 붙이면 네트워크 요청 없이 로컬 파일과 캐시를 사용합니다.

기본 모델의 물 붓기 시험에서는 OBS 가상 카메라를 **회색 바닥 마스크 탑뷰**로 맞춥니다. [실물 절차](docs/safety.md)에 따라 시작 자세와 작업대를 확인한 뒤 아래 명령을 실행합니다. **실제 양팔을 구동**하며 기본 실행 상한은 100초, 제어 목표는 30 FPS입니다.

```text
python scripts/infer_policy.py run water --offline
```

모델별 OBS 조건, 기존 `infer_w14.py` 명령, 새 모델 등록은 [추론 안내](docs/inference.md#공통-정책-실행기)에서 확인합니다. 로컬 정책 폴더를 직접 선택하려면 `python scripts/inference_gui.py`로 [추론 GUI](docs/inference.md#inference-gui)를 엽니다.

## 실행 모드

| 모드 | 역할 |
| --- | --- |
| `operation` | 카메라 없이 리더·팔로워 양팔 조작 |
| `practice` | 양팔 조작과 카메라 3개 표시, 손목 입력 기본 MJPG |
| `record` | 공식 LeRobot 기록과 동일 탑뷰 프레임의 원본·마스크 동시 저장 옵션 |
| `preview` | 모터 연결 없이 카메라 표시 |
| `infer` | 로컬 정책 경로를 지정해 공식 LeRobot rollout 실행 |

위 모드의 진입점은 `scripts/run_robot.py`, 구현은 `src/cuk_robotics/`입니다. `operation`, `practice`, `record`, `infer`는 `--validate-only`로 장치 연결 없이 점검하고, 실제 실행 시 모터를 구동합니다. 기본 기록은 로컬 전용이며 Hub 업로드는 명시적으로 요청할 때만 수행합니다.

## 문서 찾기

| 목적 | 기준 문서 |
| --- | --- |
| 실행·종료·중단 후 이어쓰기 | [운영 안내](docs/operations.md) |
| 작업대·가루·물·젓기 수집 기준과 task | [녹화 안내](docs/recording.md) |
| top 원본·마스크 동시 기록과 내보내기 | [동시 수집](docs/paired-top-recording.md) |
| 데이터 형식·배포 | [데이터 계약](docs/data-contract.md) · [Hugging Face](docs/huggingface.md) |
| 공개 데이터셋·회차 대응·고정 revision | [데이터셋 목록](docs/datasets.md) |
| 팀원용 다운로드 화면 | [가루](docs/dataset-library.html) · [물](docs/water-dataset-library.html) · [P1 젓기](docs/stir-p1-merged60.html) · [머들러 삽입·회수](docs/muddler-split-50.html) |
| 장치·카메라 문제 | [안전](docs/safety.md) · [문제 해결](docs/troubleshooting.md) |
| 학습·추론·평가 | [학습](docs/training.md) · [추론](docs/inference.md) · [평가](docs/evaluation.md) |
| 로컬 정책의 모델·작업 선택 GUI | [추론 GUI](docs/inference.md#inference-gui) |
| 구조·의존성·공유 범위 | [아키텍처](docs/architecture.md) · [의존성](docs/dependencies.md) · [저장소 관리](docs/repository.md) |

PC 전용 복사 명령과 과거 실험 기록은 Git 제외 `docs/local/`에 보관합니다.

## 구현 및 검증 범위

주요 공개본은 커피·말차 가루 150회, 물 100회, P1 젓기 60회, 머들러 삽입과 회수 각 50회입니다. 같은 시연의 원본·마스크 영상은 한 번만 집계합니다. 버전과 검증 범위는 [데이터셋 목록](docs/datasets.md)에 정리했습니다.

공통 추론기는 지원 모델 3종의 15개 조합에서 장치 없는 설정 검사를 통과했습니다. 저장된 관측으로 세 모델의 가중치 로딩과 유한한 행동 출력을 검증했습니다. 음성·키워드 라우팅, 가루→물→젓기 자동 전환, 완료 판정과 정량 실물 평가는 미완료입니다.

```text
python scripts/check_config.py
python scripts/check_git_hygiene.py
python -m unittest discover -s tests -v
```

선택 의존성이 없는 환경에서는 해당 검사를 건너뜁니다. CI는 표준 라이브러리 환경 검사 후 고정된 데이터 검사 의존성을 설치해 영상 합성·내보내기·배포 제어를 검사합니다. LeRobot 통합 검사는 LeRobot이 설치된 환경에서 실제 장치·업로드 호출을 대체해 실행합니다. `main` 반영에는 PR과 Ubuntu·Windows CI 통과가 필요합니다. [검사 환경 구성](docs/dependencies.md) · [main 보호 규칙](https://github.com/cuk-robotics/smolvla-bimanual-manipulation/rules/28287626)

데이터·모델·보정·로컬 설정·인증정보는 Git에서 제외합니다. 프로젝트 코드는 [MIT](LICENSE), 외부 모델·데이터·라이브러리의 사용권은 별도입니다.
