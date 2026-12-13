# 0029. 폰에서 보기는 Tailscale 사설망으로 연다
- **상태**: 승인 (2026-12-13, 사용자 "B Tailscale")
- **결정자**: 사용자
- **관계**: F016. 서빙 API(F015)는 그대로 127.0.0.1:8080. 서빙의 Cloud Run 이전(F024)과는 별개.

## 배경
- 서빙 VM은 외부 IP가 없고 API는 VM 안에서만 열려 있다(F015 3단계). 정류장에서 폰으로 보려면 들어올 길이 하나 필요하다.

## 결정
1. 서빙 VM에 Tailscale을 설치하고(공식 apt 저장소), 사용자 계정 tailnet에 `transportacle-serving`으로 붙인다. 로그인은 사용자가 한다.
2. `tailscale serve`로 127.0.0.1:8080을 tailnet 안에만 HTTPS로 내보낸다. 공개 인터넷(Funnel)은 쓰지 않는다.
3. 폰은 Tailscale 앱으로 같은 tailnet에 붙어 `https://transportacle-serving.<tailnet>.ts.net/`을 연다. 화면은 `models/serving_page.html`(15초마다 `/state`).

## 이유
| 안 | 장점 | 단점 |
|---|---|---|
| A Cloud Run + IAP(구글 로그인) | GCP 표준, F024와 이어짐 | VPC 접근 설정, 작업량 |
| **B Tailscale(채택)** | 가장 간단·무료, 공개 주소 없음, VM은 계속 외부 비공개 | GCP 밖 도구, 폰에 앱 필요 |

## 남은 위험
- Tailscale 계정·키 만료(기본 180일)로 접속이 끊길 수 있다. 서버는 키 만료 끄기 여부를 사용자가 관리 화면에서 정한다.
- 폰에서 Tailscale이 꺼져 있으면 안 열린다(화면에 "서버 응답 없음"이 아니라 접속 실패로 보인다).

## 이후 (12-13)
- Serve(HTTPS 인증서)는 사용자가 tailnet 설정에서 켬. 서버 이름이 공개 인증서 기록(CT)에 남는다. Funnel은 끔(공개하면 로그인 없는 API가 누구에게나 열림).
