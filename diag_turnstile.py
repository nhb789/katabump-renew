#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os, time, json
from seleniumbase import SB

def main():
    IS_PROXY = os.environ.get("IS_PROXY", "false").lower() == "true"
    proxy = os.environ.get("PROXY_SERVER", "").strip() or "http://127.0.0.1:1081"
    kw = {"uc": True, "headless": False, "log_cdp_events": True}
    if IS_PROXY:
        kw["proxy"] = proxy
    with SB(**kw) as sb:
        try:
            sb.open("https://api.ip.sb/ip")
            print("IP:", (sb.get_text("body") or "").strip(), flush=True)
        except Exception as e:
            print("ip err", e, flush=True)
        sb.uc_open_with_reconnect("https://debug.challenges.cloudflare.com/", reconnect_time=8)
        time.sleep(12)
        info = sb.execute_script("""
        (function(){
            var c = document.querySelector('#turnstile-container');
            if (!c) return null;
            var r = c.getBoundingClientRect();
            return {x:r.x, y:r.y, w:r.width, h:r.height,
                    sx:window.screenX, sy:window.screenY,
                    innerH:window.innerHeight, outerH:window.outerHeight,
                    innerW:window.innerWidth, outerW:window.outerWidth};
        })()
        """)
        print("container:", json.dumps(info), flush=True)
        if info:
            import pyautogui
            cx = info["sx"] + (info["outerW"] - info["innerW"]) / 2.0
            cy = info["sy"] + (info["outerH"] - info["innerH"])
            wx = (info["w"] - 306) / 2.0
            px, py = int(cx + info["x"] + wx + 27), int(cy + info["y"] + 30)
            print("click at", px, py, flush=True)
            try: sb.disconnect()
            except Exception as e: print("disc err", e, flush=True)
            pyautogui.moveTo(px, py, 0.5)
            time.sleep(0.2)
            pyautogui.click(x=px, y=py)
            time.sleep(1)
            try: sb.reconnect(2)
            except Exception as e: print("reconn err", e, flush=True)
            for i in range(50):
                time.sleep(0.6)
                status = sb.execute_script("var e=document.querySelector('#turnstile-status'); return e?e.innerText:'';")
                if i and i % 8 == 0: print("status:", status, flush=True)
                if "verified" in (status or "").lower() or "success" in (status or "").lower():
                    print("SOLVED by status:", status, flush=True)
                    break
            else:
                print("not solved, status:", status, flush=True)
            try:
                logs = sb.driver.get_log("browser")
                for e in logs[-15:]:
                    print("LOG", e.get("level"), str(e.get("message"))[:400], flush=True)
            except Exception as e: print("log err", e, flush=True)
            try: sb.save_screenshot("/tmp/diag_final.png")
            except Exception: pass

if __name__ == "__main__":
    main()
