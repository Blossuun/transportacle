# 데이터 소스 목록

2026-12-02~03에 직접 본 포털과 데이터. 새로 확인하면 맞는 표에 한 줄을 추가한다.

**상태**: 📦 받음 · 🔑 API 사용 가능 · 📝 활용신청 필요 · 👀 후보(내용 미확인) · ❌ 제외
**쓸모**는 3103번 판교→안산 기준이다.

## 한눈에 보기: 지금 쓰는 것

| 용도 | 데이터 | 위치 |
|---|---|---|
| 정류장별 빈자리·시각 | 좌석형 시내버스 잔여 좌석 이력 | `data/gg_seat_history/3103.csv` |
| 편별 도착·출발 시각 | 운행기록표 | `data/gg_seat_history/operation_3103/` |
| 시간대별 혼잡도 | 국토부 노선별 혼잡도 | `data/congestion/41007164/` |
| 실시간 위치·도착 | 경기도 버스위치·버스도착 API | `data/raw/` |
| 공휴일, 날씨 | 천문연 특일, 기상청 ASOS | `data/calendar/`, `data/weather/` |

## 경기데이터드림 ([data.gg.go.kr](https://data.gg.go.kr/portal/data/dataset/searchDatasetPage.do))

키 `GG_DATA_KEY`. 파일은 활용 목적을 제출하고 브라우저로 받는다. curl 접속은 차단됐다. **새 자료는 최신순 목록부터 본다.**

| 데이터 | 기간·단위 | 쓸모 | 상태 |
|---|---|---|---|
| [좌석형 시내버스 정류소별 운행 시간·잔여 좌석 이력](https://data.gg.go.kr/portal/data/service/selectServicePage.do?infId=95606815F8ACB218240439711375&infSeq=2) | 2026-01-01~10-31, 정류장별. 1회성. API는 12월 초 예정 | **가장 높음** | 📦 |
| └ 노선별 자료_2026.zip (730MB) | 카드태그 시각, 잔여좌석. UTF-8, `\|` 구분 | | 📦 |
| └ 운행기록표_2026.zip (1GB 표기) | 편별 정류장 도착·출발. CP949. 사원ID·차량번호 포함 | 12-12 확인: 노선 406개×304일(파일명 `노선ID_rte_날짜_STOP.csv`), 3103은 `216000107_` 304개. 16:30~17:19 정류장 idx 21~25 셀이 304일 중 249일 0(카드태그 `3103.csv`도 같은 구간 0). 원인 미확정. 12-12 브라우저 확인: 제공처 페이지(infSeq=2)에 집계 기준·결측·제외 안내 없음, 설명서 첨부 없음, infSeq=1은 "오류 메세지". 3103은 좌석형 안산 노선 목록에 있고 경기편하G버스(좌석예약제) 목록(gg.go.kr vol208)에는 없음 | 📦 |
| [광역버스 노선별·정류장별·시간대별 일자별 승하차](https://data.gg.go.kr/portal/data/service/selectServicePage.do?infId=96F1E7F440966B9486CB39084852&infSeq=2) | 2025-01-01~12-31 중 335일, **일자×시간×노선×정류장**(5,803만 행), 파일은 월별 12개. 같은 자료의 [Open API](https://data.gg.go.kr/portal/data/service/selectServicePage.do?infId=96F1E7F440966B9486CB39084852&infSeq=3)(`TBGGMETROPLBUSTKALGHTPSN`, 요청 인자 없음, 2026년 포함 여부 미확인)와 data.go.kr 15163060도 같은 자료로 보임. `_2511`은 `_2510`과 해시까지 같은 파일(포털 오류)이라 2025-11 없음 | 중간 | 📦 12개 (`data/lake/raw/gg/broad_bus_boarding_2025/`) |

## 공공데이터포털: API ([data.go.kr](https://www.data.go.kr))

키 `DATA_GO_KR_KEY`(Decoding). 데이터마다 활용신청이 필요하고, 안 하면 403 `SERVICE_KEY_IS_NOT_REGISTERED_ERROR`가 나온다. 한도는 포털에 표기된 개발계정 기준.

| 데이터 | 내용 | 하루 한도 | 쓸모 | 상태 |
|---|---|---|---|---|
| [경기도 버스위치](https://www.data.go.kr/data/15080648/openapi.do) | 노선 전체 차량, 빈자리, `vehId` | 1,000 | 높음 | 🔑 |
| [경기도 버스도착](https://www.data.go.kr/data/15080346/openapi.do) | 정류장별 도착 예측, `flag` | 1,000 | 높음 | 🔑 |
| [국토부 노선별 혼잡도](https://www.data.go.kr/data/15142068/openapi.do) | 정류장·시간대별. 조회 확인 2025-04-16~2026-11-06 | 1,000 | 중간 | 🔑 |
| [국토부 버스노선](https://www.data.go.kr/data/15142030/openapi.do) | `rte_id`와 노선번호. `41007164` = 3103 | 1,000 | ID 확인용 | 🔑 |
| [기상청 ASOS 시간자료](https://www.data.go.kr/data/15057210/openapi.do) | 시간별 기온·강수·적설. 수원(119) 사용 | 10,000 | 보정용 | 🔑 |
| [천문연 특일 정보](https://www.data.go.kr/data/15012690/openapi.do) | 공휴일 | 10,000 | 보정용 | 🔑 |
| [경기도 광역버스 노선·정류장·시간대·일자별 승하차](https://www.data.go.kr/data/15163060/openapi.do) | 경기데이터드림 같은 자료의 data.go.kr 판(추정). 이미 받은 2025 파일과 중복 | 미확인 | 낮음(중복) | ❌ |
| [국토부 정류장별 이용량](https://www.data.go.kr/data/15142066/openapi.do) | 일별(`opr_ymd`)·월별. 시작 연도 미확인 | 1,000 | 높음 후보 | 📝 |
| [국토부 노선별 차내 재차인원](https://www.data.go.kr/data/15142063/openapi.do) | 시간대별 평균 재차인원 | 1,000 | 낮음(이력으로 대체) | 📝 |
| [국토부 노선별 경유 정류장별 이용량](https://www.data.go.kr/data/15142057/openapi.do) | 정류장·시간대별 승하차 | 1,000 | 낮음 | 📝 |
| [국토부 버스노선별 경유정류장](https://www.data.go.kr/data/15142031/openapi.do) | 정류장 순서 | 1,000 | 낮음 | 📝 |
| [국토부 일반버스·도시철도 O/D](https://www.data.go.kr/data/15142069/openapi.do) | 읍면동 간 통행량. 15분 단위 항목 있음 | 1,000 | 대안 비교 후보 | 📝 |
| [도로공사 톨게이트간 통행시간](https://www.data.go.kr/data/15076787/openapi.do), [영업소간 소요시간](https://www.data.go.kr/data/15076785/openapi.do) | 과거 평균. 기간과 3103 구간 포함 여부 미확인 | 기관별 | 미확인 | 👀 |

국토부 교통카드 계열은 15142029~15142086에 30종이 있다(통행량, 환승, 평균통행시간, 정류장별 이용량 등).

## 공공데이터포털: 파일

| 데이터 | 포털 표기 | 쓸모 | 상태 |
|---|---|---|---|
| [도로공사 구간 통행시간](https://www.data.go.kr/data/15043743/fileData.do), [링크 통행시간](https://www.data.go.kr/data/15043742/fileData.do) | 2025년 6월 파일 | 소요시간 후보, 구간 미확인 | 👀 |
| [도로공사 콘존 교통 소통 15분](https://www.data.go.kr/data/15103514/fileData.do), [5분](https://www.data.go.kr/data/15103518/fileData.do) | 파일 행 수가 10, 8로 표기됨 | 미확인 | 👀 |
| [도로공사 노선별 방향별 일별 1시간 구간통행속도](https://www.data.go.kr/data/15043737/fileData.do) | 1시간 평균속도, 콘존 단위. 2024~2025 포함 미확인 | 도착 시각 보정 후보 | 👀 |
| [안산시 도로 실시간 통행 정보](https://www.data.go.kr/data/15144779/fileData.do) | 구간 단위 CSV, 이력 여부 미확인 | 낮음 | 👀 |
| [경기도 정류소별 승하차 집계](https://www.data.go.kr/data/15144886/fileData.do) | 2025-06-30, 노선 구분 없음 | 낮음 | 👀 |
| [경기도 버스 차량이력](https://www.data.go.kr/data/15124069/fileData.do) | 2023년 등록, 승차정원 항목 | 낮음 | 👀 |
| [경기교통공사 광역공공버스 수송실적](https://www.data.go.kr/data/15111293/fileData.do) | 연 단위 306행 | 낮음 | 👀 |

## 서울 열린데이터광장 ([data.seoul.go.kr](https://data.seoul.go.kr/dataList/datasetTotalList.do))

키 `SEOUL_DATA_KEY`. 이 사이트에서 텍스트를 추출하면 숨은 "서비스 종료" 문구가 섞이니 화면으로 확인한다.

| 데이터 | 기간·단위 | 쓸모 | 상태 |
|---|---|---|---|
| [버스노선별 정류장별 승하차](https://data.seoul.go.kr/dataList/OA-12912/S/1/datasetView.do) | 일별, 월 파일(약 141~146MB). 3103 없음 | 없음, 서울 버스 확장용 | 🔑 |
| [버스 시간대별 승하차](https://data.seoul.go.kr/dataList/OA-12913/S/1/datasetView.do) | 월 합계(약 15MB). 서울버스만 | 없음, 서울 버스 확장용 | 👀 |
| [수도권 생활이동(출도착 행정동별 수단)](https://data.seoul.go.kr/dataList/OA-22657/F/1/datasetView.do) | 하루 약 90MB. 성남은 구 단위. 재배포 제한 | 낮음 | 📦 2026-10-29 하루 |
| [지하철 혼잡도](https://data.seoul.go.kr/dataList/OA-12928/S/1/datasetView.do) | 30분 단위, 2026년 6월분까지 (검색 요약) | 지하철 확장용 | 👀 |
| [지하철 시간대별 승하차](https://data.seoul.go.kr/dataList/OA-12252/S/1/datasetView.do) | 매월 5일 전월분 (검색 요약) | 지하철 확장용 | 👀 |

## 그 밖의 사이트

| 사이트 | 내용 | 주의 |
|---|---|---|
| [경기버스정보](https://m.gbis.go.kr/search) | 최근 7일 정류장별 도착시각·빈자리. `data/past_arrival/3103/`에 2026-11-25~30 | 내부 주소는 공식 API가 아님. 상업적 이용·무단 배포 금지. 호출 전 사용자 확인 |
| [고속도로 공공데이터 포털](https://data.ex.co.kr) | 영업소간 통행시간, 구간속도 등(검색 요약) | 접속 시간 초과로 원문 미확인 |
| [경기도교통정보센터 상시속도](https://gits.gg.go.kr/gtdb/web/trafficDb/trafficSpeed/alwaysSpeed.do) | 주요도로 통행속도, 매일 갱신 표기. 기간·다운로드 방법 미확인 | 원시데이터 자료실 확인 필요 |
| [국가교통정보센터](https://www.its.go.kr) | 과거 소통 이력(검색 요약) | 인증서 오류로 접속 실패(2026-12-05) |
| [교통카드 빅데이터 시스템](https://www.stcis.go.kr/wps/openapi/devsvc/openApiDevList.do) | 교통카드 API 목록(검색 요약) | 원문 미확인 |
| 웹 검색: "버스 사라짐" 후기(12-13) | 광역버스 도착정보가 사라진 후기를 노선 고르기 근거로 쓸 수 있는지 검색 6회. 노선을 밝힌 2023-12 이후 사라짐 후기는 거의 없음. 나온 것: 경기버스 앱 리뷰(2025-12, 노선 미상), [gbus 3800번 민원](https://www.gbus.or.kr/lost-items-and-civil-complaints-consultation/report-traffic-inconvenience?tpf=board%2Fview&board_code=5&code=165377)(도착 예측 8분 → 30~40분 대기), [2026-01 서울 파업 차고지 대기](https://www.khan.co.kr/article/202601131910001)(파업 사건) | 노선별 근거로는 부족. 사라짐은 실측(도착 API)으로 잰다 |
| 경기도 도착 API, 서울 정류장(12-13) | 남대문세무서·명동성당·합정역·신사역·매헌시민의숲·양재역 stationId로 호출해 경기 노선 도착 정보가 옴(resultCode 0) | F025 3단계 확인 |
| [경기버스운송사업조합 교통불편신고](https://gbus.or.kr/lost-items-and-civil-complaints-consultation/report-traffic-inconvenience) | 노선 번호가 적힌 공개 민원 게시판(업체 답변 포함). 도착정보·차고지 대기·무정차 민원을 노선별로 셀 수 있을 것으로 보임 | 게시판 수집은 사용자 승인 뒤. 이용 조건·robots 미확인 |

## 서빙용 당일 날씨 후보 (F011, 2026-12-13 조사, 호출 전)
학습은 ASOS 수원(119) 시간자료의 강수·기온·적설을 쓴다. 공공데이터포털 ASOS는 전일(D-1)까지만 줘서 서빙 당일 시각이 비고, 12-11 서빙 날씨 결측 행 1,548·12-13 52행 전부가 이 때문이다.

| 후보 | 출처 | 주기·지연 | 학습과 같은가 | 한도 | 신청 | 판단 |
|---|---|---|---|---|---|---|
| ASOS 시간자료(공공데이터포털 15057210) | 기상청 | 시간, **전일까지** | 같음 | 10,000 | 됨(사용 중) | 당일 불가(지금 결측 원인) |
| **ASOS 시간자료 API허브** `kma_sfctm2.php`(stn 119) | 기상청 API허브 apihub.kma.go.kr | 시간, 실시간(지연 미확인) | **같은 관측소·같은 값** | 미확인 | API허브 회원가입·키 따로(사용자) | 1순위: 학습과 같은 값이라 차이 없음 |
| 초단기실황 `getUltraSrtNcst`(공공데이터포털 15084084) | 기상청 | 매 정시 발표(AWS 10분 자료를 격자로), 공개 지연 미확인 | 다름: 격자(5km) 값, 적설 없음(PTY 눈 여부만) | 10,000 | 활용신청 필요(사용자, 기존 키 사용) | 2순위: 기온·강수는 비슷, 적설은 대체 필요 |
| AWS 매분자료(공공데이터포털 15057084) | 기상청 방재관측 | 분 | 다름: 다른 지점(성남 등) | 미확인 | 활용신청 필요 | 3순위 |
| Open-Meteo 등 모델 값 | 해외 | 시간 | 다름: 관측이 아닌 모델 | 키 없음 | 없음 | 버림(관측 아님) |

출처: [ASOS 시간자료](https://www.data.go.kr/data/15057210/openapi.do), [ASOS 일자료(D-1 명시)](https://www.data.go.kr/data/15059093/openapi.do), [단기예보 조회서비스](https://www.data.go.kr/data/15084084/openapi.do), [AWS 관측](https://www.data.go.kr/data/15057084/openapi.do), [동네예보 활용안내](https://data.kma.go.kr/community/nuriLovePopup.do), API허브 `kma_sfctm2` 형식은 비공식 문서(kma-mcp.readthedocs.io)로만 확인.
다음: 사용자 신청(API허브 키 또는 단기예보 활용신청) 뒤 같은 시각 학습 ASOS와 기온·강수 차를 잰다(F011 2단계).

## 경기도 도착 API 예측 시간 정확도 (2026-12-16, troubleshooting #144)
- 화랑공원남편(206000544) 3103 `predictTimeSec1·2`를 실제 도착(위치 API)과 대조, 12-14~16 16~22시 1,754관측: MAE 10.3분, 중앙 −6.3분(이르게 예측). 15분 미만은 MAE 2.5로 쓸 만하고, 그 이상은 자체 ETA 표·최근 실시간 소요보다 나쁨. 기점 대기 차량 예측은 18관측만 있음(MAE 8.3). 근거 `docs/findings.md` 같은 날.
- 사례 조사(웹, 12-16): 기점(layover) 대기 차량은 고정 체류 대신 다음 운행의 시간표 출발에 묶어 예측하는 것이 권장됨(오픈소스 transitopia 이슈). 정류장 도착 예측은 과거 운행 기록 기반(카카오맵 버스 예상시간표), 기점 출발 간격으로 실제 배차를 구하는 방식(국내 논문). 3103은 시간표 출발 편차가 작아(1~10월 중앙 0.4분) 같은 방향이 맞지만 12월 시간표가 바뀌어 옛 시간표는 틀림.

## 관련 문서

- 쓸모 판단 근거와 분석 결론: `docs/findings.md`
- 겪은 오류: `docs/troubleshooting.md`
- API 값의 주의점: `CLAUDE.md`

### 기상청 API허브 지상관측 시간자료 확인 (2026-12-13, F011)
- 키: `.env` `KMA_APIHUB_KEY`(사용자 발급). `kma_sfctm2`(한 시각) 정상. `kma_sfctm3`(기간)은 처음 403 "활용신청이 필요한 API" → 사용자가 기간·일자료·일자료 기간 신청 뒤 정상.
- 기간 조회는 한 달·7일 범위에서 504·시간 초과, 하루 범위는 0.2초. 하루씩 동시 4개·시간 초과 10초로 16일 35초.
- 응답: EUC-KR 고정폭 텍스트, 결측 -9.0·-99.0(실제 -9.0℃와 구별 안 됨). 학습 ASOS(data.go.kr)와 960시간 기온·강수·적설 같음(findings).
- 한도: 미확인.
- 12-15 Cloud Run(us-central1)에서 `kma_sfctm3` tm1~tm2 두 시각 첫 실행(결정 0033): 시간 초과(10초) 2번 뒤 3번째 200·0.92초. 22:34 KST 호출에 22:00 관측 있음. 보관 버킷 `pubsub/bus-raw/2026-12-15/13_34_55Z_*.jsonl`에 `api=kma_asos` 줄 확인. 해외 지역에서 첫 연결이 느린 원인은 미확인.
