/* 카페 사장 키우기 — PWA / 스토어용 서비스 워커
 * 범위: /cafe-owner-game/ (이 폴더 아래만 제어)
 * 전략: 화면(내비게이션)은 네트워크 우선 + 캐시 대체(오프라인에서도 실행),
 *       같은 출처 정적 파일은 캐시 우선 + 백그라운드 갱신.
 * 게임 상태는 localStorage(cafeSajangSaveV1)에 있으므로 캐시 갱신이 저장 데이터를 지우지 않는다.
 */
/* 캐시 버전은 게임 HTML을 새로 배포할 때마다 올린다(2026-12-17 v9: 2배속·돌발 팝업·요일별 알바 시간표·요일별 사장 상주·평일/주말 영업시간·시간대별 매출). */
const CACHE = 'cafe-owner-pwa-v9';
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

  // 화면 요청: 네트워크 우선, 실패하면 캐시된 index.html
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          const copy = response.clone();
          caches.open(CACHE).then((cache) => cache.put('./index.html', copy)).catch(() => {});
          return response;
        })
        .catch(() => caches.match('./index.html').then((hit) => hit || caches.match('./')))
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
