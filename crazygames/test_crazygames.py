#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local verification of the CrazyGames build (work/cafe-owner-game/crazygames/index.html)."""
import os, sys, json, threading, http.server, socketserver, functools, zipfile
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EV = os.path.join(ROOT, "evidence", "crazygames")
os.makedirs(EV, exist_ok=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(directory):
    h = functools.partial(Quiet, directory=directory)

    class R(socketserver.ThreadingTCPServer):
        allow_reuse_address = True

    srv = R(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def main():
    with zipfile.ZipFile(os.path.join(HERE, "coffee-shop-tycoon-crazygames.zip")) as z:
        names = z.namelist()
        assert names == ["index.html"], names
    res = {"zip_files": names, "zip_size": os.path.getsize(os.path.join(HERE, "coffee-shop-tycoon-crazygames.zip"))}

    srv, port = serve(HERE)
    url = f"http://127.0.0.1:{port}/index.html"
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        pg = ctx.new_page()
        console, errors, requests, failed = [], [], [], []
        pg.on("console", lambda m: console.append((m.type, m.text)))
        pg.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
        pg.on("request", lambda r: requests.append(r.url))
        pg.on("requestfailed", lambda r: failed.append(r.url + " :: " + (r.failure or "")))
        pg.goto(url, wait_until="load")
        pg.wait_for_timeout(1500)

        init = pg.evaluate("""async () => { const ok = await CG.whenReady(8000); return { ok, env: CG.env, ready: CG.ready, failed: CG.failed }; }""")
        res["sdk"] = init
        assert init["ok"] and init["ready"] and init["env"] == "local", init

        clean = pg.evaluate("""() => {
            const html = document.documentElement.outerHTML;
            const links = [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href'));
            return {
                gtagScript: !!document.querySelector('script[src*="googletagmanager"]'),
                adsense: /adsbygoogle|pagead2\\.googlesyndication/.test(html),
                playgama: /playgama/i.test(html),
                adsSlots: document.querySelectorAll('.ad-slot').length,
                siteFoot: !!document.querySelector('.site-foot'),
                externalLinks: links.filter(h => /^https?:\\/\\//i.test(h)),
                cgScript: !!document.querySelector('script[src="https://sdk.crazygames.com/crazygames-sdk-v3.js"]'),
                overflow: document.documentElement.scrollWidth - window.innerWidth
            };
        }""")
        res["clean"] = clean
        assert not clean["gtagScript"] and not clean["adsense"] and not clean["playgama"] and clean["adsSlots"] == 0 and not clean["siteFoot"], clean
        assert clean["externalLinks"] == [] and clean["cgScript"] and clean["overflow"] <= 0, clean
        pg.screenshot(path=os.path.join(EV, "01-name-modal-desktop.png"))

        # name modal → skip with default name → prologue modal → open for business
        pre = pg.evaluate("() => ({ modal: modalOpen, desired: CG.desired, sent: CG.sent })")
        res["start_modal"] = pre
        assert pre["modal"] and not pre["desired"] and not pre["sent"], pre
        pg.locator("#modalBox button:has-text('Skip and use the default name')").click()
        pg.wait_for_timeout(500)
        pro = pg.evaluate("() => ({ modal: modalOpen, desired: CG.desired, sent: CG.sent, txt: document.getElementById('modalBox').innerText.slice(0, 40) })")
        assert pro["modal"] and not pro["desired"], pro
        pg.locator("#modalBox button:has-text('Open for business')").click()
        pg.wait_for_timeout(400)
        try:
            pg.wait_for_function("() => CG.desired && CG.sent", timeout=3500)
        except Exception:
            pass
        st = pg.evaluate("() => ({ modal: modalOpen, paused: paused, desired: CG.desired, sent: CG.sent, day: S.day })")
        res["after_start"] = {"prologue": pro, "in_game": st}
        assert not st["modal"] and not st["paused"] and st["desired"] and st["sent"], st
        pg.screenshot(path=os.path.join(EV, "02-gameplay-desktop.png"))

        # --- pause / resume (in-game pause button) ---
        pg.click("#pauseBtn")
        pg.wait_for_timeout(1400)
        p0 = pg.evaluate("() => ({ paused: paused, desired: CG.desired, sent: CG.sent })")
        pg.click("#pauseBtn")
        pg.wait_for_timeout(1400)
        p1 = pg.evaluate("() => ({ paused: paused, desired: CG.desired, sent: CG.sent })")
        res["pause_resume"] = {"paused": p0, "resumed": p1}
        assert p0["paused"] and not p0["desired"] and not p0["sent"], p0
        assert not p1["paused"] and p1["desired"] and p1["sent"], p1

        # --- modal open/close = game break ---
        pg.evaluate("""() => queueModal('<h2>Modal check</h2>'+choiceBtns(['Got it']), [function(){}])""")
        pg.wait_for_timeout(1400)
        m0 = pg.evaluate("() => ({ modal: modalOpen, desired: CG.desired, sent: CG.sent })")
        pg.locator("#modalBox button:has-text('Got it')").click()
        pg.wait_for_timeout(400)
        try:
            pg.wait_for_function("() => CG.desired && CG.sent", timeout=3500)
        except Exception:
            pass
        m1 = pg.evaluate("() => ({ modal: modalOpen, desired: CG.desired, sent: CG.sent })")
        res["modal_break"] = {"open": m0, "closed": m1}
        assert m0["modal"] and not m0["desired"] and not m0["sent"], m0
        assert not m1["modal"] and m1["desired"] and m1["sent"], m1

        # --- rewarded ad (local fake ad 5s): reward only after adFinished; sim frozen while ad busy ---
        pg.evaluate("""() => { window.__rewarded = 0; window.__clock0 = S.clockMin; showRewardedAd('rush_boost', function(){ window.__rewarded++; }); }""")
        pg.wait_for_timeout(1500)
        during = pg.evaluate("""() => ({ busy: CG.adBusy, active: CG.adActive, overlay: !!document.getElementById('local-overlay') && getComputedStyle(document.getElementById('local-overlay')).display !== 'none', sent: CG.sent, desired: CG.desired, clockMoved: S.clockMin - window.__clock0, rewarded: window.__rewarded })""")
        pg.screenshot(path=os.path.join(EV, "03-rewarded-ad-local.png"))
        pg.wait_for_timeout(4600)
        try:
            pg.wait_for_function("() => !CG.adBusy", timeout=3500)
        except Exception:
            pass
        pg.wait_for_timeout(400)
        after = pg.evaluate("""() => ({ busy: CG.adBusy, active: CG.adActive, sent: CG.sent, desired: CG.desired, rewarded: window.__rewarded, count: (S.adCounts||{}).rush_boost||0 })""")
        res["rewarded_ad"] = {"during": during, "after": after}
        assert during["busy"] and during["active"] and during["overlay"] and during["clockMoved"] == 0 and during["rewarded"] == 0, during
        assert not after["busy"] and after["desired"] and after["rewarded"] == 1 and after["count"] == 1, after

        # --- midgame ad: day-3 day-end report (queued on report, fires after all popups close) ---
        report = """(day) => {
            if (modalQueue.length) return false;
            reportModal({day: day, dateLabel: 'Day ' + day, revenue: 100, storeRev: 100, cogs: 0, wages: 0, tips: 0,
                kioskMaint: 0, rent: 0, net: 100, served: 1, left: 0, trust: 50, trustDelta: 0, avgWait: 0,
                repAfter: 32, repDelta: 0, hourly: null, menuSales: null}, null, [], null, false, 0);
            return true;
        }"""
        # day 1: no midgame ad expected
        pg.evaluate(report, 1)
        pg.wait_for_timeout(300)
        pg.locator("#modalBox button:has-text('Start the next day')").click()
        pg.wait_for_timeout(1700)
        d1 = pg.evaluate("() => ({ busy: CG.adBusy, modal: modalOpen, sent: CG.sent, desired: CG.desired })")
        res["day1_report_no_ad"] = d1
        assert not d1["busy"] and not d1["modal"] and d1["desired"] and d1["sent"], d1

        # day 3: midgame ad after "Start the next day"
        pg.evaluate(report, 3)
        pg.wait_for_timeout(300)
        pg.locator("#modalBox button:has-text('Start the next day')").click()
        pg.wait_for_timeout(1500)
        mid_during = pg.evaluate("""() => ({ busy: CG.adBusy, active: CG.adActive, overlay: !!document.getElementById('local-overlay') && getComputedStyle(document.getElementById('local-overlay')).display !== 'none', sent: CG.sent, desired: CG.desired })""")
        pg.screenshot(path=os.path.join(EV, "04-midgame-ad-local.png"))
        pg.wait_for_timeout(4600)
        try:
            pg.wait_for_function("() => !CG.adBusy", timeout=3500)
        except Exception:
            pass
        pg.wait_for_timeout(600)
        mid_after = pg.evaluate("() => ({ busy: CG.adBusy, sent: CG.sent, desired: CG.desired, modal: modalOpen })")
        res["midgame_ad"] = {"during": mid_during, "after": mid_after}
        assert mid_during["busy"] and mid_during["active"] and mid_during["overlay"] and not mid_during["sent"], mid_during
        assert not mid_after["busy"] and mid_after["desired"] and mid_after["sent"], mid_after

        # --- happytime on top tier (Franchise Flagship = grade index 4) ---
        ht0 = sum("Requesting happytime (local)" in t for ty, t in console)
        pg.evaluate("() => gradeUpModal(4)")
        pg.wait_for_timeout(800)
        pg.screenshot(path=os.path.join(EV, "05-tier-up-desktop.png"))
        pg.locator("#modalBox button:has-text('Keep going')").click()
        pg.wait_for_timeout(1400)
        ht1 = sum("Requesting happytime (local)" in t for ty, t in console)
        res["happytime_calls_top_tier"] = ht1 - ht0
        assert ht1 - ht0 == 1, (ht0, ht1)

        logs = {"start": sum("Requesting gameplay start (local)" in t for ty, t in console),
                "stop": sum("Requesting gameplay stop (local)" in t for ty, t in console),
                "happytime": sum("Requesting happytime (local)" in t for ty, t in console)}
        res["sdk_local_logs"] = logs
        assert logs["start"] >= 3 and logs["stop"] >= 3 and logs["happytime"] == 1, logs

        ext_hosts = sorted({r.split("/")[2] for r in requests if r.startswith("http")})
        res["request_hosts"] = ext_hosts
        res["errors"] = errors
        res["console_errors"] = [t for ty, t in console if ty == "error"]
        res["request_failed"] = failed
        assert errors == [], errors
        assert res["console_errors"] == [], res["console_errors"]
        allowed = {"127.0.0.1:%d" % port, "sdk.crazygames.com", "fonts.googleapis.com", "fonts.gstatic.com"}
        assert set(ext_hosts) <= allowed, ext_hosts
        ctx.close()

        # --- mobile viewport ---
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        merr = []
        pg.on("pageerror", lambda e: merr.append(str(e)))
        pg.on("console", lambda m: merr.append("console:" + m.text) if m.type == "error" else None)
        pg.goto(url, wait_until="load")
        pg.wait_for_timeout(1800)
        pg.screenshot(path=os.path.join(EV, "06-mobile-name-modal.png"))
        pg.locator("#modalBox button:has-text('Skip and use the default name')").click()
        pg.wait_for_timeout(500)
        pg.locator("#modalBox button:has-text('Open for business')").click()
        pg.wait_for_timeout(300)
        try:
            pg.wait_for_function("() => CG.desired && CG.sent", timeout=3500)
        except Exception:
            pass
        mob = pg.evaluate("() => ({ desired: CG.desired, sent: CG.sent, modal: modalOpen, overflow: document.documentElement.scrollWidth - window.innerWidth })")
        res["mobile"] = mob
        assert mob["desired"] and mob["sent"] and not mob["modal"] and mob["overflow"] <= 0, mob
        pg.screenshot(path=os.path.join(EV, "07-mobile-gameplay.png"))
        res["mobile_errors"] = merr
        assert merr == [], merr
        ctx.close()
        b.close()
    srv.shutdown()
    json.dump(res, open(os.path.join(EV, "test-result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    print("CRAZYGAMES CAFE TEST: ALL PASS")


if __name__ == "__main__":
    main()
