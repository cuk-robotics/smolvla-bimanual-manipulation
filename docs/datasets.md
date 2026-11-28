# 공개 데이터셋과 검증 기록

기존 가루·물·젓기 병합 결과를 한곳에 모았습니다. 기존 공개 자료는 각 기록일의 업로드·검증 상태이며, 신규 수집본의 현재 준비·승인 여부는 해당 절에서 구분합니다. 수집 기준은 [녹화 안내](recording.md), 배포 절차는 [Hub 안내](huggingface.md)를 따릅니다.

| 작업 | 실제 시연 수 | 통합본 구성 | 다운로드 화면 |
| --- | ---: | --- | --- |
| 가루 | 105 | 3종 × 35개, 총 146,004프레임 | [가루 라이브러리](dataset-library.html) |
| 물 | 54 | 3조건 × 18개, 60,630프레임 | [물 라이브러리](water-dataset-library.html) |
| 젓기 | 50 | 커피 25 + 말차라떼 25, 66,984프레임; raw/masked 두 버전 | [젓기 다운로드](stir-dataset-library.html) |

이 구성은 총 **209개 단계 시연**이며 연속 전체 제조 209회가 아닙니다. 원본·통합본·raw/masked를 중복 집계하지 않습니다. 젓기 아이스티는 포함되지 않습니다.

<a id="water-combined-20261121"></a>
## 커피·말차 물붓기 100개 통합본 — 2026-11-21 공개 완료

두 버전의 링크와 차이만 간단히 설명한 단일 파일 전달용 안내: [물붓기 데이터셋 HTML](water-pouring-datasets.html). 외부 이미지·스타일·스크립트 없이 이 파일 하나를 공유할 수 있습니다.

커피 정상 1차 `_resume08` 완료본 30개·33,396프레임, 정상 2차 15개·15,180프레임, 복구 5개·4,277프레임의 총 50개·52,853프레임을 확인했습니다. 미완료 시연을 포함한 중단 원본 9개는 보존하고 제외했습니다.

| 범위 | 로컬 경로 | 회차 | 프레임 |
| --- | --- | ---: | ---: |
| 커피 단독 | `data/merged/water_coffee_board_20261121_50/{masked,raw}` | 각 50 | 각 52,853 |
| 커피·말차 통합 | `data/merged/water_coffee_matcha_board_20261121_100/{masked,raw}` | 각 100 | 각 116,902 |

두 버전은 같은 고유 시연 100개를 공유하며 raw가 언마스크 버전입니다. 작업 문장은 모두 `Pour water into the cup.` 하나입니다. 커피 정상 0–44·복구 45–49, 말차 정상 50–94·복구 95–99이며 각 `meta/episode_mapping.csv`에 원본 대응을 보관했습니다. 복구 세부 유형은 추정하지 않았습니다.

커피 18영상·211,412영상 프레임 전체 디코딩·시간값과 50회차 동작 표본, 말차 기존 검증 영상 해시를 확인했습니다. 공식 LeRobot 무재인코딩 병합과 수치 통계 재계산 후 커피 각150관측·통합 각300관측·회차 끝 패딩·Windows spawn 로더를 검사했습니다. 커피 원본·사본113파일·말차 통합43파일·중단 원본11파일의 해시가 보존됐습니다. 정량 물 투입·실물 정책 성공률은 미검증입니다.

사용자의 공개 업로드 승인 후 다음 두 저장소를 신규 생성·배포했습니다. 두 `v3.0` 태그는 아래 고정 커밋을 가리킵니다. 전송 대상 79파일의 크기·해시와 비로그인 카드·메타데이터·회차표 다운로드 및 각 카메라 영상 접근을 확인했습니다. 파일 수와 용량은 Hub 자동 `.gitattributes`를 제외한 payload 기준입니다.

| 버전 | 공개 데이터셋 | 고정 커밋 | 파일 / 바이트 |
| --- | --- | --- | --- |
| 마스크 | [so101_water_masked_100](https://huggingface.co/datasets/lmsforAI/so101_water_masked_100) | `2e545742789aa85da01b95888cdc7837163ce9d7` | 39 / 2,256,873,091 |
| 언마스크 | [so101_water_unmasked_100](https://huggingface.co/datasets/lmsforAI/so101_water_unmasked_100) | `4f315976cc53668f45ed006b0aed234d3fdeca44` | 40 / 2,473,205,866 |

설정·보정·로그·수집 원본 폴더는 전송하지 않았습니다. 가루와 과거 물54개는 포함하지 않습니다. 상세 보고서·승인·manifest·원격 검증 결과는 Git 제외 `outputs/water_coffee_matcha_merge_20261121/`의 report.md·approval.json·publication_plan.json·publication.json·public_access_check.json에 보관합니다.

<a id="water-20261121"></a>
## 신규 녹차·말차 조건 물붓기 로컬 통합본 — 2026-11-21

정상 30+15개와 복구 5개를 병합해 **각 50회차·64,049프레임**인 독립 3영상 데이터셋을 만들었습니다. 상단의 과거 공개 물 54개와 별개이며 두 버전은 같은 고유 시연 50개입니다. 업로드는 수행하지 않았습니다.

| 버전 | 로컬 경로 | 로컬 데이터셋 ID |
| --- | --- | --- |
| 마스크 적용본·학습 기본 | `data/merged/water_matcha_latte_board_20261121_50/masked` | `local/water_matcha_latte_board_20261121_50_masked` |
| 입력 원본 탑뷰 | `data/merged/water_matcha_latte_board_20261121_50/raw` | `local/water_matcha_latte_board_20261121_50_raw` |

정상 1차 `20261121_164830_270267` 30개·41,085프레임은 통합 0–29번, 정상 2차 `20261121_185549_625446` 15개·17,862프레임은 30–44번, 복구 `20261121_195042_904243` 5개·5,102프레임은 45–49번입니다. 작업 문장은 모두 `Pour water into the cup.`입니다. 각 `meta/episode_mapping.csv`에 원본 대응을 기록했고 복구 세부 유형은 임의 추정하지 않았습니다.

원본 영상 16개·256,196영상 프레임의 전체 디코딩·시간값과 기존 사본의 값·해시 일치를 확인했습니다. 공식 LeRobot 병합으로 영상 재인코딩 없이 복사하고 모든 수치 통계를 실제값으로 재계산했습니다. 두 버전 각각 TorchCodec 150관측·50회차 끝 패딩·Windows spawn 데이터 로더를 검사했고 원본 102파일의 해시가 보존됐습니다. 50회차 탑뷰와 복구 상세 표본을 육안 검토했으며 정량 투입·실물 정책 성공률은 미검증입니다.

이번 입력 원본 탑뷰 표본에는 방·바닥이 보이며 과거 말차 가루의 이미 마스크된 입력과 구분됩니다. 상세 근거는 Git 제외 `outputs/water_matcha_merge_20261121/report.md`입니다. 커피 물붓기는 사용자 보고 기준 녹화 진행 중이며 이번 병합·검사 범위 밖입니다. 기존 학습 설정·장치·녹화 실행기는 변경하지 않았습니다.

<a id="powder-20261121"></a>
## 커피·말차 가루붓기 마스크 통합본 — 2026-11-21

| 데이터셋 | 로컬 경로 | 회차 | 프레임 |
| --- | --- | ---: | ---: |
| 말차 단독 | `data/merged/powder_matcha_latte_board_20261121_75/masked` | 75 | 122,579 |
| 커피·말차 통합 | `data/merged/powder_coffee_matcha_board_20261121_150/masked` | 150 | 238,510 |

커피와 말차가 각각 정상 70회·복구 5회이며, 통합본은 두 작업 지시문을 유지합니다. 통합 회차 0–74는 커피, 75–149는 말차입니다. 말차 정상 3차는 이어쓰기 완료본 10개를 사용했습니다. 회차 대응은 `meta/episode_mapping.csv`에 있습니다.

말차 원본 입력 탑뷰 표본에도 회색 바닥 가림이 관측되어, 사용자 지시에 따라 이번 통합은 마스크 적용본으로 준비했습니다. 말차 원본 영상 30개 전체의 디코딩, 관절 값과 영상 해시 보존, TorchCodec 로딩을 확인했습니다. 상세 검증은 Git 제외 `outputs/powder_coffee_matcha_merge_20261121/report.md`에 있습니다.

마스크 통합본은 [lmsforAI/so101_powder_masked_150](https://huggingface.co/datasets/lmsforAI/so101_powder_masked_150)에 공개했습니다. 태그 `v3.0`의 고정 커밋은 `f1a000c5f2f541ec2641c2549cb25e9d3d8b66e6`입니다. 원격 52파일의 해시와 로그인 없는 자료 접근을 확인했습니다.

<a id="coffee-20261119"></a>
## 신규 커피 가루 로컬 통합본 — 2026-11-19

현재 환경에서 새로 수집한 커피 정상 70개와 복구 5개를 로컬에서 검사·병합했습니다. **각 75회차·115,931프레임**인 masked/raw 독립 3영상 데이터셋이며, 상단 공개 데이터 수량과 별개입니다. 업로드는 수행하지 않았습니다.

| 버전 | 로컬 경로 | 로컬 데이터셋 ID |
| --- | --- | --- |
| 마스크 적용본·학습 기본 | `data/merged/powder_coffee_board_20261119_75/masked` | `local/powder_coffee_board_20261119_75_masked` |
| 원본 탑뷰 | `data/merged/powder_coffee_board_20261119_75/raw` | `local/powder_coffee_board_20261119_75_raw` |

정상 30+30+10개는 통합 episode_index 0–69, 복구 5개는 70–74입니다. 사용자가 확인한 실제 복구 순서는 위 잡기 → 틀어진 통 재접근 → 위 잡기 → 끝 잡기 → 끝 잡기입니다. 원본·회차 대응은 각 통합본의 `meta/episode_mapping.csv`·`meta/merge_provenance.json`에 있습니다. 빈 세션 6개와 이전 1회차 초기 세션은 보존하고 제외했습니다.

수집 원본 영상 26개·463,724프레임을 전부 디코딩해 프레임 수·PTS·손상을 검사했습니다. 공식 병합으로 영상 재인코딩 없이 복사하고, 프레임 값·회차 경계·영상 해시·원본 146파일 보존을 확인했습니다. 새 통합본의 전역·회차별 수치 통계는 실제 저장값으로 재계산했습니다. 두 버전 모두 TorchCodec 회차당 3시점 로딩과 Windows spawn 데이터 로더를 검사했습니다.

75회차 탑뷰 표본과 복구 상세 표본을 검토했으며, 모든 프레임의 의미적 성공·정량 투입·학습 성능을 검증한 것은 아닙니다. 회차 삭제·준비 구간 절단은 하지 않았습니다. 상세 보고서와 검증 JSON은 Git 제외 `outputs/powder_coffee_merge_20261119/`에 있습니다. 기존 학습 설정의 데이터 선택은 변경하지 않았습니다.

<a id="powder"></a>
## 가루 — 2026-10-19

각 종류의 정상 30개와 복구 5개를 병합했습니다. 아래 저장소는 모두 `lmsforAI/` 계정의 공개 Dataset입니다.

| 종류 | 통합 저장소 | 회차 | 프레임 | 고정 revision |
| --- | --- | ---: | ---: | --- |
| 커피 | [so101_powder_coffee_v2_merged35_20261019](https://huggingface.co/datasets/lmsforAI/so101_powder_coffee_v2_merged35_20261019) | 35 | 47,675 | `d044f10904c094370add1abdbc0eb5ae2b0ab502` |
| 아이스티 | [so101_powder_icetea_v2_merged35_20261019](https://huggingface.co/datasets/lmsforAI/so101_powder_icetea_v2_merged35_20261019) | 35 | 50,399 | `9ca948438dce3c0c322a12a7b0ab7a7ecabe067e` |
| 녹차라떼 | [so101_powder_greentea_v2_merged35_20261019](https://huggingface.co/datasets/lmsforAI/so101_powder_greentea_v2_merged35_20261019) | 35 | 47,930 | `f63e0b1d70f93df3a5eea6ac4c18a62e643a5fcc` |

정상 원본 0–29 → 통합 0–29, 복구 원본 0–4 → 통합 30–34입니다. 원본 ID에도 `lmsforAI/`를 붙입니다.

| 종류 | 정상 원본 | 복구 원본 |
| --- | --- | --- |
| 커피 | `so101_powder_coffee_v2_20261019_151631_424392` | `so101_powder_coffee_recovery_v2_20261019_161107_490583` |
| 아이스티 | `so101_powder_icetea_v2_20261019_164413_756570` | `so101_powder_icetea_recovery_v2_20261019_180052_322503` |
| 녹차라떼 | `so101_powder_greentea_v2_20261019_183148_147926` | `so101_powder_greentea_recovery_v2_20261019_200223_760168` |

원본 고정 revision·회차·분류·해시는 각 통합본의 `episode_mapping.csv`와 `meta/provenance.json`에 보관합니다. 당시 원본 6개 payload 58파일, 통합본 3개 payload 54파일을 원격 해시와 대조하고 원본 revision 유지 및 통합본 v3.0 태그를 확인했습니다. 105회차의 처음·마지막 210시점을 LeRobot/PyAV로 로드했습니다.

일부 원본 수치 통계와 실제 프레임의 불일치를 확인해 통합본의 수치 통계를 다시 계산했습니다. 원본 통계는 변경하지 않았습니다. 정상/복구 구분은 수집 그룹 기준이며 복구 품질·정책 향상을 전수 검증한 분류가 아닙니다.

<a id="water"></a>
## 물 — 2026-10-20

공개 통합본: [lmsforAI/so101_water_v2_merged54_20261020](https://huggingface.co/datasets/lmsforAI/so101_water_v2_merged54_20261020). **54회차·60,630프레임**, 고정 revision `fe4c0855ef99785b3b89567828b520b6833b3bb0`. 당시 v3.0 태그도 같은 commit이었습니다.

| 컵 조건 | 원본 (`lmsforAI/` 아래) | 프레임 | 원본 → 통합 회차 | 원본 revision |
| --- | --- | ---: | --- | --- |
| 커피 | `so101_water_coffee_v2_20261020_050444_130331` | 22,931 | 0–17 → 0–17 | `44c0e097c9acc3b0e5a3ae98db1de350bafe73c1` |
| 아이스티 | `so101_water_icetea_v2_20261020_070918_386791` | 17,889 | 0–17 → 18–35 | `c4766e7acf5cf46e0619426ea568931c4634409b` |
| 녹차라떼 | `so101_water_greentea_v2_20261020_061300_265602` | 19,810 | 0–17 → 36–53 | `fd6c1a253441fdcb9f61c2a0f9372c314d21bfbb` |

작업 문장은 모두 `Pour water into the cup.`입니다. 0회차 실패 세션과 과거 water_v1은 제외했습니다. 원본 payload 25파일·통합본 20파일을 원격 크기/해시와 대조하고 원본 revision 유지, 영상 10파일의 원본 SHA-256 일치를 확인했습니다. 54회차의 처음·마지막 108시점을 LeRobot/PyAV로 읽었습니다. 물 양·시연 성공률은 별도 평가 대상입니다.

<a id="stir"></a>
## 젓기 — 2026-10-31

| top 조건 | 공개 저장소 | 회차 / 프레임 | 고정 revision |
| --- | --- | --- | --- |
| 원본 | [so101_stir_merged50_20261031_raw](https://huggingface.co/datasets/lmsforAI/so101_stir_merged50_20261031_raw) | 50 / 66,984 | `796a9348ee9fc16addb260882a2f82acf4038b91` |
| 마스크 | [so101_stir_merged50_20261031_masked](https://huggingface.co/datasets/lmsforAI/so101_stir_merged50_20261031_masked) | 50 / 66,984 | `9c797baa761d6ebc2798b251e38032425b996f5e` |

각 22개 업로드 파일 기준 raw 1,431,943,567바이트, masked 1,301,273,614바이트입니다. Hub 기본 `.gitattributes`는 제외한 수치입니다. 당시 공개 상태(`private=false`)와 main/v3.0의 revision 일치, 두 저장소의 파일 목록·크기·해시를 모두 확인했습니다.

| 음료 | 로컬 수집 세션 식별자 | 원본 → 통합 회차 | 프레임 |
| --- | --- | --- | ---: |
| 커피 | `so101_stir_coffee_top_pair/20261031_050416_868075` | 0–24 → 0–24 | 34,191 |
| 말차라떼 | `so101_stir_matcha_latte_top_pair/20261031_155223_757066` | 0–24 → 25–49 | 32,793 |

말차는 전원 중단 후 이어쓰기를 포함한 최종 25개입니다. 과거 저장 4개에서 추가 21개를 안내한 명령은 현재 실행 기준이 아닙니다. 두 음료의 작업 문장은 정확히 `Stir the mixture in the cup with the muddler.`입니다.

두 통합본은 데이터 열·손목 영상·회차 대응이 동일하고 top 조건만 다릅니다. 동일한 고정 바닥 마스크 해시를 확인했습니다. 수집 원본 2개는 4영상이며, 음료별 raw/masked 사본 4개와 함께 보존됩니다. 로컬 prepared 사본의 ID가 원격 게시를 뜻하지는 않습니다. 공개 전송은 위 통합본 두 개에 수행했습니다.

통합본별 영상 12개를 재인코딩 없이 복사하고 원본 SHA-256 일치를 확인했습니다. 각 50회차의 처음·마지막, 두 통합본 합계 200관측을 실제 LeRobot/PyAV로 읽어 영상 shape/유한값·state/action·회차/task를 확인했습니다. 원본 6폴더·로컬 설정·보정의 보존도 당시 검사했습니다.

공개 `episode_mapping.csv`와 `meta/provenance.json`에 원본 ID·회차·해시·병합 방법을 기록하며 로컬 절대 경로는 제외했습니다. 당시 `train: 0:50`이고 별도 평가 분할은 없었습니다. raw/masked 비교에는 같은 분할을 적용합니다.

## P1 젓기 60회 — 2026-11-09 공개

커피 30회와 말차라떼 30회로 구성한 별도 수집본입니다. 두 버전 모두 77,799프레임이며 탑뷰의 마스크 적용 여부만 다릅니다. 통합 인덱스 45는 원본 말차라떼 15번을 다시 찍은 시연입니다. 해당 회차를 제외하는 과정에서 일부 말차라떼 영상 파일을 재인코딩했습니다.

| 탑뷰 | 공개 저장소 | 고정 revision |
| --- | --- | --- |
| 원본 | [so101_stir_p1_merged60_20261108_raw](https://huggingface.co/datasets/lmsforAI/so101_stir_p1_merged60_20261108_raw) | `e3106e30feb695cfad2d71ded4eacaeca214f329` |
| 마스크 | [so101_stir_p1_merged60_20261108_masked](https://huggingface.co/datasets/lmsforAI/so101_stir_p1_merged60_20261108_masked) | `e1fb715b44050d3dab7045ba3e8f6d4ce20fc4a0` |

각 저장소의 31개 파일 해시와 `v3.0` 태그를 확인했습니다. [데이터셋 링크와 사용 안내](stir-p1-merged60.html).

## P1 머들러 삽입·반납 각 50회 — 2026-11-09 공개

작업마다 커피 25회와 말차라떼 25회를 병합했습니다. 삽입은 버전별 33,869프레임, 인출·반납은 19,293프레임입니다. 같은 작업의 두 버전은 탑뷰 마스크 적용 여부만 다릅니다. [학습용 데이터셋 링크](muddler-p1-merged50.html).

| 작업 | 탑뷰 | 공개 저장소 | 고정 revision |
| --- | --- | --- | --- |
| 삽입 | 원본 | [insert raw](https://huggingface.co/datasets/lmsforAI/so101_muddler_insert_p1_merged50_20261109_raw) | `98ca3aac6386e58dc9711cb810aed5e49490562e` |
| 삽입 | 마스크 | [insert masked](https://huggingface.co/datasets/lmsforAI/so101_muddler_insert_p1_merged50_20261109_masked) | `b6736f38109b08b912dbed7642a5eb8df1f7b6a8` |
| 인출·반납 | 원본 | [retrieve raw](https://huggingface.co/datasets/lmsforAI/so101_muddler_retrieve_p1_merged50_20261109_raw) | `7cd7dd0a139f71f90c4183a653b59a28d2fdf168` |
| 인출·반납 | 마스크 | [retrieve masked](https://huggingface.co/datasets/lmsforAI/so101_muddler_retrieve_p1_merged50_20261109_masked) | `ba4326800e64a54d1ac597edb0fbe58ac3350a06` |

각 저장소의 14개 업로드 파일과 `v3.0` 태그를 확인했습니다. 커피와 말차 영상의 시간 기준이 달라 카메라별 MP4 두 개를 재인코딩 없이 보존했습니다. LeRobot 회차 메타데이터에서 두 파일을 참조합니다. 로컬 검증과 공개 기록은 `outputs/muddler_p1_merged50_20261109/`에 있습니다.

## P1 머들러 추가 시연 — 2026-11-15 공개

커피와 말차라떼의 정상 추가 시연은 작업마다 음료별 5회씩입니다. 복구본은 커피 재파지·삽입 2회와 말차라떼 위치 보정·인출·반납 1회의 기존 지시문을 유지합니다.

| 데이터셋 | 회차 | 프레임 | 원본 탑뷰 | 마스크 탑뷰 |
| --- | ---: | ---: | --- | --- |
| 정상 접근·삽입 | 10 | 7,448 | [Raw](https://huggingface.co/datasets/lmsforAI/so101_muddler_p1_supplement_insert_20261115_raw) | [Masked](https://huggingface.co/datasets/lmsforAI/so101_muddler_p1_supplement_insert_20261115_masked) |
| 정상 인출·반납 | 10 | 4,685 | [Raw](https://huggingface.co/datasets/lmsforAI/so101_muddler_p1_supplement_retrieve_20261115_raw) | [Masked](https://huggingface.co/datasets/lmsforAI/so101_muddler_p1_supplement_retrieve_20261115_masked) |
| 복구 | 3 | 3,587 | [Raw](https://huggingface.co/datasets/lmsforAI/so101_muddler_p1_supplement_recovery_20261115_raw) | [Masked](https://huggingface.co/datasets/lmsforAI/so101_muddler_p1_supplement_recovery_20261115_masked) |

공개 저장소 6개의 `v3.0` 태그, 비로그인 다운로드 접근, 업로드 파일 106개의 크기와 해시를 확인했습니다. [팀용 다운로드 HTML](muddler-p1-supplement.html)에서 고정 revision의 다운로드 명령과 회차 대응표를 찾을 수 있습니다.

## P1 머들러 삽입·회수 각 50회 — 2026-11-24 공개

컵 안 정지 지점에서 분리한 삽입 전용과 회수·반납 전용 데이터셋입니다. 각각 커피 30개·말차 20개로 구성되며 탑뷰의 바닥과 외곽에 v4 마스크를 적용했습니다. `meta/episode_mapping.csv`에 원본 회차와 분리 경계가 있습니다. [팀원 공유용 다운로드 안내](muddler-split-50.html).

| 작업 | 에피소드 | 프레임 | Hugging Face 공개 마스크 탑뷰 |
| --- | ---: | ---: | --- |
| 삽입 전용 | 50 | 44,226 | [삽입](https://huggingface.co/datasets/lmsforAI/so101_muddler_insert_p1_coffee30_matcha20_20261124_masked/tree/72742e8ea5a059daf49e541c08b5004bc7d8fa4d) |
| 회수·반납 전용 | 50 | 27,350 | [회수·반납](https://huggingface.co/datasets/lmsforAI/so101_muddler_retrieve_p1_coffee30_matcha20_20261124_masked/tree/b1687b4943d6fe7c4c8b02a689f67e53ef8c4e85) |

두 공개 저장소의 `v3.0` 태그와 전송 파일 22개의 크기·해시를 확인했습니다. 비로그인 상태에서 카드·메타데이터·회차표와 카메라별 MP4의 첫 1,024바이트를 대조했습니다. 이전에 공개한 왕복본의 마스크·원본 저장소는 삭제했습니다.

## 이전 통합본의 공통 병합 방법과 검증 한계

- 설치된 공식 `lerobot.datasets.aggregate.aggregate_datasets`로 새 통합본을 만들었습니다. `concatenate_videos=False`, `concatenate_data=False`로 원본 파일을 분리 유지하고 영상 재인코딩을 하지 않았습니다.
- LeRobot v3.0, 명목 30 FPS, 3영상 `left_wrist/right_wrist/top` 각 640×480 RGB, state/action 각 12차원입니다. 실제 feature 이름·순서를 보존했으며 모든 값을 degree로 단정하지 않습니다. 보정·정규화·물리적 좌우 대응은 메타데이터만으로 확정할 수 없습니다.
- 작업/schema 일치, 모든 프레임 열의 값 보존(전역 index/episode_index 재배치 제외), 회차 길이·경계·timestamp·파일 참조를 확인했습니다.
- 통합본의 전역·회차별 수치 통계는 실제 프레임에서 float64·모집단 표준편차·선형 분위수로 계산했습니다. 영상 통계는 공식 원본 표본 통계 집계를 유지했습니다.
- 원격 대조는 LFS의 SHA-256과 일반 파일의 Git blob SHA-1을 사용했습니다. 고정 revision을 재현 기준으로 삼으며 이후 main/tag 변경 여부는 재사용 시 확인합니다.

이는 구조·값 보존·표본 로딩·배포 검증입니다. 모든 영상의 의미적 성공, 혼합 품질, 센서 실측 FPS, 학습·실물 성능을 입증하지 않습니다. [평가 계획](evaluation.md)을 별도로 적용합니다.

## 로컬 근거와 이전 데이터

검사 코드·로그·manifest·수치 통계는 Git 제외 `outputs/powder_merge_20261019/`, `outputs/water_merge_20261020/`, `outputs/stir_merge_20261031/`에 보관합니다. 젓기 업로드 최종 상태는 `publication.json`이 기준이며 병합 직후 `verification.json`의 업로드 대기는 과거 상태입니다. 상세 원문은 `docs/local/history/`에 남깁니다.

이전 가루 v1 공개본 [so101_bimanual_beverage_powder_v1](https://huggingface.co/datasets/lmsforAI/so101_bimanual_beverage_powder_v1)은 2026-10-06의 50회차·89,771프레임 별도 데이터입니다. 업로드 revision `ea4d7d9c23434eb919db85c082dac21b1056eb3c`, 카드 수정 revision `aed8afb4bc681509a72a2a8eddb5761570b3e749`이며 위 v2 수량에 포함하지 않습니다. 당시 작업 문장의 `fixed central bowl`과 팔 방향 조건도 달라 호환성을 검증 없이 가정하지 않습니다. 전체 이력은 정리 전 Hub 문서의 로컬 백업에 보관합니다.
