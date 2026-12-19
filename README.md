# 카페 사장 키우기

골목 카페 사장에서 브랜드 카페·프랜차이즈 본점까지 키우는 방치형 카페 경영 시뮬레이션 게임.
알바 면접·근무표·인건비·재고·키오스크·리뷰 답글까지 직접 챙기며 매장을 굴린다.

- 웹(라이브): https://mkkplus1-star.github.io/cafe-owner-game/
- 원스토어 Web 상품 실행 페이지: https://mkkplus1-star.github.io/cafe-owner-game/onestore/
- 개인정보처리방침: https://mkkplus1-star.github.io/cafe-owner-game/privacy.html

## 구조

| 경로 | 내용 |
| --- | --- |
| `src/game-raw.html` | 사용자가 제미나이로 만든 원본 HTML (가공 없이 보관) |
| `build_web.py` | 원본 → `index.html` 웹판 생성 (GA4·광고 자리·PWA 배선 주입) |
| `index.html` | GitHub Pages 배포본 (`build_web.py` 산출물, 커밋 대상) |
| `manifest.webmanifest` · `sw.js` · `privacy.html` · `icons/` | PWA · 스토어 등록 자산 |
| `make_icons.py` | 아이콘 재생성 (PIL, 코드로 그림) |
| `check_live.py` | 라이브 URL 브라우저 검증(첫 방문·플레이·저장·광고 자리·GA4·콘솔 에러) |
| `check_links.py` | 루트 허브·기존 웹도구 7곳의 《카페 사장 키우기》 카드/푸터 링크 라이브 검증 |
| `evidence/` | 라이브 검증 스크린샷 · 결과 JSON |
| `onestore/` | 원스토어 Web 상품 실행 페이지 빌드 (`build.py` 산출물 · `one-bridge.js` · `check_build.py`) |
| `onestore-assets/` | 원스토어 판매 자산(아이콘·그래픽·스크린샷 5장·판매 문구) |
| `src/game-raw-en.html` | 영문판 원본(사용자가 제미나이로 만든 `Coffee Shop Tycoon: US Edition` HTML 그대로) |
| `en/build_en.py` | 영문판 원본 → `en/index.html` 생성(영문 메타·`/en/` canonical·hreflang·Playgama 무동작 훅) |
| `en/index.html` | 영문판 배포본 → https://mkkplus1-star.github.io/cafe-owner-game/en/ |
| `en/verify_en.py` | 영문판 라이브 검증(데스크톱 1440×900 · 모바일 390×844) |

## 광고 자리 (애드센스 배너 + 보상형)

- `AD_CONFIG` — `index.html` 의 `광고 자리` 블록
  - `adsenseClient: ''` → 애드센스 승인 후 `'ca-pub-1789929172356675'` 입력
  - `adsenseSlots: { top: '', bottom: '' }` → 광고 단위(슬롯) ID 입력
  - `h5Rewarded: true` → AdSense H5 보상형(`adBreak`) 훅 사용
  - `onestore.placements` → 원스토어 지면 ID 자리. 웹 빌드는 빈 값이고, 원스토어 빌드는 `one-bridge.js` 의 `PLACEMENTS`(2026-12-17 발급분)가 우선 채운다.
- **배너**: `#ad-top`(HUD 위)·`#ad-bottom`(운영 탭 아래) 56px 자리. 값이 비어 있으면 `웹 · 광고 자리(승인 전)` 플레이스홀더, 채우면 `adsbygoogle.js` + `<ins class="adsbygoogle">` 동적 로드.
- **보상형**: 게임 본문은 `window.AdBridge.showRewarded(placement)` 를 호출한다.
  - `offline_double`(자리를 비운 사이 2배 정산) · `hire_refresh`(면접 후보 새로고침) · `rush_boost`(러시 아워 부스트 30분)
  - 일일 제한(`AD_LIMITS`: 1/5/3회)은 게임 본문이 그대로 관리한다.
  - 승인 전(웹)에는 광고를 부르지 않고 즉시 지급(true) → 플레이가 막히지 않는다.
  - 승인 후에는 `adBreak({type:'reward'})` → 없으면 8초 데모 시청 뒤 지급.
  - 원스토어 빌드에서는 H5 SDK `showRewardedAsync` 결과 `status === 'rewarded'` 일 때만 지급한다(SSV 폴링 없음).
- **전면(원스토어 전용)**: 게임 내 7일마다 일일 정산 팝업이 닫힌 뒤 1회 · **게임 시작 후 5분 보호**(세션 시작 300초 전 미노출) · 300초 쿨다운 · 하루(기기 로컬=KST) **2회** 상한 · 리워드 시청 5분 내 겹침 방지. 저장 키 `cafeOwnerInt.v3`.
- **일시정지**: 수동 ⏸ 외에 ① 공석 예고·공석(임시 휴업)·무단 결근 팝업, ② 오늘 공석 구간이 있을 때 알바 탭 진입, ③ 시간표 편집(알바·사장 상주) 열기 시 **자동 일시정지**. 같은 `paused` 상태를 써서 HUD `일시정지 중` 배지·▶ 재개 버튼과 연동되고, ▶ 재개 또는 1×/2×/4× 배속 버튼을 누르면 그 배속으로 재개된다.
- **당일 시간표**: 요일 칩 기본 선택 = 오늘(오늘 칩 • 표시·안내 문구) · 오늘 요일 편집은 지금 즉시 반영(지난 시간·근무·급여 기록은 그대로). 출결이 없거나 지각이었으면 출근으로 보정, 무단 결근은 유지.
- **하단 다른 게임 링크**: `<details class="cross-promo-fold"><summary>🎮 다른 게임 보기 (5종)</summary>…` 1줄 접기(약 38px, 펼치면 컴팩트 칩).
- **GA4 이벤트**: `page_view`(config 자동), `game_start`, `ad_reward_click`(`ad_status: pending|live`), `ad_impression`, `ad_reward_granted`.
- 게임 로직·문항·밸런스는 광고 코드와 분리되어 있다(광고를 모두 꺼도 게임은 그대로 동작).

## 빌드·검증

```bash
python3 build_web.py           # src/game-raw.html → index.html
python3 en/build_en.py         # src/game-raw-en.html → en/index.html (영문판)
python3 en/verify_en.py        # 영문판 라이브 검증 + en/evidence/ 스크린샷
python3 make_icons.py          # icons/ · onestore-assets/ 아이콘
python3 check_live.py          # 라이브 URL 검증 + evidence/ 스크린샷
python3 check_links.py         # 허브·웹도구 7곳 연계 링크 라이브 검증
cd onestore && python3 build.py   # index.html(웹판) → onestore/index.html
python3 onestore/check_build.py   # 원스토어 빌드 라이브 검증
```

## 배포

- GitHub Pages: `main` 브랜치 루트(`/`) 배포. `/onestore/` 는 같은 저장소 하위 경로.
- 영문판 `/en/` 은 같은 저장소 하위 폴더. 한국판 하단에 `English` 링크, 양쪽 head 에 `hreflang`(ko·en·x-default)이 걸려 있다. 서비스 워커는 화면을 주소별로 캐시하므로 영문판 방문이 한국판 오프라인 화면을 덮어쓰지 않는다.
- GA4 `G-NTSP6HP2P4` 로 방문·이벤트 집계.
- 원스토어 Web 상품 등록 완료 — PID `0001015153` · Web AID `OH01015153` · **판매중**(2026-12-16). 인앱 광고 지면(전면·리워드)은 발급 처리중이며, 발급 전에는 광고 없이 플레이한다. 자세한 기록은 `onestore/REGISTRATION.md`.
