#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os, time, json
from seleniumbase import SB

BASE_URL = "https://dashboard.katabump.com"
EMAIL = os.environ.get("KATABUMP_EMAIL") or ""
PASSWORD = os.environ.get("KATABUMP_PASSWORD") or ""

def fill(sb, selector, text):
    safe = text.replace('\\', '\\\\').replace('"', '\\"')
    sb.execute_script(f"""
    (function(){{
        var el = document.querySelector('{selector}');
        if (!el) return;
        var setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
        if (setter) setter.call(el, "{safe}"); else el.value = "{safe}";
        el.dispatchEvent(new Event('input', {{bubbles:true}}));
        el.dispatchEvent(new Event('change', {{bubbles:true}}));
    }})()
    """)

def solved(sb):
    return sb.execute_script("""
    var i=document.querySelector('input[name="cf-turnstile-response"]');
    return !!(i && i.value && i.value.length > 20);
    """)

def main():
    IS_PROXY = os.environ.get("IS_PROXY", "false").lower() == "true"
    proxy = os.environ.get("PROXY_SERVER", "").strip() or "http://127.0.0.1:1081"
    kw = {
        "uc": True, "headless": False, "log_cdp_events": True,
        "no_tt": True, "enable_popup_blocking": True,
        "chromium_arg": ["--enable-features=IsolateOrigins,site-per-process"],
    }
    if IS_PROXY:
        kw["proxy"] = proxy
        print("proxy", proxy, flush=True)
    with SB(**kw) as sb:
        try:
            sb.open("https://api.ip.sb/ip")
            print("IP:", (sb.get_text("body") or "").strip(), flush=True)
        except Exception as e:
            print("ip err", e, flush=True)
        sb.uc_open_with_reconnect(BASE_URL + "/auth/login", reconnect_time=8)
        time.sleep(8)
        print("UA:", sb.execute_script("return navigator.userAgent"), flush=True)
        fill(sb, 'input[type="email"]', EMAIL)
        time.sleep(1)
        fill(sb, 'input[type="password"]', PASSWORD)
        time.sleep(3)
        info = sb.execute_script("""
        (function(){
            var w = document.querySelector('.cf-turnstile');
            if (!w) return null;
            var r = w.getBoundingClientRect();
            return {x:r.x, y:r.y, w:r.width, h:r.height,
                    sx:window.screenX, sy:window.screenY,
                    innerH:window.innerHeight, outerH:window.outerHeight,
                    innerW:window.innerWidth, outerW:window.outerWidth};
        })()
        """)
        print("widget:", json.dumps(info), flush=True)
        if info:
            import pyautogui
            cx = info["sx"] + (info["outerW"] - info["innerW"]) / 2.0
            cy = info["sy"] + (info["outerH"] - info["innerH"])
            px, py = int(cx + info["x"] + 27), int(cy + info["y"] + 30)
            print("click at", px, py, flush=True)
            try: sb.disconnect()
            except Exception as e: print("disc err", e, flush=True)
            pyautogui.moveTo(px, py, 0.5)
            time.sleep(0.2)
            pyautogui.click(x=px, y=py)
            time.sleep(1)
            try: sb.reconnect(2)
            except Exception as e: print("reconn err", e, flush=True)
            ok = False
            for i in range(60):
                time.sleep(0.5)
                if solved(sb):
                    ok = True
                    break
                if i and i % 10 == 0:
                    print("waiting %.0fs" % (i*0.5), flush=True)
            print("SOLVED:", ok, flush=True)
            try:
                logs = sb.driver.get_log("browser")
                for e in logs[-15:]:
                    print("LOG", e.get("level"), str(e.get("message"))[:400], flush=True)
            except Exception as e:
                print("log err", e, flush=True)
            try: sb.save_screenshot("/tmp/diag_final.png")
            except Exception: pass

if __name__ == "__main__":
    main()
