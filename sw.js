/* 카페 사장 키우기 — PWA / 스토어용 서비스 워커
 * 범위: /cafe-owner-game/ (이 폴더 아래만 제어)
 * 전략: 화면(내비게이션)은 네트워크 우선 + 캐시 대체(오프라인에서도 실행),
 *       같은 출처 정적 파일은 캐시 우선 + 백그라운드 갱신.
 * 게임 상태는 localStorage(cafeSajangSaveV1)에 있으므로 캐시 갱신이 저장 데이터를 지우지 않는다.
 */
/* 캐시 버전은 게임 HTML을 새로 배포할 때마다 올린다(2026-12-25 v20: 2027년 최저임금 10,700원·2027년 공휴일 달력 반영 · 2026-12-24 v19: 메타 설명·매니페스트 '알바 캐릭터 28명'→20명·2배속→최대 4배속 문구 수정 · v18: 하단 다른 게임 칩에 매장 운영 매니저 추가·경영 탭 매장 운영 매니저 카드 · v17: 최상단 HUD 말줄임(...) 제거 — 카페 이름·등급·Day 안내 전체 표시 · v16: 팝업 오클릭 방지 가드 0.8초 · v15: 상단 HUD 우측 '🔄 처음부터' 버튼 추가, v14: 결과 공유 카드·공유 링크 보강, v13: PC 왼쪽 세로 메뉴 최적화, v12: UI 글자수 정리·재고/경영/홈 안내문 축약·업적 접기·전면광고 7일 주기/시작 5분 보호, v11: 밝은 아이콘). */
const CACHE = 'cafe-owner-pwa-v20';
const CORE = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icons/icon-192.png',
  './icons/icon-512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) =>
      Promise.all(CORE.map((url) => cache.add(url).catch(() => null)))
    ).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);

  // 화면 요청: 네트워크 우선, 실패하면 그 주소에서 마지막으로 본 화면으로 대체
  // (2026-12-17: /en/ 영문판이 같은 서비스 워커 범위 안에 들어와, 예전처럼 모든 화면을
  //  './index.html' 한 칸에 덮어쓰면 영문판 방문이 한국판 오프라인 화면을 덮어쓴다 → 주소별로 저장)
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          const copy = response.clone();
          caches.open(CACHE).then((cache) => cache.put(request, copy)).catch(() => {});
          return response;
        })
        .catch(() =>
          caches.match(request).then((hit) => hit || caches.match('./index.html').then((k) => k || caches.match('./')))
        )
    );
    return;
  }

  // 같은 출처 자원: 캐시 우선, 백그라운드에서 갱신
  if (url.origin === self.location.origin) {
    event.respondWith(
      caches.match(request).then((hit) => {
        const network = fetch(request)
          .then((response) => {
            if (response && response.ok) {
              const copy = response.clone();
              caches.open(CACHE).then((cache) => cache.put(request, copy)).catch(() => {});
            }
            return response;
          })
          .catch(() => hit);
        return hit || network;
      })
    );
  }
});
