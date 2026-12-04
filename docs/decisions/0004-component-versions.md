# 0004. 구성 요소 버전 선택 기준과 결정

- **상태**: 채택 (2026-12-04 18:05 적용)
- **결정자**: 사용자

## 배경

1차 구성(`caa22d0`)의 Kafka 3.9.0, PostgreSQL 16, Grafana 11.4.0과 Dockerfile의 uv 0.8.18은 최신 정보를 확인하지 않고 골랐다. Flink 버전을 정하며 처음에 "Flink 2.3용 Kafka 커넥터가 없다"고 했으나, 검색 결과 수를 제한한 탓에 놓친 것이었고 실제로는 있었다. 같은 실수를 막으려고 기준을 정하고 공식 저장소로 다시 결정한다.

## 기준

1. **지원 중인 버전만** 쓴다. 각 프로젝트의 공식 지원 정책을 따른다.
2. **새 minor·major의 `.0`은 피하고** 버그 수정이 한 번 이상 나온 최신 버전을 쓴다. 단, 바로 앞 버전이 곧 지원 종료될 것으로 보이면 예외로 한다.
3. **구성 요소끼리 호환**을 확인한다(Flink ↔ 커넥터 ↔ PyFlink ↔ Python, Kafka 브로커 ↔ 클라이언트).
4. **재현 가능하게 고정**한다. 이미지는 patch 버전까지, 파이썬 패키지는 `uv.lock`으로 고정한다.
5. 버전은 **분기마다 다시 점검**하고 이 문서를 고친다.

## 결정

| 구성 요소 | 이전 | 결정 | 이유 |
|---|---|---|---|
| Apache Flink | (미사용) | **2.3.0** (`flink:2.3.0-scala_2.12-java17`) | 최신 안정판. 기준 2의 예외: 2.x는 4~6개월마다 minor가 나와(2.2.0 2025-12, 2.3.0 2026-06) 2.4가 나오면 2.2는 지원이 끝날 것으로 보인다(추정). 지원 정책은 "현재와 이전 minor"로 보이나 원문 미확정 |
| Java (Flink) | - | **17** | Flink 2.x의 기본·권장 버전. 21은 실험적 지원 |
| Flink Kafka 커넥터 | - | **`flink-sql-connector-kafka` 5.1.0-2.3** | Flink 2.3용 공식 커넥터. 호환 2.2.x·2.3.x, 내부 `kafka-clients` 4.2.0 |
| PyFlink | - | **`apache-flink` 2.3.0** | Flink와 버전을 맞춰야 함. Python 3.9~3.12 지원 |
| Apache Kafka | 3.9.0 | **4.3.2** | 지원 목록 4.4.0, 4.3.2, 4.2.2 중 기준 2로 4.4.0(첫 릴리스)을 피함. 4.x는 KRaft 전용이라 지금 구성과 같음. 클라이언트는 2.1 이상이면 됨(커넥터 4.2.0, librdkafka 기반 confluent-kafka 모두 해당) |
| PostgreSQL | 16 | **18.7** | 최신은 19.0이지만 2026-11-19 출시된 `.0`(기준 2). 18은 2030-11-14까지 지원(16은 2028-11-09). **18부터 이미지의 데이터 경로가 바뀌어** 볼륨을 `/var/lib/postgresql`에 마운트해야 함 |
| Grafana | `grafana/grafana-oss:11.4.0` | **`grafana/grafana:13.3.2`** | `grafana/grafana-oss` 이미지는 2026-06(13.0.2) 이후 갱신이 없고 `grafana/grafana`는 2026-11-24까지 갱신됨. 13.0의 호환 변경(데이터소스 숫자 ID API 비활성화, `grafana-cli` 제거 등)은 지금 설정(UID로 연결)에 영향 없음 |
| Python (이미지) | `3.12-slim` | **`3.12.16-slim-bookworm`** | PyFlink가 3.12까지만 지원하므로 수집기·적재기·Flink 잡을 3.12로 통일. patch까지 고정 |
| uv | 0.8.18 | **0.13.12** | 이전 값은 PC에 깔린 버전을 그대로 쓴 것. 공식 이미지(`ghcr.io/astral-sh/uv`)에서 복사하는 방식으로 고정 |
| confluent-kafka | `>=2.6` | **`>=2.16`** (잠금 2.16.2) | 하한을 실제로 시험한 버전으로 올림 |
| psycopg | `>=3.2` | **`>=3.3`** (잠금 3.3.9) | 같은 이유 |

## 버린 대안

| 대안 | 이유 |
|---|---|
| Flink 2.2.1 + 커넥터 5.1.0-2.2 | 버그 수정판이라 기준 2에 맞지만, 2.4가 나오면 지원이 끝날 가능성이 높다 |
| Kafka 4.4.0 | 최신이지만 새 minor의 첫 릴리스 |
| PostgreSQL 19.0 | 출시 2주된 `.0` |
| Grafana 12.4.16 | 아직 갱신되지만 13 계열을 피할 이유를 찾지 못함 |

## 적용할 때 주의

- **PostgreSQL 16 → 18**: 메이저 간 데이터 디렉터리는 호환되지 않는다. 지금 DB에는 12-04 17:42 이후 기록만 있고 원본은 `data/raw/`에 모두 있으므로, 볼륨을 새로 만들고 원본에서 다시 적재한다.
- **Kafka 3.9 → 4.3**: 토픽에는 최근 원본만 있고 모두 `data/raw/`에 있으므로 볼륨을 새로 만든다.
- 적용하는 동안 수집기는 원본 파일에 계속 쓴다.

## 적용 결과 (2026-12-04)

- DB·Kafka·Grafana 볼륨을 새로 만들고 `data/raw/` 원본 188건을 Kafka로 다시 흘려 채웠다.
- PostgreSQL 18.7, Kafka 4.3.2, Grafana 13.3.2, Flink 2.3.0(PyFlink 2.3.0, Python 3.12.3) 기동 확인.

## 근거

- Flink 다운로드·지원 문구, Java 호환: flink.apache.org/downloads, nightlies.apache.org Flink 2.2 Java 호환 문서
- 커넥터·PyFlink 버전과 날짜: Maven Central `flink-sql-connector-kafka` 메타데이터, `flink-connector-kafka-parent` 5.1.0-2.3 POM, PyPI `apache-flink`
- Kafka 지원 목록·클라이언트 최소 버전: kafka.apache.org/community/downloads, Kafka 4.0 업그레이드 문서
- PostgreSQL 지원 기간: postgresql.org/support/versioning, 이미지 경로 변경: hub.docker.com/_/postgres
- Grafana 이미지 갱신 날짜: Docker Hub `grafana/grafana`, `grafana/grafana-oss` 태그, 13.0 업그레이드 문서
- 모두 2026-12-04 조회
