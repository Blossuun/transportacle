# 실행 시간 기록

무거운 계산(변환, 특징, 학습)의 실행 시간. 최신이 위. 기계: Windows 10, 논리 CPU 6개, RAM 32GB, GTX 1660 SUPER(학습에 미사용).
2026-12-05 19:27 이후 실행은 `logs/runs/`에 정확한 초와 최대 메모리가 자동으로 남는다(`pipeline/runlog.py`). 그 전 시간 출처: 모델별 초는 결과 JSON의 `seconds`, 나머지는 `logs/claude/` 시작 시각과 결과 파일 수정 시각의 차이(대략값). 최대 메모리는 기록하지 않았다(미확인).

## 자동 기록 (`logs/runs`)

<!-- auto:start -->
| 시작 | 작업 | 인자 | 결과 | 시간 | 최대 메모리 | 커밋 |
|---|---|---|---|---|---|---|
| 12-19 00:46 | lead_source_exp | `summarize` | finished | 18초 | 0.8GB | 61fa08d+dirty |
| 12-18 23:57 | lead_source_exp | `run --smoke` | 끝 기록 없음 | - | - | 61fa08d+dirty |
| 12-18 23:54 | lead_source_exp | `prep` | finished | 2분 0초 | 9.6GB | 917d765+dirty |
| 12-18 23:51 | lead_source_exp | `prep` | finished | 2분 32초 | 9.6GB | 917d765+dirty |
| 12-16 20:08 | live_label | `--date 2026-12-15 --redo --source pubsub` | finished | 27초 | 0.8GB | 4e7a131+dirty |
| 12-16 20:05 | predict_daily | `--date 2026-12-15 --no-pull --redo --source pubsub` | finished | 3분 7초 | 1.1GB | 4e7a131+dirty |
| 12-16 00:01 | serving_parity | `-` | finished | 3초 | 0.6GB | 71d3d82+dirty |
| 12-16 00:00 | serving_parity | `-` | finished | 3초 | 0.6GB | 71d3d82+dirty |
| 12-15 23:55 | features | `eta` | finished | 61초 | 11.9GB | 71d3d82+dirty |
| 12-15 23:46 | live_label | `--date 2026-12-10 --date 2026-12-11 --redo` | finished | 4초 | 0.2GB | b7e0550+dirty |
| 12-15 23:42 | build_stop_map | `-` | finished | 9초 | 2.1GB | b7e0550+dirty |
| 12-15 23:39 | live_label | `--date 2026-12-10 --date 2026-12-11 --redo` | finished | 4초 | 0.2GB | b7e0550+dirty |
| 12-15 23:37 | build_stop_map | `-` | finished | 10초 | 2.1GB | b7e0550+dirty |
| 12-15 23:30 | build_stop_map | `-` | finished | 10초 | 2.1GB | f706fe7+dirty |
| 12-15 23:30 | build_stop_map | `-` | crashed (ValueError: stop_id마다 stop_index가 하나가 아님: [(200000108, 20000) | 5초 | 0.1GB | f706fe7+dirty |
| 12-15 23:05 | serving_parity | `-` | finished | 3초 | 0.6GB | 1cd8874+dirty |
| 12-13 19:39 | live_label | `--date 2026-12-11 --redo --source rsync` | finished | 1초 | 0.2GB | 2bd3af1+dirty |
| 12-13 19:39 | predict_daily | `--date 2026-12-11 --no-pull --redo --source rsync` | finished | 4초 | 0.5GB | 2bd3af1+dirty |
| 12-13 19:37 | predict_daily | `--date 2026-12-11 --no-pull --redo --source rsync` | finished | 4초 | 0.5GB | 2bd3af1+dirty |
| 12-13 19:35 | live_label | `--date 2026-12-10 --redo --source rsync` | finished | 1초 | 0.2GB | 2bd3af1+dirty |
| 12-13 19:32 | predict_daily | `--date 2026-12-10 --no-pull --redo --source rsync` | finished | 2분 42초 | 0.5GB | 2bd3af1+dirty |
| 12-13 14:22 | predict_daily | `--date 2026-12-10 --date 2026-12-11 --no-pull --no-weather --redo` | finished | 2초 | 0.5GB | 222fc03+dirty |
| 12-13 14:21 | build_stop_map | `-` | finished | 0초 | 0.1GB | 222fc03+dirty |
| 12-13 13:01 | live_label | `--date 2026-12-10 --date 2026-12-11 --redo` | finished | 1초 | 0.2GB | b6013e3+dirty |
| 12-13 13:00 | predict_daily | `--date 2026-12-10 --date 2026-12-11 --no-pull --no-weather --redo` | finished | 26초 | 3.0GB | b6013e3+dirty |
| 12-13 12:58 | predict_daily | `--date 2026-12-10 --date 2026-12-11 --no-pull --no-weather --redo` | finished | 26초 | 3.0GB | 3f19754+dirty |
| 12-13 12:56 | predict_daily | `--date 2026-12-10 --date 2026-12-11 --no-pull --no-weather --redo` | finished | 26초 | 3.0GB | 80f78fa+dirty |
| 12-13 12:50 | live_lookup | `data/lake/raw/live_vm/2026-12-11.jsonl --at 2026-12-11T18:30 --json` | finished | 25초 | 3.0GB | a5a8f8e+dirty |
| 12-13 12:48 | live_lookup | `data/lake/raw/live_vm/2026-12-11.jsonl --at 2026-12-11T18:30` | finished | 28초 | 3.0GB | a5a8f8e+dirty |
| 12-12 14:21 | live_lookup | `data/lake/raw/live_vm/2026-12-10.jsonl --at 2026-12-10T16:41:00 --json` | finished | 30초 | 3.0GB | a5a8f8e+dirty |
| 12-12 14:20 | live_lookup | `data/lake/raw/live_vm/2026-12-10.jsonl --at 2026-12-10T16:00:00.002` | finished | 28초 | 3.0GB | a5a8f8e+dirty |
| 12-12 14:19 | live_lookup | `data/lake/raw/live_vm/2026-12-10.jsonl --at 2026-12-10T16:41:00` | finished | 38초 | 3.0GB | a5a8f8e+dirty |
| 12-12 14:14 | live_lookup | `C:\Users\SSUUNN\AppData\Local\Temp\s3_check\watch_src.jsonl --watch --count 1 --latency-log C:\Users\SSUUNN\AppData\Local\Temp\s3_check\latency.jsonl` | finished | 72초 | 3.0GB | a5a8f8e+dirty |
| 12-12 14:14 | live_lookup | `data/lake/raw/live_vm/2026-12-10.jsonl --at 2026-12-10T16:41:00.000+09:00 --json` | finished | 28초 | 3.0GB | a5a8f8e+dirty |
| 12-12 14:12 | live_lookup | `data/lake/raw/live_vm/2026-12-10.jsonl --at 2026-12-10T16:00:00.002+09:00` | finished | 30초 | 3.0GB | a5a8f8e+dirty |
| 12-12 14:11 | live_lookup | `data/lake/raw/live_vm/2026-12-10.jsonl --at 2026-12-10T16:41:00.000+09:00` | finished | 30초 | 3.0GB | a5a8f8e+dirty |
| 12-12 00:47 | live_label | `--date 2026-12-10 --date 2026-12-11 --redo` | finished | 1초 | 0.2GB | b2df991+dirty |
| 12-12 00:46 | predict_daily | `--date 2026-12-10 --date 2026-12-11 --no-pull --no-weather --redo` | finished | 25초 | 3.0GB | b2df991+dirty |
| 12-12 00:02 | live_label | `--date 2026-12-10 --date 2026-12-11` | finished | 0초 | 0.2GB | b2df991+dirty |
| 12-12 00:00 | live_label | `--date 2026-12-10 --date 2026-12-11` | finished | 1초 | 0.2GB | b2df991+dirty |
| 12-11 23:34 | predict_daily | `--no-weather` | finished | 24초 | 0.2GB | b2df991+dirty |
| 12-11 23:32 | predict_daily | `--date 2026-12-10 --date 2026-12-11` | finished | 74초 | 3.1GB | b2df991+dirty |
| 12-11 23:11 | predict_daily | `--date 2028-01-03 --no-pull --no-weather` | crashed (SystemExit: 1) | 0초 | 0.2GB | b2df991+dirty |
| 12-11 23:09 | predict_daily | `--date 2026-12-10 --no-pull --no-weather` | crashed (SystemExit: 1) | 0초 | 0.2GB | b2df991+dirty |
| 12-11 23:09 | predict_daily | `--date 2028-01-03 --no-pull --no-weather` | crashed (SystemExit: 1) | 0초 | 0.2GB | b2df991+dirty |
| 12-11 23:09 | predict_daily | `-` | crashed (SystemExit: 1) | 0초 | 0.2GB | b2df991+dirty |
| 12-11 23:05 | serve_predict | `data/raw/2026-12-04.jsonl --from 2026-12-04T17:00 --to 2026-12-04T21:59:59` | finished | 25초 | 3.1GB | b2df991+dirty |
| 12-11 23:01 | calendar_day | `-` | finished | 1초 | 0.1GB | b2df991+dirty |
| 12-11 23:00 | serve_predict | `data/raw/2026-12-04.jsonl --from 2026-12-04T17:00 --to 2026-12-04T21:59:59` | finished | 26초 | 3.1GB | b2df991+dirty |
| 12-08 22:40 | serve_predict | `data/raw/2026-12-04.jsonl --from 2026-12-04T00:00 --to 2026-12-04T23:59:59` | finished | 34초 | 3.1GB | f67147b+dirty |
| 12-07 00:36 | lead_time | `lead` | 끝 기록 없음 | - | - | f67147b+dirty |
| 12-07 00:25 | features | `window val` | finished | 11분 25초 | 11.6GB | f67147b+dirty |
| 12-07 00:13 | features | `window full` | finished | 11분 55초 | 11.9GB | f67147b+dirty |
| 12-07 00:09 | features | `base` | finished | 3분 24초 | 11.4GB | f67147b+dirty |
| 12-06 23:42 | serve_predict | `data/raw/2026-12-04.jsonl` | finished | 35초 | 3.1GB | f67147b+dirty |
| 12-06 23:42 | serve_predict | `data/lake/../raw/2026-12-04.jsonl --from 2026-12-04T17:00:00+09:00 --to 2026-12-04T21:59:59+09:00` | crashed (SystemExit: 2) | 0초 | 0.2GB | f67147b+dirty |
| 12-06 23:41 | serving_parity | `-` | finished | 31초 | 3.0GB | f67147b+dirty |
| 12-06 23:37 | serve_predict | `data/raw/2026-12-03.jsonl --from 23:00 --to 23:59:59` | finished | 34초 | 3.0GB | f67147b+dirty |
| 12-06 23:36 | serve_predict | `data/raw/2026-12-04.jsonl --from 17:00 --to 21:59:59` | finished | 32초 | 3.1GB | f67147b+dirty |
| 12-06 23:35 | serve_predict | `data/raw/2026-12-04.jsonl --from 17:00 --to 21:59:59` | finished | 33초 | 3.1GB | f67147b+dirty |
| 12-06 23:35 | serve_predict | `data/raw/2026-12-03.jsonl --from 23:00 --to 23:59:59` | finished | 32초 | 3.0GB | f67147b+dirty |
| 12-06 23:34 | serving_parity | `2026-09-09` | finished | 32초 | 3.0GB | f67147b+dirty |
| 12-06 23:33 | serving_parity | `2026-09-09` | crashed (ValueError: could not convert string to float: 'tue_thu') | 33초 | 3.0GB | f67147b+dirty |
| 12-06 23:29 | serve_predict | `data/raw/2026-12-04.jsonl --from 17:00 --to 21:59:59` | finished | 26초 | 3.1GB | f67147b+dirty |
| 12-06 23:28 | serve_predict | `data/raw/2026-12-03.jsonl --from 23:00 --to 23:59:59` | finished | 30초 | 3.0GB | f67147b+dirty |
| 12-06 23:13 | features | `window full` | finished | 14분 12초 | 11.9GB | f67147b |
| 12-06 22:57 | features | `window full` | finished | 15분 7초 | 11.9GB | f53f196+dirty |
| 12-06 22:01 | compare | `val m2 --only lightgbm` | finished | 5분 1초 | 7.1GB | f53f196+dirty |
| 12-06 21:51 | features | `window val` | finished | 10분 25초 | 11.5GB | f53f196+dirty |
| 12-06 21:42 | curate | `check` | finished | 47초 | 13.8GB | f53f196+dirty |
| 12-06 21:16 | train_final | `-` | finished | 23분 42초 | 25.6GB | f53f196+dirty |
| 12-06 20:03 | train_final | `-` | finished | 23분 29초 | 26.4GB | f53f196+dirty |
| 12-06 17:50 | lead_time | `lead full` | finished | 132분 59초 | 12.5GB | f53f196+dirty |
| 12-06 17:39 | features | `window full` | finished | 10분 46초 | 11.8GB | f53f196+dirty |
| 12-06 16:33 | recalibrate | `-` | finished | 23분 33초 | 26.5GB | f53f196+dirty |
| 12-06 16:00 | calibrate | `-` | finished | 32분 27초 | 25.6GB | f53f196+dirty |
| 12-06 15:07 | lead_time | `split` | finished | 51분 15초 | 26.0GB | f53f196+dirty |
| 12-06 14:30 | lead_time | `eval` | finished | 35분 1초 | 26.7GB | f53f196+dirty |
| 12-06 13:01 | lead_time | `lead` | finished | 88분 45초 | 12.3GB | f53f196+dirty |
| 12-06 00:03 | lead_time | `eval` | finished | 41분 59초 | 25.6GB | f53f196+dirty |
| 12-05 23:11 | lead_time | `lead` | finished | 52분 14초 | 12.8GB | f53f196+dirty |
| 12-05 22:08 | lead_time | `eval` | finished | 27분 48초 | 25.2GB | f53f196+dirty |
| 12-05 21:39 | lead_time | `lead` | finished | 28분 19초 | 12.4GB | f53f196+dirty |
| 12-05 20:30 | recalibrate | `-` | finished | 25분 14초 | 25.1GB | f53f196+dirty |
| 12-05 19:39 | calibrate | `-` | finished | 25분 58초 | 25.3GB | f53f196+dirty |
| 12-05 19:27 | calendar_day | `-` | finished | 3초 | 0.1GB | f53f196+dirty |
| 12-05 19:27 | compare | `-` | crashed (SystemExit: 2) | 0초 | 0.2GB | f53f196 |
| 12-05 19:27 | calendar_day | `-` | finished | 3초 | 0.1GB | f53f196 |
<!-- auto:end -->

## 손으로 적은 기록 (12-05 19:27 이전, 이후는 GCP 스팟 VM 실행)

| 날짜 | 작업 | 명령 | 규모 | 시간 | 비고 |
|---|---|---|---|---|---|
| 12-16 | F027d 다노선 일 배치 12-15 한 파티션 (배치 VM e2-medium) | `f027d_run.sh` → `dagster asset materialize` raw_day~gold_sync | 22노선, 예측 102,677행·정답 885행 | 665초(원본 43초, 예측 약 530초, 정답 50초, 동기화 14초) | cgroup memory.peak 2,263 MiB(페이지 캐시 포함). PC 같은 단계 약 4분 30초 |
| 12-15 | F011 날씨 효과 prep+run (스팟 VM n2-highmem-16, 128GB) | `run_spot.ps1 -Name f011-wx2` → `wx_effect.py prep && run` | 학습 365만·조기 종료 35만·평가 355만, 학습 2번 | prep 254초, run 407초(학습 98+97초), 명령 전체 673초, VM 약 13분(12:50~13:03 UTC) | PC는 적재만 1,417초. n2-highmem-8(64GB)은 prep 중 exit 137(troubleshooting #136). 입력 업로드 약 90초(약 2GB) |
| 12-06 | 5-3a-2 특징 표 `window full` (공통화 전) | `models/features.py window full` | 학습 전체 3,998,201행 | 907초 | 최대 12.2GB(`logs/runs` 20261206T225751) |
| 12-06 | 5-3a-2 특징 표 `window full` (공통화 후) | 같은 명령 | 같음 | 852초 | 최대 12.2GB(`logs/runs` 20261206T231322), 산출물 차이 0 |
| 12-06 | 5-3a-3·4 실시간 예측 시험·특징 비교 | `models/serve_predict.py` 2회, `models/serving_parity.py` | 2~10편 | 26~34초 | 최대 3.1GB |
| 12-05 | 3-5 보정 비교 | `models/calibrate.py` | 학습 352만·보정 47만·평가 420만 × 시점 6 | 1,558초(26분), 학습 168초 | 최대 메모리 25.3GB(`logs/runs`) |
| 12-05 | 3-4 도착 T분 전 비교 | `models/lead_time.py eval` | 학습 400만·평가 420만 행, LightGBM 7회 | k3 385초, 5분 313, 10분 535, 15분 285, 20분 177, 30분 193, 45분 238 (전체 약 43분, 18:52~19:35) | 행 병합에 시작 후 약 10분 |
| 12-05 | 3-4 도착 T분 전 빈자리 | `models/lead_time.py lead` | 1~8월 1.64억 행, 창 함수 6개 | 약 3분 | 출력 874MB |
| 12-05 | 최종 시험 M2 | `models/compare.py test m2 --only lightgbm` | 학습 365만·평가 355만 | 392초(전체 약 7분) | |
| 12-05 | 최종 시험 M1 | `models/compare.py test m1 --only logistic` | 같음 | 10초(전체 약 33초) | |
| 12-05 | 검증 비교 M2 | `models/compare.py val m2` | 학습 352만·보정 47만·평가 420만 | 로지스틱 14초, LightGBM 429, XGBoost 857, CatBoost 2,248, 빈자리 수 529 (전체 약 69분) | CatBoost가 시간 절반 |
| 12-05 | 검증 비교 M1 | `models/compare.py val m1` | 같음 | 로지스틱 12초, LightGBM 87, XGBoost 136, CatBoost 734, 빈자리 수 578 (전체 약 27분) | |
| 12-05 | 특징 표 시험용 | `models/features.py window test` | 기본 행 중 1~10월 | 약 13분 | |
| 12-05 | 특징 표 검증용 | `models/features.py window val` | 기본 행 중 1~8월 | 약 11분 | 첫 실행은 INT32 넘침으로 실패 |
| 12-05 | 특징 기본 행 | `models/features.py base` | 1.88억 행 | 약 3분(마지막 실행 기준) | 출력 1.0GB |
| 12-05 | 기준선 | `models/baseline.py` | 1.9억 행 → 칸 집계표 | 약 10분 | 앞선 3번은 메모리 부족(9.3GiB)으로 실패, troubleshooting #32 |
| 12-04~05 | `stop_visit` 변환 | `pipeline/curate.py stop_visit --month YYYYMM` | 월 약 2천만 행 | 월당 약 6분 | 10개월 2.1억 행 |
