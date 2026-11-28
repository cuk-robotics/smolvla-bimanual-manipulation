# W14 체크포인트 추론

[공통 실행기](../scripts/infer_policy.py)에서 `--model w14-01`, `--model w14-02`, `--model w14-03`으로 선택합니다. 기존 `infer_w14.py` 명령도 같은 실행기로 연결됩니다. 03은 W14 모델 중 가루·물·머들러를 함께 학습한 모델입니다. 다중 작업 학습의 단위는 각 지시문에 대응하는 에피소드입니다. 작업 전환과 완료 판정은 별도 검증이 필요합니다.

| 모델과 학습 대시보드 | 이번 학습에 사용한 작업 | 학습/검증 에피소드 | 총 스텝 / 최저 MSE 스텝 | 최저 정규화 행동 MSE |
| --- | --- | ---: | ---: | ---: |
| [01](https://huggingface.co/datasets/Taem22n/matcha_w14_261125_01/blob/b7650346111000b007bbc070db3915c552254e82/w14_261125_01_dashboard.html) | 머들러 삽입·회수 | 80 / 20 | 7,500 / 2,500 | 0.02174 |
| [02](https://huggingface.co/datasets/Taem22n/w14_261125_02/blob/a98ade1c252ec0b0cd9daaa855eb9647432c3a7c/w14_261125_02_dashboard.html) | 머들러 삽입·회수 | 80 / 20 | 7,500 / 6,000 | 0.02474 |
| [03](https://huggingface.co/datasets/Taem22n/matcha_w14_261125_03/blob/500c2d6d06b214f60a5b25877094366e631f348e/w14_261125_03_dashboard.html) | 커피 가루·말차 가루·물·머들러 삽입·회수 | 378 / 95 | 30,000 / 23,500 | 0.03102 |

01과 02는 동일한 마스크 데이터와 검증 회차를 사용했습니다. 초기 가중치 식별자는 각각 `w14_261123`, `w14_261123_02`이며 체크포인트의 정규화를 계승했습니다. 03은 마스크 데이터셋 9개와 학습 데이터 정규화를 사용했습니다. 표의 수치는 대시보드의 검증 지표입니다. 압축본 배포 가중치의 정확한 스텝과 실물 성공률은 확인이 필요합니다. 세 학습 목록에서 컵 안에서 젓는 독립 지시문은 확인되지 않았습니다.

## 준비

[프로젝트 환경](dependencies.md)의 CUDA·LeRobot과 해당 장치의 로컬 설정·보정을 준비합니다. 다음은 저장소 루트에서 로봇 환경을 활성화한 **Windows PowerShell** 명령입니다. 최초 준비에는 인터넷과 7z를 읽을 수 있는 Windows `tar.exe`가 필요합니다.

```powershell
python scripts/infer_policy.py prepare --model w14-01
python scripts/infer_policy.py prepare --model w14-02
python scripts/infer_policy.py prepare --model w14-03
```

실행기는 고정 Hub revision의 압축본을 SHA-256으로 검사한 뒤 모델별 실행 사본을 만듭니다. 전체 가중치와 전후처리 통계는 배포 파일을 사용합니다. 실행 사본에서는 VLM 설정·토크나이저를 로컬 경로로 연결하고, 정책에 포함된 VLM 가중치를 로드합니다. 기존 `outputs/w14_models/`의 검증된 사본을 재사용하며, 새 실행 사본은 `outputs/policy_inference/`에 저장합니다.

## 장치 점검과 직접 실행

모델 `01`, `02`, `03`에서 `coffee`(커피 가루), `matcha`(녹차라떼 가루), `water`(물), `insert`(머들러 삽입), `retrieve`(회수·반납)를 각각 선택할 수 있습니다. 01·02의 가루와 물은 실물 비교용입니다. 저장 관측 평가에서 11월 23일 선행본보다 관절 목표 오차가 컸으며 실물 완료 여부는 확인이 필요합니다.

`check`는 장치 연결 없이 선택한 정책·검증용 학습 메타데이터·로컬 장치의 관절 순서와 영상 규격을 비교합니다.

```powershell
python scripts/infer_policy.py check insert --model w14-03 --offline
```

OBS 가상 카메라의 **출력**을 01·02의 물 붓기에서는 원본(raw) 탑뷰로, 나머지 조합에서는 마스크 탑뷰로 맞춥니다. 01·02의 물 조건은 11월 23일 선행본의 학습 데이터 기준입니다. 가상 카메라 장면은 실행 전에 직접 선택합니다. 세 모델의 영상 매핑은 top → camera1, 왼손목 → camera2, 오른손목 → camera3입니다. 삽입은 머들러가 홀더에 있는 자세, 회수는 머들러가 컵에 들어간 해당 시연의 시작 자세에서 각각 실행합니다. 물체 배치와 양팔 동작 공간을 확인합니다. [실물 절차](safety.md)

```powershell
python scripts/infer_policy.py run insert --model w14-03 --offline
```

`run`은 실제 양팔을 구동합니다. 한 번에 한 모델·한 작업을 실행하며 기본 시간 상한은 100초, 목표 주기는 30 FPS입니다. 명령에 `--duration-s`를 적으면 그 값이 적용됩니다. 종료는 실행 콘솔에서 Ctrl+C를 누른 뒤 장치 해제 로그를 확인합니다. 기존 상대 목표 차이 제한을 적용하며 자동 복귀는 꺼져 있습니다.
