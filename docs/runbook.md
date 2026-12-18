# 운영 대응 절차

알림(결정 0026, `infra/alerting.tf`)마다 확인 → 조치 → 기록 순서. 조치 뒤 `docs/troubleshooting.md` 표 맨 위에 한 줄을 남긴다.

공통 명령(PowerShell):
- VM 접속: `gcloud compute ssh collector --zone us-central1-a`
- 수집기 상태: `sudo systemctl status collector`, `sudo journalctl -u collector --since "-1h"`
- 수집기 로그: 콘솔 로그 탐색기 `log_id("collector_json")`, 또는 VM `~VM_USER/transportacle/logs/collect/날짜.jsonl`
- 오늘 원본 줄 수: `sudo wc -l ~VM_USER/transportacle/data/raw/$(TZ=Asia/Seoul date +%F).jsonl`

## P1 수집기 로그 없음
- 뜻: 수집기 로그가 20분 없다. 수집 시간대면 그동안 원본도 비어 있다.
- 확인: VM이 켜져 있는지(`gcloud compute instances describe collector --zone us-central1-a --format="value(status)"`), `systemctl is-active collector`, Ops Agent `systemctl is-active google-cloud-ops-agent`(에이전트만 죽었으면 수집은 정상일 수 있다: 원본 줄 수로 구분).
- 조치: VM 꺼짐 → `gcloud compute instances start collector --zone us-central1-a`. 수집기 정지 → `sudo systemctl restart collector`. 에이전트만 → `sudo systemctl restart google-cloud-ops-agent`.
- 기록: 공백 시작·끝 시각(공백은 `mark_collector_gaps`가 분석에서 뺀다).

## P1 수집 실패
- 뜻: 재시도 뒤에도 시간 초과·연결 오류·5xx가 5분에 5건 이상.
- 확인: 로그의 `status`·`error`·`elapsed_ms`. VM 밖에서도 같은지 PC에서 `python collector/collect.py --once --tag test --out <임시 폴더>`. 공공데이터포털 공지(장애·점검).
- 조치: 상대 서버 문제면 기다린다(공백 기록). VM 네트워크 문제면 VM 재시작.

## P1 API 오류
- 뜻: 4xx 또는 본문 결과 코드 오류. 재시도해도 같다.
- 확인: 로그 `body` 앞 500자, `resultCode`. 키 미등록·만료, 일일 한도 초과(F013), 요청 변수 변경.
- 조치: 키 문제면 공공데이터포털에서 갱신 후 VM `.env` 교체·재시작(키는 문서·커밋에 적지 않는다). 한도면 호출 수 확인.

## P1 메모리 부족
- 뜻: 커널이 메모리 부족으로 프로세스를 죽였다(e2-micro 964 MiB).
- 확인: `sudo journalctl -k | grep -i "out of memory"`, 죽은 프로세스 이름, `free -m`, `ps -eo rss,comm --sort=-rss | head`.
- 조치: 수집기가 죽었으면 재시작 확인. Ops Agent가 원인이면 지표 수집(otelopscol) 끄기 검토(findings "Ops Agent 설치 전후").

## P1 VM 꺼짐
- 알림 본문의 VM 이름(collector·serving·batch)을 본다. `gcloud compute instances describe <이름> --zone us-central1-a --format="value(status)"`.
- TERMINATED면 `gcloud compute instances start <이름> --zone us-central1-a`. collector는 시작 뒤 `systemctl is-active collector collector-multi`, 수집 시간이면 그 분 원본 줄이 느는지 본다.
- RUNNING인데 알림이면 지표 수집 문제일 수 있다: 시리얼 콘솔 `gcloud compute instances get-serial-port-output <이름> --zone us-central1-a | tail`.

## P2 수집기 재시작
- 뜻: 수집기가 비정상 종료해 systemd가 다시 띄웠다.
- 확인: `logs/collect`의 `crashed` 이벤트와 traceback, `sudo journalctl -u collector`.
- 조치: 원인 코드 수정. 10분 안 3회 이상이면 P1로 다룬다.

## P2 다노선 수집기
다노선 수집기(`collector-multi`, F026)가 멈췄거나 재시작했다. 3103 수집(`collector`)과는 프로세스가 달라 3103 예측에는 영향이 없다.
1. `sudo systemctl status collector-multi`, `sudo journalctl -u collector-multi -n 50`
2. `logs/collect-multi/오늘.jsonl` 마지막 줄의 `event`(crashed면 traceback)
3. `collector/targets.json` 형식 오류면 고쳐서 `sudo systemctl restart collector-multi`. 급하면 `sudo systemctl stop collector-multi`로 멈춰도 3103은 그대로 돈다.

## P2 발행 보류
- 뜻: Pub/Sub 발행 실패가 10분에 10건 이상. 실패분은 VM `data/pubsub_pending.jsonl`에 있고 다음 성공 때 다시 보낸다. 로컬 원본은 정상.
- 확인: 로그 `pubsub_publish_failed`의 `error`(토큰·권한·네트워크), `pending` 수.
- 조치: 권한이면 `infra/pubsub.tf` 확인. 복구 뒤 `pubsub_resent` 로그와 보류 파일 삭제 확인.

## P2 보관 지연
- 뜻: `bus-raw-archive`가 15분 넘게 메시지를 Cloud Storage에 못 쓴다.
- 확인: `gcloud pubsub subscriptions describe bus-raw-archive --format="value(state,cloudStorageConfig.state)"`(PERMISSION_DENIED·NOT_FOUND).
- 조치: 버킷 권한(`infra/storage_archive.tf`) 복구. 메시지는 7일 보존된다.

## P2 실패 메시지
- 뜻: 보관 구독이 5회 실패한 메시지가 `bus-raw-dead`로 옮겨졌다(`bus-raw-dead-hold`에 7일).
- 확인: `gcloud pubsub subscriptions pull bus-raw-dead-hold --limit 5`(ack 없이 보기).
- 조치: 원인 해결 뒤 VM 원본 파일로 해당 시각이 채워졌는지 확인. 필요하면 다시 발행.

## P2 날씨 수집
- 뜻: Cloud Run Job `weather-job`(10분마다, 결정 0033)이 40분 동안 성공하지 못했거나 ERROR 줄(4xx·발행 실패)을 냈다. API허브 일시 시간 초과·5xx는 WARNING이라 알림이 오지 않는다(12-16, 12-19). 서빙은 날씨 결측 규칙으로 계속 예측한다(손해는 Brier 약 +0.0007, findings 12-15).
- 확인: `gcloud run jobs executions list --job weather-job --region us-central1 --limit 5`, 로그 `event=request`의 `status`·`error`(401·403이면 키·활용신청), `weather_done.published`.
- 조치: 키는 Secret `kma-apihub-key` 새 버전, 활용신청은 사용자가 API허브에서. 스케줄러 일시 정지: `gcloud scheduler jobs pause weather-job-every-10m --location us-central1`.

## 서빙 VM 상태 확인
서빙 VM `serving`(F023)은 외부 IP가 없어 IAP 터널로만 들어간다: `gcloud compute ssh serving --zone us-central1-a --tunnel-through-iap`.
1. `sudo systemctl status serving`, `sudo journalctl -u serving -n 30 -o cat`(`restored`·`state` 줄)
2. 최신 상태 `/srv/transportacle/data/serving/state.json`, 매 분 기록 `data/serving/snapshots/날짜.jsonl`
3. 재시작하면 스풀 → 버킷 보관 → 구독 10분 되감기 순으로 복구한다. 그대로 `sudo systemctl restart serving`.

## 배치(Dagster) 확인
배치 VM `batch`(F010): `gcloud compute ssh batch --zone us-central1-a --tunnel-through-iap -- -L 3000:127.0.0.1:3000` 뒤 브라우저 http://127.0.0.1:3000.
1. Runs에서 실패한 실행 → 실패 단계 로그. 고친 뒤 "Re-execute from failure".
2. 날짜 다시 처리: 자산 화면에서 파티션 골라 Materialize(재처리).
3. 서비스: `sudo systemctl status dagster-daemon dagster-webserver`. 산출물은 `/srv/batch/data/lake/gold`, 버킷 `lake/gold/`.

## Grafana
- 주소: `terraform output grafana_url`. 로그인 없이 공개 대시보드만 보인다.
- 관리자 비밀번호: `gcloud secrets versions access latest --secret grafana-admin-password`(화면·문서에 적지 않는다). 바꾸면 `gcloud secrets versions add grafana-admin-password --data-file=-` 뒤 `terraform apply`로 새 리비전.
- 대시보드 수정은 Git의 `infra/grafana/dashboards/public.json`을 고치고 `terraform apply`(UI 수정은 저장되지 않음).
- 패널이 "No data"면: Cloud Run 로그에서 `plugin.stackdriver`·`panic` 확인. Cloud Monitoring은 timeSeriesList 조회만 쓴다(PromQL은 플러그인 오류).
