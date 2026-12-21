#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""itch 빌드 검증 — itch/index.html을 로컬 HTTP 서버 + Playwright로 실행.
데스크톱 1440×900 · 모바일 390×844: 로드 → 카페 이름 정하기 → 탭 전환 → 진행 확인,
콘솔·페이지 에러 0건, 광고/외부 링크 제거 확인. 스크린샷은 itch/screenshots/ 에 저장.
"""
import functools
import http.server
import json
import pathlib
import socketserver
import threading

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SHOTS = HERE / "screenshots"
PORT = 0


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    h = functools.partial(Quiet, directory=str(ROOT))

    class Reuse(socketserver.TCPServer):
        allow_reuse_address = True

    global PORT
    srv = Reuse(("127.0.0.1", 0), h)
    PORT = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def run(b, vp, label, shots=False):
    ctx = b.new_context(viewport={"width": vp[0], "height": vp[1]})
    pg = ctx.new_page()
    errs, cons, bad, reqs = [], [], [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
    pg.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
    pg.on("request", lambda r: reqs.append(r.url))
    res = {"viewport": f"{vp[0]}x{vp[1]}", "label": label}

    pg.goto(f"http://127.0.0.1:{PORT}/itch/index.html", wait_until="load")
    pg.wait_for_timeout(900)
    res["title"] = pg.title()
    res["removed_ok"] = pg.evaluate(
        """() => !document.getElementById('ad-top') && !document.getElementById('ad-bottom')
                 && !document.querySelector('.cross-promo') && !document.querySelector('link[rel=manifest]')
                 && !document.querySelector('script[src="playgama-ads.js"]')"""
    )
    res["ad_placeholder_visible"] = pg.evaluate("() => /pending approval|ad slot/i.test(document.body.innerText)")
    res["external_requests"] = sorted(set(u for u in reqs if not u.startswith(f"http://127.0.0.1:{PORT}")))
    res["tabs"] = pg.locator("#tabs button").count()
    # first-visit modal: name your cafe
    res["modal_on_load"] = pg.evaluate("() => document.getElementById('modalWrap').classList.contains('on')")
    if shots:
        pg.screenshot(path=str(SHOTS / f"{label}-01-start.png"))
    if res["modal_on_load"]:
        pg.locator("#modalBox button", has_text="Start with this name").click()
        pg.wait_for_timeout(500)
    # dismiss any following modal
    for _ in range(5):
        if pg.evaluate("() => document.getElementById('modalWrap').classList.contains('on')"):
            btns = pg.locator("#modalBox button")
            if btns.count():
                btns.last.click()
                pg.wait_for_timeout(250)
        else:
            break
    res["hud_text"] = pg.evaluate("() => document.getElementById('hud').innerText.replace(/\\n/g,' | ').slice(0,160)")
    res["home_len"] = pg.evaluate("() => document.getElementById('tab-home').innerText.length")
    # let the game run a little at 2x
    try:
        pg.locator("#hud button", has_text="2×").first.click()
    except Exception:
        pass
    pg.wait_for_timeout(1500)
    res["overflow"] = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    res["active_tab_at_shot"] = pg.evaluate("() => (document.querySelector('#tabs button.on') || {}).innerText || ''")
    if shots:
        pg.evaluate("() => { const b=[...document.querySelectorAll('#tabs button')].find(x=>x.innerText.trim().startsWith('Operations')); if(b) b.click(); }")
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(SHOTS / f"{label}-02-gameplay.png"))
    # walk through tabs
    tab_names = pg.evaluate("() => [...document.querySelectorAll('#tabs button')].map(b => b.innerText.trim())")
    res["tab_names"] = tab_names
    for i in range(len(tab_names)):
        try:
            pg.locator("#tabs button").nth(i).click()
            pg.wait_for_timeout(200)
        except Exception as e:
            res.setdefault("tab_errors", []).append(str(e))
    res["tabs_ok"] = pg.evaluate("() => document.querySelectorAll('#tabs button').length") == res["tabs"] and not res.get("tab_errors")
    # go back to Operations for a clean gameplay shot
    try:
        pg.locator("#tabs button").nth(0).click()
        pg.wait_for_timeout(200)
    except Exception:
        pass
    if shots:
        pg.locator("#tabs button", has_text="Staff").first.click()
        pg.wait_for_timeout(250)
        pg.screenshot(path=str(SHOTS / f"{label}-03-staff.png"))
    res["console_errors"] = cons
    res["page_errors"] = errs
    res["http_4xx"] = bad
    ctx.close()
    return res


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    srv = serve()
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        out.append(run(b, (1440, 900), "desktop", shots=True))
        out.append(run(b, (390, 844), "mobile", shots=True))
        b.close()
    srv.shutdown()
    srv.server_close()
    ok = True
    for r in out:
        ext_bad = [u for u in r["external_requests"] if not u.startswith(("https://fonts.googleapis.com", "https://fonts.gstatic.com"))]
        bad = (
            r["console_errors"] or r["page_errors"] or r["http_4xx"] or not r["removed_ok"] or r["ad_placeholder_visible"]
            or r["overflow"] > 1 or r["tabs"] < 5 or not r["hud_text"] or r["home_len"] < 100 or not r["tabs_ok"] or ext_bad
        )
        ok = ok and not bad
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print("RESULT:", "PASS" if ok else "FAIL")
    (HERE / "verify_itch.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
