# MS 스토어 등록 — 진행 상태 (카페 사장 키우기)

## 2026-12-24 13:4x — **알바 캐릭터 20명 정합 점검 (Submission 5 게시 완료 확인 · MS 목록은 변경 불필요)**

- 파트너 센터(`9PBR1JZN579G`) 개요: `Congrats! Your product is now updated.` · Store presence **Submission 5 (Last modified 12/24/2026)** → 4배속 갱신(Submission 5)이 **인증 통과·게시 완료** 상태. 편집 잠금 없음.
- 게시된 Store 목록(ko-KR) 전체(displaycatalog `ProductDescription` 1,823자·짧은 설명 123자) 확인 결과 **알바 캐릭터 수 표기는 원래 없음**(`28명`/`20명` 0건, `최대 6명`만 기재) → 고칠 문구 없음, 새 제출(Submission 6) 미진행.
- 웹·원스토어·itch 문구만 `알바 20명`으로 정정(아래 커밋 참조).


## 2026-12-18 14:53 — **Store 목록 갱신 인증 제출 완료 (`인증 중`, Submission 3)**

- 게시본 v1.0.1.0(Submission 2, 12/16) 확인 → 업데이트 시작 → Submission 3 초안(`1152921505702755000`). 패키지는 변경 없음(`cafe-owner-1.0.1.0.msixbundle` Validated·Unchanged).
- Store 목록(ko-KR): `listing/listing-copy-ko.md` 새 문구 입력 — 짧은 설명·설명(1,814자)·제품 기능 15개·'이 버전의 새로운 기능'.
- 스크린샷: 기존 3장 삭제 → 새 5장 업로드(업로드 완료 순서: 01-operating, 02-staff, 04-revenue, 03-schedule, 05-real). 업로드 1장당 30초~수분 소요, 완료 전 저장 시 유실 주의.
- 인증 제출 → **'인증에서 업데이트'** (Submission 3, 12/18/2026).
- 증빙: `evidence/cafe-in-certification-submission3-2026-12-18-1453.png`

최종 갱신 2026-12-16 17:24 (KST) · 담당: 핸드오프 `🪟-카페-사장-키우기-ms-스토어-v1-0-1-0-업데이트-제출`

## 2026-12-17 09:5x — **스크린샷 5장 재제작(최신 UI) · Store 목록 문구 갱신 · 파트너 센터는 여전히 차단**

- **스크린샷 새로 제작**: `listing/screenshots/` 의 3장(옛 UI 1920×1080, 검은 여백에 448px 폰 컬럼만 있던 구성)을 최신 UI로 만든 **5장**으로 교체 준비.
  - 생성 스크립트 `make-store-screenshots.py` — 원스토어용 720×1280 플레이 화면(라이브 `/onestore/` 빌드, 최신 UI)을 폰 목업으로 얹고, 왼쪽에 제목·설명을 같은 다크 브라운/앰버 톤으로 배치한 1920×1080 합성 이미지.
  - `01-operating`(2배속·점심 피크) · `02-staff`(알바 관리·시간대별 근무 인원·인건비) · `03-schedule`(월~일 요일별 시간표 편집) · `04-revenue`(시간대별 매출·평일/주말 영업시간) · `05-real`(무단 결근 팝업 — 실제 카페에서 겪는 상황)
  - 기존 3장(`01-main-operating`·`02-staff`·`03-management`)은 파일을 지우지 않고 그대로 둠 — 콘솔에는 새 5장만 올리면 된다.
- **Store 목록 문구 갱신** (`listing/listing-copy-ko.md`): 짧은 설명·설명 도입부·제품 기능 첫 줄에 '실제 카페 운영에서 겪는 무단결근·피크 공석·인건비를 그대로 담아 창업 준비에 도움이 된다'는 취지를 넣었다. 짧은 설명은 120자(한도 270자).
- **파트너 센터 로그인 재확인(2026-12-17 09:5x) — 여전히 불가**: `partner.microsoft.com/.../products/9PBR1JZN579G/overview` → `partner.microsoft.com/en-us/aad?action=signin…` → `login.microsoftonline.com/.../authorize` 로 넘어간 뒤 페이지가 응답하지 않는다(2회 시도 모두 동일, 30초 타임아웃). 12-16 17:24 기록과 같은 상태.
- 게시 상태는 공개 API로 확인 — `storeedgefd…products/9PBR1JZN579G` → `LastUpdateDateUtc 2026-12-16T08:35:03Z`, ShortDescription 은 **아직 옛 문구**('알바 면접·근무표·인건비…'). 즉 스토어 화면은 v1.0.1.0 그대로이고, 목록 문구·스크린샷 갱신은 파트너 센터 접근이 풀린 뒤 새 제출에서 반영해야 한다.

## 2026-12-17 08:5x — **v1.0.1.0 스토어 카탈로그 게시 확인** (파트너 센터 접근은 차단)

- 공개 스토어 API로 확인한 사실
  - `https://displaycatalog.mp.microsoft.com/v7.0/products/9PBR1JZN579G` → `Packages[0].Version = 281474976776192` = **1.0.1.0**, `LastModifiedDate 2026-12-16T08:35:03Z`(KST 17:35) · `RevisionId 2026-12-16T08:35:24Z`. v1.0.1.0 제출(12-16 17:24) 11분 뒤 갱신 → **인증 통과·게시 완료로 판단**.
  - `storeedgefd.dsx.mp.microsoft.com/v9.0/products/9PBR1JZN579G` → `LastUpdateDateUtc 2026-12-16T08:35:03Z`, `ReleaseDateUtc 2026-12-16T05:06:11Z`(v1.0.0.0), 크기 2,131,811B, PackageFamilyName `2B186A2E.66666D644D70_57z7g6jybjnza`.
- 스토어 노출 문구는 **아직 옛 버전**(ShortDescription에 '알바 면접·근무표·인건비·재고·키오스크·리뷰 답글'). 설명 문구 갱신은 파트너 센터에서 새 제출이 필요하다.
- **파트너 센터 접속 실패**: `partner.microsoft.com/en-us/dashboard/products/9PBR1JZN579G/*` 로그인 흐름이 MSA federation(`login.live.com`)에서 멈추거나(페이지 무응답), 마케팅 사이트 로그인은 `AADSTS500200`(개인 MSA 미지원)로 떨어졌다. 브라우저 세션을 새로 열어 재시도해도 같다 — 사용 설명서(이 문서) 다른 부분과 달리 **지금은 내가 들어갈 수 없는 상태**다.
- 대비: Store 목록 입력값을 최신 기능으로 갱신해 둠 — `ms-store/listing/listing-copy-ko.md`(짧은 설명·설명·제품 기능·이 버전의 새로운 기능 모두 교체). 파트너 센터에 들어가면 그대로 붙여넣고 `업데이트 시작` → Store 목록 수정 → `인증을 위해 제출` 하면 된다(게시 중인 1.0.1.0은 인증 통과 전까지 그대로 노출).

## 2026-12-16 17:18~17:24 — **v1.0.1.0 업데이트 인증 제출 완료 (`인증 중`)**

- 배경: v1.0.0.0이 심사 통과·게시됨(Store 현재 상태: `Your product is currently available in the Microsoft Store…`, Submission 1). 12-16 오후 웹/원스토어 반영 최신본(근로자의 날·주휴 개근 요건·상시 5인 이상 가산수당·최저임금 10,320원)을 MS 스토어 패키지에도 반영.
- 라이브 확인: `https://mkkplus1-star.github.io/cafe-owner-game/index.html` sha256 `c1146a8b…f6f6ec09` = `work/cafe-owner-game/index.html`와 동일(최신본 배포 확인). `sw.js` 캐시 `cafe-owner-pwa-v2`.
- **패키지 생성**: `make-msix.sh 1.0.1.0` → `package/cafe-owner-msix-20261216-1718.zip` (4,295,851 bytes) → `package/unzipped-1.0.1.0/`에서 `카페 사장 키우기.msixbundle`을 `package/cafe-owner-1.0.1.0.msixbundle`로 사본 저장.
  - **파일**: `package/cafe-owner-1.0.1.0.msixbundle` · **2,116,726 bytes** · sha256 `2c4ff4dcdf643e3c2599d8f90eacbb18963435490e77e932817e0170773bf06e`
  - Identity `2B186A2E.66666D644D70` · Publisher `CN=E4EC6A71-77C8-4C39-8E00-42D59B4F5724` · **Version 1.0.1.0** · neutral · Windows.Desktop 10.0.19041.0 · KO
  - 내용물은 PWABuilder PWA 래퍼(Edge 호스팅, `--app-fallback-url=https://mkkplus1-star.github.io/cafe-owner-game/ --display-mode=standalone --windows-store-app`) — 1.0.0.0과 동일하고 버전만 1.0.1.0으로 올라감(번들 매니페스트·AppxManifest 모두 1.0.1.0 확인). 실제 게임 HTML은 라이브 URL에서 로드(패키지 내 index.html 없음).
- **Partner Center 업데이트 제출 (Submission 2 내부 ID `1152921505702730034`)**
  - `업데이트 시작` → 새 초안(Submission 2) 생성, 제출 페이지 `…/submissions/1152921505702730034/`
  - 패키지 페이지: `cafe-owner-1.0.1.0.msixbundle` 업로드 → `Validating…` → **Validated** · Windows 10/11 Desktop 체크(Windows.Desktop 10.0.19041.0, neutral) · 경고 `runFullTrust` 제한 기능(1.0.0.0과 동일, 차단 아님)
  - `Save`로 교체 확정 → 패키지 목록에서 1.0.0.0 제거되고 **`cafe-owner-1.0.1.0.msixbundle` v1.0.1.0만 Validated로 남음**
  - 개요 초안: 가격 책정 및 가용성(변경 안 됨) · 속성(변경 안 됨) · 연령별 등급(완료) · 패키지(Validated 업데이트됨) · Store 목록(변경 안 됨) · 제출 옵션(변경 안 됨 — 자동 게시 라디오 체크 + runFullTrust 사유 그대로 유지 확인) · Xbox 크리에이터스 프로그램(시작하지 않음)
  - **`인증을 위해 제출` 실행 → 제품 상태 `초안` → `인증 중`** (`제품 업데이트: 인증 중`, Submission 2: 마지막으로 수정한 날짜 2026.12.16., Publishing Status 2/4 — 제출 완료 → **사전 처리 중** → 인증 → 게시 중). `제품이 인증을 통과하자마자 게시가 시작됩니다.`
- 증빙 (`ms-store/evidence/`)
  - `cafe-v1.0.1.0-in-certification-2026-12-16-1722.png` — 인증 중(제출 직후 개요)
  - `cafe-update-draft-complete-2026-12-16-1722.png` — 제출 직전 초안(패키지 1.0.1.0 Validated)
  - `cafe-package-1.0.1.0-validating-2026-12-16-1720.png` — 업로드·검증 중(Validating…)
  - `cafe-package-1.0.1.0-validated-2026-12-16-1720.png` — 업로드 직후 Validated + 저장 전(1.0.1.0이 1순위, 1.0.0.0 제거 예정)
  - `cafe-package-1.0.1.0-only-2026-12-16-1721.png` — 저장 후 패키지 목록(1.0.1.0만 남음, Windows 10/11 Desktop 체크)
  - `cafe-v1.0.1.0-submission-options-2026-12-16-1723.png` — 제출 옵션(자동 게시 체크 + runFullTrust 사유 유지)
  - `cafe-before-update-overview-2026-12-16-1718.png` — 작업 전 개요(Submission 1 게시 중 상태)

## 2026-12-16 13:15~13:36 — **v1.0.0.0 인증 제출 완료 (`인증 중` → 게시됨)**

- 파트너 센터(`partner.microsoft.com`) 기존 로그인 세션으로 진행. 이름 `카페 사장 키우기` 사용 가능 확인 → **신상품 예약** → 제품 생성.
  - Store ID `9PBR1JZN579G` · Submission 1 내부 ID `1152921505702727683` · 제품 링크 https://apps.microsoft.com/detail/9PBR1JZN579G
- **패키지**: `package/cafe-owner-1.0.0.0.msixbundle` (2,116,722 bytes, sha256 `4d205fb2…6f416d2b`)
  - Identity `2B186A2E.66666D644D70` · Publisher `CN=E4EC6A71-77C8-4C39-8E00-42D59B4F5724` · **Version 1.0.0.0** · neutral · Windows.Desktop 10.0.19041.0 · KO
  - 업로드 후 상태 **Validated** · Windows 10/11 Desktop 체크됨 · 경고: `runFullTrust` 제한 기능(차단 아님, PWABuilder 고정 사항)
- **제출 섹션 전부 `완료`**
  - 가격 책정 및 가용성: 무료(0 USD 기준, 전 시장 240개 지역/국가) · 즉시 출시
  - 속성: 게임 / 장르 시뮬레이션 / 개인 정보 사용 "예" / 개인정보처리방침·웹사이트 URL / 싱글 플레이어 PC 체크
  - 연령별 등급: IARC 설문 완료(아래) — **현재 등급 ID `ddaa9009-258e-8999-83e0-3fdb36fe9227`**
  - 패키지: 위 msixbundle Validated
  - Store 목록(ko-KR): 아래 값 — 스크린샷 3장(1920×1080) + 300×300 타일 아이콘
  - 제출 옵션: 인증 통과 후 자동 게시 + **제한된 기능(runFullTrust) 사유 297자**
  - 추가적인 테스트 정보: 테스터용 안내 367자 입력
  - Xbox 크리에이터스 프로그램: 시작하지 않음(데스크톱 전용이라 제출 무관)
- **`인증을 위해 제출` 실행 → 제품 상태 `초안` → `인증 중`** (Publishing Status 2/4: 제출 완료 → **사전 처리 중** → 인증 → 게시 중)
  - 게시 시점: **제품이 인증을 통과하자마자 게시**(자동). 통상 몇 시간, 최대 영업일 3일.
- 증빙 (`ms-store/evidence/`)
  - `cafe-in-certification-2026-12-16-1335.png` — 인증 중
  - `cafe-draft-complete-2026-12-16-1335.png` — 제출 직전 초안(모든 섹션 완료)
  - `cafe-identity-2026-12-16-1315.png` — 제품 ID 페이지
  - `cafe-reserve-name-2026-12-16-1315.png` — 이름 예약 대화상자
  - `cafe-iarc-ratings-2026-12-16-1336.png` — 연령별 등급 결과(상단: ESRB·GRAC 등)
  - `cafe-agerating-preview-2026-12-16-1322.png` — 등급 미리 보기(하단: IARC·PEGI·Microsoft 등)
  - `cafe-package-validating-2026-12-16-1323.png` — 패키지 업로드·검증 화면

### IARC 설문 답변 (사실 기준 — 게임 본문 확인)
- 폭력/피·유혈: 아니요 · 공포감: 아니요 · 선정성: 아니요 · 도박: 아니요 · 비속한 표현: 아니요
- **규제 약물: 예** — `주류`: 언급(드물게), `담배`: 언급(드물게)
  - 근거: 게임 내 돌발 이벤트 두 곳에 문구가 실제로 있음 — 「카페 앞 흡연자 갈등」(담배를 피우는 손님·흡연 구역 설치 선택지), 「술주정꾼 소란」(술에 취한 손님이 고성·시비, 경찰 신고 선택지). 플레이어가 흡연·음주하는 묘사나 사용·미화 묘사는 없어 '언급'만 선택.
  - ※ 핸드오프 초안은 '약물 없음 → 전체이용가'를 예상했으나, IARC 질문은 '언급'도 포함하므로 사실대로 '예'로 답했다. 그 결과 한국 등급이 15세 이상(약물)이 됐다(기존 《프로신고러 키우기》와 같은 등급).
- 거친 유머·디지털 구매·사용자 상호작용·위치 공유·나치 상징·반국가·테러·범죄 묘사: 모두 아니요
- **결과 등급**: **GRAC 15세 이상 (약물)** · ESRB **E (전체이용가, 음주 및 흡연 관련)** · IARC **3+** · PEGI **3** · Microsoft **3세 이상** · USK 전체이용가 · ACB G · CCC TE · DJCTQ L · GAMR 12 · DGSC PG15(흡연 및 음주) · IGRS 13+
- **IARC Global Rating ID(현재 등급 ID): `ddaa9009-258e-8999-83e0-3fdb36fe9227`** (IARC 버전 10.4, 등급 유형 IARC 등급)
  - 게시 후 IARC Live Rating Notice 메일이 도착하면 같은 ID인지 확인하고, 원스토어 Web 상품 등록 시 연령등급 연동에 쓴다.

### 입력값 요약
- 제품 이름 `카페 사장 키우기` / 간단한 제목 `카페 사장 키우기` / 개발자 `이정재` / 저작권 `© 2026 이정재`
- 짧은 설명(96자) `골목 카페 사장에서 브랜드 카페·프랜차이즈 본점까지 키우는 방치형 카페 경영 시뮬레이션. 알바 면접·근무표·인건비·재고·키오스크·리뷰 답글까지 직접 챙기며 매장을 굴리세요.`
- 설명 1,104자(5문단 + 기능 9줄) / 이 버전의 새로운 기능 `첫 버전 출시` / 제품 기능 10개
- 키워드 `방치형 시뮬레이션`, `카페 경영` (2개 — AI 추천 목록에 '카페 경영' 단독이 없어 Enter 입력으로 확정)
- 웹사이트 `https://mkkplus1-star.github.io/cafe-owner-game/`
- 개인정보처리방침 `https://mkkplus1-star.github.io/cafe-owner-game/privacy.html`
- 지원 연락처 `mkkplus1@gmail.com` / 전체 문구: `ms-store/listing/listing-copy-ko.md`
- 스크린샷 3장(1920×1080): `listing/screenshots/01-main-operating-1920x1080.png`(운영 탭, 14:03 손님 응대·좌석 11/12석) · `02-staff-1920x1080.png`(알바 관리) · `03-management-1920x1080.png`(경영 현황)
- 로고: `listing/app-icon-300x300.png` (300×300, icons/icon-512.png 리사이즈) · `listing/package-logo-1024.png`

### 이번에 확인한 파트너 센터 UI 사실 (다음 등록 때 참고)
- 신상품 → `MSIX 또는 PWA 게임` → 이름 입력 → `사용 가능 확인` → `제품 이름 예약`. 예약 후 제품 개요로 자동 이동(수십 초 소요, 기다리면 `/products/<StoreID>/overview`로 넘어감).
- **Parser**: 속성 페이지에서 개인 정보 사용을 "예"로 골라야 개인정보처리방침 URL 입력란이 나타난다.
- **연령별 등급**: 앱 유형 '게임' 선택 → 14개 질문 → `등급 미리 보기` → 약관 체크박스 → `저장`. 미리 보기 화면에서는 하단 버튼 이름이 `저장`. 등급 ID는 저장 후 요약 페이지의 '추가 데이터'에 표시된다.
- **패키지 검증에 약 1분** 걸렸다(Validating…). Device family는 검증 후 Windows 10/11 Desktop 자동 체크.
- **저장 후 화면이 제출 개요/제품 개요로 자동 이동**하며 섹션 카드에 '진행 중' 스피너가 10~40초 돈다. 완료돼야 다음 섹션 `완료`로 바뀐다.
- Store 목록: 설명 입력란은 넉넉함(10,000자). 스크린샷은 이전처럼 **1장 올리고 저장 → 재진입 → 다음 장** 순서로 넣어 3장 확보(순서: 01-operating, 02-staff, 03-management).
- 키워드 콤보박스: 입력 후 Enter — 정확히 같은 AI 추천어가 있으면 목록에서 골라야 하고, 추천에 없으면 Enter로 임의 키워드가 추가된다.
- **제출 옵션의 제한된 기능(runFullTrust) 사유 입력란은 페이지가 다 불린 뒤에 나타난다**(처음 스냅샷엔 없었음). 비어 있으면 섹션이 완료되지 않는다.
- 제출 후 연령 등급 요약 페이지의 `현재 등급 ID`가 '보류 중'이 아니라 UUID로 바뀌어 발급된다(이번: `ddaa9009-…e9227`).

## 남은 일
0. **v1.0.1.0(Submission 2) 인증 통과 확인** → 자동 게시 → 스토어 공개 페이지에서 버전/업데이트 확인 (통상 몇 시간, 최대 영업일 3일)
1. (완료) v1.0.0.0 심사 통과 → 자동 게시 → 스토어 공개 페이지(`https://apps.microsoft.com/detail/9PBR1JZN579G`) 게시 확인
2. IARC Live Rating Notice 메일 수신 확인 → Global Rating ID `ddaa9009-258e-8999-83e0-3fdb36fe9227`와 대조
3. 게임물관리위원회 자체등급분류 게임물 조회(`MSFT-SG…`) — 출시 후 1~2일 뒤 반영 확인(원스토어 등록 시 필요할 수 있음)
4. 원스토어 등록 여부는 이 핸드오프 범위 밖 — 필요하면 별도 작업
5. 반려 시 사유 확인 → 해당 섹션 수정 → 재제출

## 파일
- `ms-store/product-identity.md` — Store ID·Identity Name·Publisher·PFN 등
- `ms-store/listing/listing-copy-ko.md` — 스토어 목록 문구·이미지 경로·runFullTrust 사유서
- `ms-store/listing/app-icon-300x300.png`, `package-logo-1024.png` — 스토어 로고
- `ms-store/listing/screenshots/` — 스토어 스크린샷 3장(+참고용 설비 탭 1장)
- `ms-store/capture-screenshots.py` — 라이브 사이트에서 스크린샷 재촬영 스크립트
- `ms-store/make-msix.sh` — PWABuilder 생성 API 호출 (Package ID `2B186A2E.66666D644D70`)
- `ms-store/package/cafe-owner-msix-20261216-1315.zip`, `unzipped/카페 사장 키우기.msixbundle`, `cafe-owner-1.0.0.0.msixbundle`(업로드용 사본) — v1.0.0.0 제출 패키지(저장소에는 커밋하지 않음)
- `ms-store/package/cafe-owner-msix-20261216-1718.zip`, `unzipped-1.0.1.0/`, `cafe-owner-1.0.1.0.msixbundle`(업로드용 사본, 2,116,726 bytes, sha256 `2c4ff4dc…3bf06e`) — v1.0.1.0 업데이트 제출 패키지
- `ms-store/evidence/` — 증빙 스크린샷
