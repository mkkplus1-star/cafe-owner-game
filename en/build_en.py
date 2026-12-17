#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《Coffee Shop Tycoon: US Edition》 영문판 웹 생성기.

    python3 en/build_en.py

- 원본: src/game-raw-en.html (사용자가 제미나이로 만든 영문 HTML 그대로 — 게임 로직·문항·밸런스·문구는 손대지 않는다)
- 산출: en/index.html  →  https://mkkplus1-star.github.io/cafe-owner-game/en/
- 바꾸는 것 (게임 본문 무관)
  1. canonical / og:url / og:image / JSON-LD 를 /en/ 주소로, hreflang(en·ko·x-default) 추가, twitter 카드 보강
  2. PWA 아이콘 경로(../icons/)·manifest·서비스워커(../sw.js) 를 상위 폴더 기준으로 수정
  3. Playgama Ads 무동작 어댑터(CLID 빈 값 → 아무 것도 내려받지 않음) 연결
  4. 하단에 한국어판 링크
- 여러 번 실행해도 같은 산출이 나온다(원본에서 매번 새로 만든다).
- /onestore/ 빌드는 건드리지 않는다.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent          # work/cafe-owner-game/en
ROOT = HERE.parent                                      # work/cafe-owner-game
SRC = ROOT / "src" / "game-raw-en.html"
OUT = HERE / "index.html"
SITE = "https://mkkplus1-star.github.io/cafe-owner-game"
URL_EN = SITE + "/en/"
URL_KO = SITE + "/"

JSONLD = (
    '<script type="application/ld+json">{"@context": "https://schema.org", "@type": "VideoGame", '
    '"name": "Coffee Shop Tycoon: US Edition", "alternateName": "카페 사장 키우기", "url": "' + URL_EN + '", '
    '"description": "An idle cafe management sim with the real headaches of running a coffee shop: no-shows, '
    'understaffed rushes, and payroll. Staff and owner schedules by day, weekday/weekend hours, hourly sales, and 2x speed.", '
    '"image": "' + URL_EN + 'og-image.png", "inLanguage": "en-US", '
    '"genre": ["Management Simulation", "Idle"], "applicationCategory": "Game", "operatingSystem": "Web", '
    '"playMode": "SinglePlayer", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, '
    '"publisher": {"@type": "Organization", "name": "ChemiTech Web Tools", "url": "https://mkkplus1-star.github.io/"}}'
    "</script>"
)

HREFLANG = """<link rel="canonical" href="{en}">
<link rel="alternate" hreflang="en" href="{en}">
<link rel="alternate" hreflang="ko" href="{ko}">
<link rel="alternate" hreflang="x-default" href="{en}">""".format(en=URL_EN, ko=URL_KO)

TWITTER = """<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Coffee Shop Tycoon: US Edition">
<meta name="twitter:description" content="No-shows, understaffed rushes and payroll — run a real-feeling coffee shop in your browser. Free.">
<meta name="twitter:image" content="{en}og-image.png">""".format(en=URL_EN)

PLAYGAMA_TAG = """<!-- Playgama Ads adapter: no-op until its CLID is filled in (see playgama-ads.js) -->
<script src="playgama-ads.js"></script>
"""

PLAYGAMA_HELPER = """  function adConfigured() { return !!AD_CONFIG.adsenseClient; }
  function playgamaOn() {
    return !!(window.PlaygamaAds && typeof window.PlaygamaAds.enabled === "function" && window.PlaygamaAds.enabled());
  }
"""

PLAYGAMA_BANNER = """  function renderWebBanner(which) {
    const el = document.getElementById("ad-" + which);
    if (!el) return;
    if (playgamaOn()) { window.PlaygamaAds.mountBanner("ad-" + which); return; }
"""

PLAYGAMA_REWARDED_ANCHOR = """    // Before approval (web): grant immediately without requesting an ad → play never stalls
"""

PLAYGAMA_REWARDED = """    // Playgama (web): does nothing until playgama-ads.js has a CLID
    if (playgamaOn()) {
      let r = "error";
      try { r = await window.PlaygamaAds.showRewarded("cafe-owner-en"); } catch (e) {}
      if (r === "rewarded") {
        gtagEvent("ad_impression", { reward_type: type, env: "playgama" });
        gtagEvent("ad_reward_granted", { reward_type: type, env: "playgama", ad_status: "live" });
        return true;
      }
      if (r === "closed" || r === "dismissed") return false;
      // "empty" / "error": no inventory — fall through so play is never blocked
    }
""" + PLAYGAMA_REWARDED_ANCHOR


def must_replace(html, old, new, label, count=1):
    n = html.count(old)
    if n != count:
        sys.exit("%s anchor mismatch (found %d, expected %d)" % (label, n, count))
    return html.replace(old, new, count)


def main() -> int:
    html = SRC.read_text(encoding="utf-8")

    # 1) canonical + hreflang
    html = must_replace(
        html,
        '<link rel="canonical" href="' + SITE + '/">',
        HREFLANG,
        "canonical",
    )

    # 2) og:url · og:image · twitter
    html = must_replace(
        html,
        '<meta property="og:url" content="' + SITE + '/">',
        '<meta property="og:url" content="' + URL_EN + '">',
        "og:url",
    )
    html = must_replace(
        html,
        '<meta property="og:image" content="' + SITE + '/og-image.png">',
        '<meta property="og:image" content="' + URL_EN + 'og-image.png">',
        "og:image",
    )
    html = must_replace(
        html,
        '<meta name="twitter:card" content="summary_large_image">',
        TWITTER,
        "twitter",
    )

    # 3) JSON-LD (주소·이미지·alternateName)
    start = html.index('<script type="application/ld+json">')
    end = html.index("</script>", start) + len("</script>")
    html = html[:start] + JSONLD + html[end:]

    # 4) Playgama 어댑터 태그 (게임 스크립트보다 먼저)
    html = must_replace(
        html,
        "    <!-- GA4: visit and pageview tracking -->",
        PLAYGAMA_TAG + "\n    <!-- GA4: visit and pageview tracking -->",
        "playgama-tag",
    )

    # 5) PWA head: 아이콘은 상위 폴더, manifest 는 en/ 폴더 것으로
    html = must_replace(
        html,
        'href="./icons/apple-touch-icon-180.png"',
        'href="../icons/apple-touch-icon-180.png"',
        "apple-touch-icon",
    )
    html = must_replace(html, 'href="./icons/favicon-32.png"', 'href="../icons/favicon-32.png"', "favicon-32")
    html = must_replace(html, 'href="./icons/icon-192.png"', 'href="../icons/icon-192.png"', "icon-192")
    html = must_replace(
        html,
        "<!-- PWA-STORE-HEAD:BEGIN (auto-inserted by build_web.py. Do not edit by hand) -->",
        "<!-- PWA-STORE-HEAD:BEGIN (en build: do not edit by hand) -->",
        "pwa-head-comment",
    )
    html = must_replace(
        html,
        "navigator.serviceWorker.register('./sw.js')",
        "navigator.serviceWorker.register('../sw.js')",
        "sw-register",
    )

    # 6) AdBridge: Playgama 연결 (CLID 비면 기존 동작 그대로)
    html = must_replace(
        html,
        '  function adConfigured() { return !!AD_CONFIG.adsenseClient; }\n',
        PLAYGAMA_HELPER,
        "adConfigured",
    )
    html = must_replace(
        html,
        '  function renderWebBanner(which) {\n    const el = document.getElementById("ad-" + which);\n    if (!el) return;\n',
        PLAYGAMA_BANNER,
        "renderWebBanner",
    )
    html = must_replace(
        html,
        PLAYGAMA_REWARDED_ANCHOR,
        PLAYGAMA_REWARDED,
        "showRewarded",
    )

    # 7) 개인정보처리방침은 저장소 루트의 privacy.html
    html = must_replace(
        html,
        '<a href="./privacy.html">Privacy Policy</a>',
        '<a href="../privacy.html">Privacy Policy</a>',
        "privacy-link",
    )

    # 7-1) 하단 언어 전환 링크 (한국어판)
    html = must_replace(
        html,
        'rel="noopener">Web Game Collection</a></p>',
        'rel="noopener">Web Game Collection</a> · <a href="../" hreflang="ko">한국어</a></p>',
        "lang-link",
    )

    OUT.write_text(html, encoding="utf-8")

    checks = [
        ("canonical /en/", '<link rel="canonical" href="' + URL_EN + '">' in html),
        ("hreflang ko", 'hreflang="ko" href="' + URL_KO + '"' in html),
        ("og:url /en/", '<meta property="og:url" content="' + URL_EN + '">' in html),
        ("og:image /en/", URL_EN + 'og-image.png" />' not in html and URL_EN + 'og-image.png">' in html),
        ("JSON-LD en-US", '"inLanguage": "en-US"' in html and '"url": "' + URL_EN + '"' in html),
        ("GA4", "G-NTSP6HP2P4" in html and "page_view" in html),
        ("AdSense 대기 슬롯", 'ca-pub-1789929172356675' in html and 'adsenseClient: ""' in html),
        ("보상형 어댑터", "window.AdBridge = AdBridge" in html and 'type: "reward"' in html),
        ("Playgama 훅", "playgamaOn()" in html and '<script src="playgama-ads.js"></script>' in html),
        ("Playgama CLID 빈 값(비활성)", "var CLID = '';" in (HERE / "playgama-ads.js").read_text(encoding="utf-8")),
        ("세이브 키 분리", 'var SAVE_KEY = "cafeSajangSaveV1_en";' in html),
        ("전면 게이트 키 분리", 'key: "cafeOwnerInt.v1_en"' in html),
        ("PWA 아이콘 ../", '../icons/icon-192.png' in html),
        ("SW ../sw.js", "register('../sw.js')" in html),
        ("원스토어 분기 보존", "__ONESTORE_ADS__" in html and "isOnestore" in html),
        ("한국어판 링크", 'hreflang="ko">한국어</a>' in html),
        ("개인정보처리방침 ../", 'href="../privacy.html"' in html and 'href="./privacy.html"' not in html),
        ("한글 잔여: 한국어 링크·별칭뿐",
         not any("\uac00" <= ch <= "\ud7a3" for ch in html.replace("카페 사장 키우기", "").replace("한국어", ""))),
    ]
    for name, ok in checks:
        print(("OK   " if ok else "FAIL ") + name)
    print("en/index.html:", OUT.stat().st_size, "bytes")
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
