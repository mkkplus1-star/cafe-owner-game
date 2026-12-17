# Coffee Shop Tycoon: US Edition — 영문판 (`/en/`)

라이브: https://mkkplus1-star.github.io/cafe-owner-game/en/

- 원본: `../src/game-raw-en.html` (사용자가 제미나이로 만든 영문 HTML 그대로 — 게임 로직·밸런스·문구는 손대지 않는다)
- 생성: `python3 build_en.py` → `index.html` (매번 원본에서 새로 만든다, 여러 번 돌려도 같은 결과)
- 검증: `python3 verify_en.py [URL] [출력폴더]` — 데스크톱 1440×900 · 모바일 390×844

## build_en.py 가 바꾸는 것 (게임 본문 무관)

1. canonical · `og:url` · `og:image` · JSON-LD 를 `/en/` 주소로, `hreflang`(en·ko·x-default) + twitter 카드
2. PWA 아이콘 `../icons/`, 서비스워커 `../sw.js`, `manifest.webmanifest`(영문, `en/`)
3. Playgama Ads 무동작 어댑터(`playgama-ads.js`) 연결 — `CLID` 가 빈 값이면 스크립트조차 내려받지 않는다
4. 하단에 한국어판(`../`) 링크

## 광고·추적

- GA4 `G-NTSP6HP2P4` (page_view · game_start · ad_reward_click · ad_impression · ad_reward_granted)
- 애드센스 대기 슬롯 `ca-pub-1789929172356675` — `AD_CONFIG.adsenseClient` 는 승인 전까지 빈 값(플레이스홀더)
- 세이브 키는 한국판과 분리: `cafeSajangSaveV1_en` · `cafeOwnerInt.v1_en`
- Playgama CLID 발급 후 `playgama-ads.js` 의 `CLID`(`p_...`)·`GAME_ID`(`cafe-owner-en`)만 채우면 배너·보상형이 자동으로 Playgama 로 넘어간다 (`../../../handoffs/🎮-웹게임-playgama-수익-채널-검토/prepared/APPLY.md`)

**`/onestore/` 빌드는 건드리지 않는다.**
