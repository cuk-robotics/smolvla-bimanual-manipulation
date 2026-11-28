# 정책 추론

## 공통 정책 실행기

기본 모델은 [2chan 11월 28일 best](https://huggingface.co/2chan/beverage-smolvla-20261128-best/tree/d68c533b15f6f0a2a889cb9044d93d09253d6a4e)입니다. 커피 가루(`coffee`), 말차라떼 가루(`matcha`), 물(`water`), 머들러 삽입(`insert`), 회수·반납(`retrieve`)을 한 작업씩 실행합니다. W14 3종은 `--model w14-01`, `--model w14-02`, `--model w14-03`으로 선택합니다. [W14 학습 조건](inference-w14.md)

준비된 [LeRobot 환경](dependencies.md)의 저장소 루트에서 실행합니다. 아래 명령은 CMD와 PowerShell에서 같습니다.

```text
python scripts/infer_policy.py list
python scripts/infer_policy.py prepare
python scripts/infer_policy.py check water --offline
python scripts/infer_policy.py check insert --model w14-03 --offline
```

`prepare`는 선택 모델과 전체 작업의 `meta/info.json`을 준비합니다. `check`와 `run`은 선택한 작업에 필요한 파일을 자동 준비합니다. 검증된 실행 사본과 다운로드 원본, Hugging Face 로컬 캐시를 우선 확인합니다. 캐시에서 빠진 파일은 고정 revision을 사용해 내려받습니다. 새 실행 사본은 Git 제외 `outputs/policy_inference/`에 저장합니다. `--offline`은 Hub 요청을 막고 필요한 모델 또는 파일을 오류에 표시합니다.

`check`는 모델의 관측·행동 스키마와 장치 설정을 검사합니다. 가중치 로딩과 모터·카메라 연결은 실행 단계에 속합니다. 기본 모델의 시험 조건은 가루·물에서 회색 바닥 마스크, 머들러 작업에서 마스크 탑뷰입니다. 지시문과 영상 조건은 동일 제작자의 이전 정책에서 공개한 기준이며, 이번 학습 원본의 정확한 입력은 확인이 필요합니다. W14 01·02의 물 붓기는 raw, 다른 W14 작업은 masked입니다. 실행 메시지의 탑뷰 조건에 맞춰 OBS 장면을 직접 선택합니다.

[실물 절차](safety.md)에 따라 작업 시작 자세를 준비한 뒤 다음 명령을 실행합니다. 실제 양팔 구동이며 목표 30 FPS와 기본 100초 상한을 적용합니다. `--duration-s`로 상한을 바꿀 수 있습니다. 기존 상대 목표 차이 제한을 적용하고 자동 복귀는 비활성화합니다.

```text
python scripts/infer_policy.py run water --offline
```

### 새 모델 등록

[모델 목록](../configs/inference/models.json)은 작업 지시문, 데이터셋의 검증 메타데이터, 모델 출처를 관리합니다. 모델 항목의 `source.kind`는 `local`(준비된 로컬 정책 폴더의 `path`), `hub`(모델 저장소의 `repo_id`·전체 커밋 `revision`), `archive`(고정 Hub 저장소의 `.7z` 파일명·`archive_sha256`·필요 시 `member_dir`) 중 하나입니다. 압축본의 `files`에 전후처리 상태 파일 이름과 SHA-256을 함께 등록합니다. Windows는 7z를 읽는 `tar.exe`, Linux는 `bsdtar`를 사용합니다.

`tasks`에서 모델이 지원하는 작업별로 메타데이터와 탑뷰를 연결합니다. 모델마다 문장이 다르면 작업에 `instruction`을 지정합니다. 로컬 경로는 프로젝트 루트 기준 상대 경로 또는 절대 경로를 받습니다. PC 전용 경로를 작성할 때는 목록을 `configs/local/inference_models.json`으로 복사합니다.

```text
python scripts/infer_policy.py --catalog configs/local/inference_models.json list
```

등록 모델은 프로젝트의 관측·행동 규격과 LeRobot 체크포인트 형식을 충족해야 합니다. 런타임에서 별도 토크나이저가 필요한 모델은 오프라인 로딩에 필요한 파일을 준비합니다. 기본 4종은 전체 VLM 가중치를 포함하고 공통 모듈이 로컬 SmolVLM2 설정과 토크나이저를 연결합니다.

현재 `infer`는 로컬 정책을 검사한 뒤 공식 LeRobot 동기 rollout으로 실행합니다. 가루→물→젓기 자동 연결·완료 판정은 없습니다. 학습·최종 추론의 이전 대상과 기준은 [저장소 관리](repository.md#repositories)를 따릅니다.

## 정책 경로를 직접 지정하는 실행

실행에는 로컬 정책 폴더, 호환 데이터셋, 정확한 task가 필요합니다. 데이터셋은 실행기의 feature 검사에 사용하며 기존 행동을 재생하지 않습니다. 정책의 영상 키 매핑·state/action 순서·단위·정규화·task와 실제 입력을 확인합니다. 키 크기 일치만으로 학습 조건의 일치를 보장하지 않습니다.

**PowerShell**, 준비된 Python 환경·저장소 루트에서 실행하는 예시입니다. 설명용 두 경로는 준비한 모델과 데이터로 바꿉니다. 이 명령은 장치 연결 없는 검사입니다.

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$policyPath = 'models/YOUR_PRETRAINED_MODEL'
$datasetRoot = 'data/lerobot/YOUR_DATASET'
$taskText = 'Pour water into the cup.'
python scripts/run_robot.py infer --policy-path $policyPath --dataset-root $datasetRoot --task $taskText --wrist-fourcc MJPG --duration-s 100 --validate-only
```

설정 검사·저장 관측 추론을 확인하고 [실물 절차](safety.md)를 준비한 뒤 아래 전체 명령을 실행합니다. 실제 양팔 구동이며 기록·업로드는 없습니다.

```powershell
python scripts/run_robot.py infer --policy-path $policyPath --dataset-root $datasetRoot --task $taskText --wrist-fourcc MJPG --duration-s 100
```

100초는 예시 상한이며 작업 완료·즉시 중단을 뜻하지 않습니다. 공식 루프는 반복 경계에서 시간을 검사하므로 처리 중인 추론이 상한을 넘을 수 있습니다. 기본 상대 목표 차이 제한과 자동 복귀 없는 구성을 유지합니다. 필요할 경우의 `--no-target-limit`은 속도 제한이 아닌 목표 차이 제한을 해제하며, `--return-to-initial-position`은 Ctrl+C 후에도 복귀를 시도합니다. 복귀는 충돌 회피·물체 반납 기능이 아닙니다.

## 장치 연결 전 워밍업

정책을 한 번 로딩한 뒤 같은 인스턴스로 검은 영상·0 상태·실행 task를 사용해 두 번 추론합니다. 행동은 버리고 매회 큐를 비웁니다. 이후 정책·전후처리 상태와 CPU/CUDA 난수 상태를 복원한 뒤 장치를 연결합니다. 워밍업 행동을 모터에 보내거나 저장하지 않습니다.

순서는 Rerun 창 → 모델 로딩 → `Inference warmup 1/2`, `2/2` → 장치 연결 → rollout입니다. 실패·종료 이벤트가 감지되면 연결 전에 중단합니다. `--validate-only`에서는 가중치 로딩·워밍업·장치 연결을 하지 않습니다.

워밍업은 초기 비용을 앞당길 뿐 이후 동기 묶음 추론의 지연을 제거하지 않습니다. Rerun 영상 전송도 첫 관측/추론/명령 후 이루어지므로 독립적인 실시간 미리보기로 해석하지 않습니다. LeRobot의 세션 내 연결 지점에 의존하므로 업그레이드 때 재검증합니다.

## 기존 모델·배치 파일의 한계

2026-10-21 기록에는 2chan 및 Taem22n 두 모델의 설정 검사·전체 가중치 로딩·저장 관측의 유한한 12차원 출력 검사가 있습니다. 실물 성공률 검증은 아닙니다. 특히 2chan의 학습 데이터·task·관절 단위/순서는 전달 정보만으로 확인되지 않았습니다. 모델별 카메라 매핑을 서로 복사하지 않습니다.

해당 모델 경로·revision·측정 로그와 PC별 복사 명령은 Git 제외 `docs/local/inference.md`, `docs/local/inference-commands.html`에 보관합니다. 새 clone에서 모델이 준비되어 있다고 가정하지 않습니다.

`scripts/windows/infer_beverage.bat`는 과거 matcha/tkpota와 powder/water를 선택하는 별도 편의 파일입니다. **현재 코드상 `--no-target-limit --return-to-initial-position`을 기본 전달**하므로 위 직접 명령과 조건이 다릅니다. 새 젓기 정책 선택기나 전체 제조 실행기가 아닙니다.

<a id="inference-gui"></a>
## 로컬 추론 GUI

Tkinter GUI에서 모델 폴더와 가루 3종·물 붓기·젓기 중 한 작업을 선택하고, 환경 점검·PowerShell 명령 복사·별도 콘솔 실행을 사용할 수 있습니다. 아래 명령은 **CMD·PowerShell 공통**이며 준비된 로봇 Python 환경에서 실행합니다. GUI를 여는 것만으로 장치를 연결하지 않습니다.

```text
python scripts/inference_gui.py
```

Windows 편의 실행 파일은 `scripts/windows/inference_gui.bat`입니다. 기존 배치 파일과 같은 로봇 Python 기본 경로를 사용하며, 다른 환경은 `CUK_ROBOTICS_PYTHON`으로 지정합니다. GUI 안에서도 Python 실행 파일을 선택할 수 있습니다.

1. `config.json`, 가중치, 전후처리 파일이 있는 **정책 폴더**를 선택합니다. `models/`의 정책과 로컬 저장 목록을 표시하며 다른 폴더는 직접 선택할 수 있습니다. 모든 모델이 다섯 작업을 학습했다고 가정하지 않습니다.
2. 작업별 학습 문장과 검증용 데이터셋 경로를 확인합니다. 가루 3종·물은 해당 통합본의 `merged/`, 젓기는 `data/merged/lmsforAI/so101_stir_merged50_20261031_masked/`가 기본값입니다. 데이터가 다른 위치에 있으면 선택합니다.
3. **환경 점검**은 선택한 Python의 주요 패키지 import·CUDA 가용성과 기존 `infer --validate-only`를 검사합니다. 장치 연결·가중치 로딩·실제 영상 검사는 수행하지 않습니다. 실패하면 결과 탭과 출력 로그를 확인합니다.
4. 학습 조건과 같은 OBS 출력, 시작 자세·베이스 고정·양팔 주변 공간을 확인하고 준비 확인란을 선택합니다. 통과한 설정의 실행 버튼이 활성화됩니다. Python·정책·작업·데이터셋·실행 옵션을 바꾸면 다시 점검해야 하며, 검사 후 하드웨어 설정·보정·정책 파일이 변경돼도 실행을 거부합니다.
5. **선택 작업 실행**은 기존 `scripts/run_robot.py infer`를 별도 콘솔에서 실행합니다. 실제 양팔 구동이며 저장·업로드는 없습니다. 종료할 때 해당 콘솔에서 Ctrl+C를 누르고 공식 장치 해제 로그를 확인한 뒤 Enter로 콘솔을 닫습니다. 콘솔의 닫기 버튼·강제 종료는 정상 해제를 보장하지 않습니다.

기본값은 100초·30 FPS·CUDA·기존 상대 목표 차이 제한 유지·자동 복귀 없음입니다. 제한 해제·종료 복귀는 별도로 선택합니다. 복사한 실행 명령도 실제 구동 명령이므로 같은 준비가 필요하며, 검사 명령 복사에는 `--validate-only`가 붙습니다. GUI는 다섯 단계를 자동 연결하지 않습니다.

젓기 기본 데이터는 마스크 top 영상입니다. 현재 `infer`는 `record` 전용 `--top-overlay`를 지원하지 않으므로, **OBS 가상 카메라의 출력 장면 자체를 학습과 같은 마스크 장면으로 맞춥니다.** OBS 미리보기와 가상 카메라의 고정 출력 장면은 다를 수 있습니다. GUI가 OBS를 조작하거나 실제 마스크 일치를 자동 판정하지 않습니다.

선택값은 Git 제외 `configs/local/inference_gui.json`, 점검·추론의 Python 출력 로그는 실행별 `outputs/inference_gui/` 아래에 저장합니다. GUI는 패키지 설치·업그레이드, 보정값·하드웨어 설정 변경을 수행하지 않습니다. 장치별 실물 준비 절차는 [안전 안내](safety.md)를 따릅니다.
