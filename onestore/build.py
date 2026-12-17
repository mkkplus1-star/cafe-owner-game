#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""원스토어(ONE store) Web 상품용 실행 페이지 생성 — 《카페 사장 키우기》.

- 원본: ../index.html (웹판. 게임 로직·문항·밸런스는 건드리지 않는다)
- 하는 일
  1. window.__ONESTORE_BUILD__ = true 를 head 초입에 넣어 광고 어댑터가 원스토어 분기를 타게 한다.
  2. AD_CONFIG.mode = 'onestore' 로 고정한다(웹 외부 광고 분기 차단).
     지면 ID 자리는 one-bridge.js PLACEMENTS 가 갖는다(2026-12-17 발급분 반영). AD_CONFIG.onestore.placements
     는 빈 값으로 남긴다 — 게임은 브리지 값 우선(onestorePlacement). 값이 전혀 없을 때만 배너 자리를 숨기고
     보상형 광고를 요청하지 않는다(AdBridge.markLimited).
  3. 외부 광고(구글 애드센스) 로더·배너 렌더를 제거한다(원스토어는 인앱 광고만 허용).
  4. 지면 ID 모듈 브리지 로드 대기(보상형 대기 패치) — one-bridge.js(type=module)가 늦게 실행돼도
     init 시점에 섣불리 markLimited 로 굳지 않도록 0.25초×20(5초) 동안 지면 ID 를 기다린다.
  5. 후반부 전면광고 래퍼 — 게임 본문의 reportModal 을 감싸, 후반부 등급(브랜드 카페 3·프랜차이즈
     본점 4) 승급일 정산 팝업이 모두 닫힌 뒤에만 전면광고를 요청한다(등급당 1회·180초 쿨다운·하루 3회).
  6. 원스토어 브리지(one-bridge.js) 태그를 넣고 PWA(매니페스트·서비스워커) 배선을 뺀다.
- 실행 URL: https://mkkplus1-star.github.io/cafe-owner-game/onestore/
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "index.html")

FLAG = ('<meta charset="utf-8">\n'
        '<script>window.__ONESTORE_BUILD__ = true;</script>\n')
BRIDGE = ('    <!-- 원스토어 Web 상품 전용 브리지 (원스토어 빌드에서만 로드) -->\n'
          '    <script type="module" src="./one-bridge.js"></script>\n')

# 지면 ID 로드 대기 패치 (빌드 전용, 게임 본문 무수정)
WAIT_ANCHOR = "if (!onestoreHasPlacements()) markLimited(); // 지면 발급 전: 광고 없는 보상 지급 금지"
WAIT_REPLACE = "if (!onestoreHasPlacements()) waitForPlacements(20); // 원스토어 빌드: 모듈 브리지 로드 대기(지면 ID 주입 지연)"
INIT_ANCHOR = "  function init() {"
WAIT_HELPER = (
    "  // 원스토어 빌드 전용: one-bridge.js(모듈)가 늦게 로드되는 경우를 대비해 지면 ID 를 잠깐 기다린다.\n"
    "  function waitForPlacements(left) {\n"
    "    if (onestoreHasPlacements()) { adsLimited = false; return; }\n"
    "    if (left <= 0) { markLimited(); return; }\n"
    "    setTimeout(function () { waitForPlacements(left - 1); }, 250);\n"
    "  }\n"
)

# 후반부 전면광고 래퍼 (빌드 전용, 게임 본문 무수정)
INT_OVERLAY = (
    "    <!-- 원스토어 전면광고: 후반부 등급(브랜드 카페·프랜차이즈 본점) 승급일 래퍼 — 게임 본문 무수정 -->\n"
    "    <script>\n"
    "      (function () {\n"
    "        var wrapped = false;\n"
    "        function drained(cb) {\n"
    "          var tries = 0;\n"
    "          var timer = setInterval(function () {\n"
    "            tries += 1;\n"
    "            var mq = (typeof modalQueue !== 'undefined' && modalQueue) ? modalQueue : [];\n"
    "            var open = (typeof modalOpen !== 'undefined') ? modalOpen : false;\n"
    "            if ((!open && mq.length === 0) || tries > 450) { clearInterval(timer); cb(); }\n"
    "          }, 200);\n"
    "        }\n"
    "        function boot() {\n"
    "          if (wrapped) return;\n"
    "          var AD = window.AdBridge;\n"
    "          if (!AD || typeof AD.interstitialOnGrade !== 'function') return;\n"
    "          if (typeof window.reportModal !== 'function') return;\n"
    "          wrapped = true;\n"
    "          var orig = window.reportModal;\n"
    "          window.reportModal = function () {\n"
    "            var r = orig.apply(this, arguments);\n"
    "            try {\n"
    "              var S_ = (typeof S !== 'undefined' && S) ? S : window.S;\n"
    "              var g = S_ ? Math.floor(S_.grade) : -1;\n"
    "              var list = AD.intMilestones || [];\n"
    "              if (g >= 0 && list.indexOf(g) >= 0 && !window.__cafeIntPending) {\n"
    "                window.__cafeIntPending = true;\n"
    "                drained(function () {\n"
    "                  window.__cafeIntPending = false;\n"
    "                  try { AD.interstitialOnGrade(g); } catch (e) {}\n"
    "                });\n"
    "              }\n"
    "            } catch (e) {}\n"
    "            return r;\n"
    "          };\n"
    "        }\n"
    "        if (document.readyState === 'complete') boot();\n"
    "        else window.addEventListener('load', boot);\n"
    "      })();\n"
    "    </script>\n"
)

# 웹 외부 광고 로더 — 이름만 남기고 본문을 비운다(호출부는 그대로 둔다).
EXTERNAL_AD_FUNCS = {
    "loadAdSense": "원스토어 빌드: 구글 애드센스 스크립트 로드 제거",
    "renderWebBanner": "원스토어 빌드: 웹 배너(애드센스) 렌더 제거",
}


def strip_function_body(src, name, note):
    """`function name(...) { ... }` 의 본문을 빈 스텁으로 바꾼다. 찾지 못하면 None."""
    marker = "function %s(" % name
    i = src.find(marker)
    if i < 0:
        return None
    line_start = src.rfind("\n", 0, i) + 1
    indent = src[line_start:i]
    j = src.find("{", i)
    depth, k, quote = 0, j, None
    while k < len(src):
        c = src[k]
        if quote:
            if c == "\\":
                k += 2
                continue
            if c == quote:
                quote = None
            k += 1
            continue
        if c in "\"'`":
            quote = c
        elif c == "/" and src[k:k + 2] == "//":
            nl = src.find("\n", k)
            if nl < 0:
                return None
            k = nl + 1
            continue
        elif c == "/" and src[k:k + 2] == "/*":
            endc = src.find("*/", k)
            if endc < 0:
                return None
            k = endc + 2
            continue
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                break
        k += 1
    else:
        return None
    body_end = src.find("\n", k)
    if body_end < 0:
        body_end = len(src)
    return src[:line_start] + "%sfunction %s() { /* %s */ }" % (indent, name, note) + src[body_end:]


def cut_block(src, begin, end, label):
    i = src.find(begin)
    if i < 0:
        sys.exit("%s 블록을 찾지 못했습니다" % label)
    line_start = src.rfind("\n", 0, i) + 1
    j = src.find(end, i)
    if j < 0:
        sys.exit("%s 블록 끝을 찾지 못했습니다" % label)
    j = src.find("\n", j) + 1
    return src[:line_start] + src[j:]


def must_replace(html, old, new, label, count=1):
    n = html.count(old)
    if n != count:
        sys.exit("%s 앵커를 찾지 못했습니다 (발견 %d건)" % (label, n))
    return html.replace(old, new, count)


html = open(SRC, encoding="utf-8").read()

if "window.__ONESTORE_BUILD__ = true" in html:
    sys.exit("이미 생성된 파일입니다. ../index.html(웹판)에서 다시 생성하세요.")
if "카페 사장 키우기" not in html:
    sys.exit("원본이 이 게임이 아닙니다: %s" % SRC)

# 1) 환경 플래그 — 게임 코드보다 먼저
html = must_replace(html, '<meta charset="utf-8">\n', FLAG, "charset")

# 2) 광고 모드 고정 — 웹 외부 광고 분기로 새지 않게 (지면 ID 자리는 one-bridge.js 가 갖는다)
html = must_replace(
    html,
    '  mode: "auto",',
    '  mode: "onestore",                         // 원스토어 빌드 고정 — 웹 외부 광고 분기 차단',
    "AD_CONFIG.mode",
)

# 3) 외부 광고 로더 함수 본문 제거 (애드센스 스크립트·배너를 만들지 않는다)
for name, note in EXTERNAL_AD_FUNCS.items():
    out = strip_function_body(html, name, note)
    if out is None:
        sys.exit("%s 함수를 찾지 못했습니다" % name)
    html = out

# 4) 보상형 대기 패치 — init() 의 markLimited 를 잠깐 미룬다
html = must_replace(html, INIT_ANCHOR, WAIT_HELPER + INIT_ANCHOR, "init-anchor")
html = must_replace(html, WAIT_ANCHOR, WAIT_REPLACE, "wait-anchor")

# 5) PWA 배선 제거 (웹뷰 안에서는 매니페스트·서비스워커가 필요 없다)
html = cut_block(html, "<!-- PWA-STORE-HEAD:BEGIN", "<!-- PWA-STORE-HEAD:END", "PWA head")
html = cut_block(html, "<!-- PWA-STORE:BEGIN", "<!-- PWA-STORE:END", "PWA script")

# 6) 브리지 태그 + 전면광고 후반부 래퍼
if 'src="./one-bridge.js"' in html:
    sys.exit("one-bridge 태그가 이미 있습니다")
html = must_replace(html, "</body>", BRIDGE + INT_OVERLAY + "</body>", "body")

# 7) canonical 은 실행 URL 로 · 개인정보처리방침 상대경로 보정
html = must_replace(
    html,
    '<link rel="canonical" href="https://mkkplus1-star.github.io/cafe-owner-game/">',
    '<link rel="canonical" href="https://mkkplus1-star.github.io/cafe-owner-game/onestore/">',
    "canonical",
)
html = must_replace(html, '<a href="./privacy.html">개인정보처리방침</a>',
                    '<a href="../privacy.html">개인정보처리방침</a>', "privacy-link")

open(os.path.join(HERE, "index.html"), "w", encoding="utf-8").write(html)

checks = [
    ("환경 플래그", "window.__ONESTORE_BUILD__ = true" in html),
    ("one-bridge 태그", 'src="./one-bridge.js"' in html),
    ("광고 모드 고정", 'mode: "onestore"' in html),
    ("원스토어 지면 배선", "onestorePlacement" in html and "onestoreRewarded" in html),
    ("보상 즉시 지급(SSV 폴링 없음)", "getRewardStatus(requestId)" not in html),
    ("지면 로드 대기", "function waitForPlacements(" in html and "waitForPlacements(20)" in html),
    ("배너 자리 숨김", "function hideAllAdAreas()" in html),
    ("지면 발급 전 보상 차단", "markLimited" in html and "adsLimited || !onestoreHasPlacements()" in html),
    ("전면광고 게이트", "function interstitialOnGrade(grade)" in html and "INT_GATE" in html and "grades: [3, 4]" in html),
    ("전면광고 후반부 래퍼", "window.reportModal = function ()" in html and "AD.interstitialOnGrade(g)" in html),
    ("애드센스 제거", "adsbygoogle" not in html and "pagead2.googlesyndication" not in html),
    ("광고 호스트 문자열 0", "googlesyndication" not in html and "daumcdn" not in html),
    ("PWA 배선 제거", "PWA-STORE" not in html and "manifest.webmanifest" not in html),
    ("서비스워커 제거", "serviceWorker.register" not in html),
    ("canonical", "cafe-owner-game/onestore/" in html),
    ("게임 원문 보존", "var MIN_WAGE = 10320;" in html and "cafeSajangSaveV1" in html),
]
for name, ok in checks:
    print(("OK   " if ok else "FAIL ") + name)
print("onestore/index.html:", len(html.encode("utf-8")), "bytes")
sys.exit(0 if all(ok for _, ok in checks) else 1)
