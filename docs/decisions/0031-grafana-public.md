# 0031. Grafana는 Cloud Run에 두고 대시보드 한 장을 로그인 없이 공개한다
- **상태**: 승인 (2026-12-13, 사용자 "추천대로 가", A안)
- **결정자**: 사용자
- **관계**: F034. 결정 0026(감시) 보강. 알림은 Cloud Monitoring에 남긴다(Grafana 알림 안 씀).

## 배경
- 포트폴리오로 누구나 수집·전달·VM·모델 품질을 볼 수 있어야 한다(사용자). Cloud Run은 재시작하면 파일이 사라져, Grafana 안에서 만든 공개 설정은 남지 않는다.

## 결정
1. Cloud Run `grafana`(grafana/grafana:13.3.3, 최소 0·최대 1). 익명 Viewer로 기본 조직 대시보드를 본다. 편집·설정·사용자·대시보드 저장은 익명에 막힘. 관리자 비밀번호는 Secret Manager `grafana-admin-password`(값은 Terraform 밖에서 무작위로 넣음).
2. 데이터 출처·대시보드는 Git 파일(`infra/grafana/`) → 버킷 `transportacle-grafana-config` → 읽기 전용 마운트. 파일 해시를 환경변수로 넣어 바뀌면 새 리비전으로 다시 읽는다.
3. 서비스 계정 `grafana-viewer`(키 없음): monitoring.viewer, bigquery.jobUser, 데이터셋 `transportacle_public` 읽기, 버킷 객체는 `lake/gold/quality/` 아래만. 원본(raw)은 못 읽는다. BigQuery 조회 1회 상한 50MB(MaxBytesBilled).
4. Cloud Monitoring 패널은 timeSeriesList 조회를 쓴다(PromQL 조회는 Grafana 13.3.3 플러그인이 nil 포인터로 죽음, 12-13 확인).

## 버린 대안
| 대안 | 이유 |
|---|---|
| B: Grafana 공개 대시보드 기능 + Cloud SQL | 월 약 1만 원대 |
| C: 정적 스냅샷 | 실시간 화면이 아님 |
| 공개 조직을 따로 두기 | 공개할 대시보드가 한 장이라 기본 조직 하나로 충분, 관리자도 같은 조직 |

## 남은 위험
- 익명 사용자도 /api/ds/query로 데이터 출처에 임의 조회를 보낼 수 있다. 서비스 계정 권한(지표 보기·집계 표)과 조회 상한 50MB로 막지만, 반복 조회로 BigQuery 비용이 생길 수 있다(무료 1TB/월). 필요하면 프로젝트 일일 조회 할당량을 건다.
- 익명도 데이터 출처 목록(/api/datasources)은 볼 수 있다(비밀값 없음, 프로젝트 ID만).
- 서빙·배치 VM은 Ops Agent가 없어 메모리·서빙 응답·배치 성공 지표가 아직 없다(F034 남은 단계).
