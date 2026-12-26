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

def snap(sb, tag):
    info = sb.execute_script("""
    (function(){
        var w = document.querySelector('.cf-turnstile');
        var inp = document.querySelector('input[name="cf-turnstile-response"]');
        var ifr = document.querySelector('iframe');
        var r = ifr ? ifr.getBoundingClientRect() : null;
        var wr = w ? w.getBoundingClientRect() : null;
        return {
            url: location.href,
            title: document.title,
            widget: w ? w.outerHTML.slice(0, 600) : null,
            wrect: wr ? {x: wr.x, y: wr.y, w: wr.width, h: wr.height} : null,
            iframe_src: ifr ? ifr.src.slice(0, 200) : null,
            iframe_rect: r ? {x: r.x, y: r.y, w: r.width, h: r.height} : null,
            resp_len: inp ? (inp.value || '').length : -1,
            inner: window.innerHeight,
            outer: window.outerHeight,
            sx: window.screenX,
            sy: window.screenY,
            win_rect: (function(){ try { return {x: window.screenX, y: window.screenY, w: window.outerWidth, h: window.outerHeight}; } catch(e){ return null; } })()
        };
    })()
    """)
    print("[DIAG]", tag, json.dumps(info, ensure_ascii=False), flush=True)
    try:
        sb.save_screenshot(f"/tmp/diag_{tag}.png")
    except Exception as e:
        print("[DIAG] screenshot err", repr(e), flush=True)

def solved(sb):
    return sb.execute_script("""
    (function(){
        var i = document.querySelector('input[name="cf-turnstile-response"]');
        return !!(i && i.value && i.value.length > 20);
    })()
    """)

def inspect_iframe(sb, tag):
    try:
        sb.switch_to_frame("iframe")
        try:
            txt = sb.get_text("body")[:300]
        except Exception as e:
            txt = f"(text err {e})"
        try:
            src = sb.get_page_source()[:1200]
        except Exception as e:
            src = f"(src err {e})"
        print(f"[IFRAME:{tag}] text={txt!r}", flush=True)
        print(f"[IFRAME:{tag}] html={src!r}", flush=True)
    except Exception as e:
        print(f"[IFRAME:{tag}] switch err {e!r}", flush=True)
    finally:
        try: sb.switch_to.default_content()
        except Exception: pass

def main():
    IS_PROXY = os.environ.get("IS_PROXY", "false").lower() == "true"
    proxy = os.environ.get("PROXY_SERVER", "").strip() or "http://127.0.0.1:1081"
    kw = {"uc": True, "headless": False, "log_cdp_events": True}
    if IS_PROXY:
        kw["proxy"] = proxy
        print("🔗 proxy", proxy, flush=True)
    with SB(**kw) as sb:
        try:
            sb.open("https://api.ip.sb/ip")
            print("📍 IP:", (sb.get_text("body") or "").strip(), flush=True)
        except Exception as e:
            print("ip err", e, flush=True)
        # Cloudflare 官方检测页：判断是否被识别为自动化
        try:
            sb.uc_open_with_reconnect("https://debug.challenges.cloudflare.com/", reconnect_time=8)
            time.sleep(10)
            print("[DEBUGPAGE]", (sb.get_text("body") or "")[:2000].replace("\n", " | "), flush=True)
            try: sb.save_screenshot("/tmp/diag_debugpage.png")
            except Exception: pass
            print("[DEBUGPAGE_WEBDRIVER]", sb.execute_script("return navigator.webdriver"), flush=True)
            print("[DEBUGPAGE_UADATA]", sb.execute_script("return navigator.userAgentData ? JSON.stringify(navigator.userAgentData.brands) : null"), flush=True)
            # 点击检测页上的 Turnstile 复选框，看通用 sitekey 能否通过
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
            print("[DEBUG_WIDGET]", json.dumps(info, ensure_ascii=False), flush=True)
            if info:
                import pyautogui
                cx = info["sx"] + (info["outerW"] - info["innerW"]) / 2.0
                cy = info["sy"] + (info["outerH"] - info["innerH"])
                px, py = int(cx + info["x"] + 27), int(cy + info["y"] + 30)
                print("[DEBUG_CLICK]", px, py, flush=True)
                try: sb.disconnect()
                except Exception as e: print("disc err", e, flush=True)
                pyautogui.moveTo(px, py, 0.5)
                pyautogui.click(x=px, y=py)
                time.sleep(1)
                try: sb.reconnect(2)
                except Exception as e: print("reconn err", e, flush=True)
                for _ in range(50):
                    time.sleep(0.8)
                    ok = sb.execute_script("""
                        var i=document.querySelector('input[name=\"cf-turnstile-response\"]');
                        return !!(i && i.value && i.value.length > 20);
                    """)
                    if ok:
                        print("[DEBUG_SOLVED] Yes", flush=True)
                        break
                else:
                    print("[DEBUG_SOLVED] No", flush=True)
                try:
                    logs = sb.driver.get_log("browser")
                    print("[DEBUG_BROWSERLOG_COUNT]", len(logs), flush=True)
                    for e in logs[-10:]: print("  ", e.get("level"), str(e.get("message"))[:300], flush=True)
                except Exception as e: print("log err", e, flush=True)
            # 滚到底部并抓取 shadow DOM 文本
            for i in range(8):
                sb.execute_script("window.scrollBy(0, 700)")
                time.sleep(1)
            time.sleep(2)
            try: sb.save_screenshot("/tmp/diag_debugpage_bottom.png")
            except Exception: pass
        except Exception as e:
            print("[DEBUGPAGE] err", repr(e), flush=True)
        return

        print("🌐 open login", flush=True)
        sb.uc_open_with_reconnect(BASE_URL + "/auth/login", reconnect_time=8)
        time.sleep(8)
        print("UA:", sb.execute_script("return navigator.userAgent"), flush=True)
        print("webdriver:", sb.execute_script("return navigator.webdriver"), flush=True)
        fill(sb, 'input[type="email"]', EMAIL)
        time.sleep(1)
        fill(sb, 'input[type="password"]', PASSWORD)
        time.sleep(3)
        for i in range(15):
            if sb.execute_script("return !!document.querySelector('input[name=\"cf-turnstile-response\"]')"):
                print("✅ response input found at", i, flush=True)
                break
            time.sleep(1)
        snap(sb, "00_before")

        # 0) 新版 Turnstile 渲染在 shadow DOM 里，页面级 querySelector 找不到 iframe，
        #    直接按 widget 容器坐标点击左侧复选框
        info = sb.execute_script("""
        (function(){
            var w = document.querySelector('.cf-turnstile');
            if (!w) return null;
            var r = w.getBoundingClientRect();
            var inner = w.querySelector('div');
            return {
                x: r.x, y: r.y, w: r.width, h: r.height,
                sx: window.screenX, sy: window.screenY,
                innerH: window.innerHeight, outerH: window.outerHeight,
                innerW: window.innerWidth, outerW: window.outerWidth,
                dpr: window.devicePixelRatio || 1,
                widgetShadow: !!w.shadowRoot,
                innerShadow: !!(inner && inner.shadowRoot)
            };
        })()
        """)
        print("[WIDGET]", json.dumps(info, ensure_ascii=False), flush=True)
        if info:
            import pyautogui
            print("has disconnect:", hasattr(sb, "disconnect"), "has reconnect:", hasattr(sb, "reconnect"), flush=True)
            content_x = info["sx"] + (info["outerW"] - info["innerW"]) / 2.0
            content_y = info["sy"] + (info["outerH"] - info["innerH"])
            for dx, dy in [(27, 30)]:
                px = int(content_x + info["x"] + dx)
                py = int(content_y + info["y"] + dy)
                print("click widget checkbox (disconnected) at", px, py, flush=True)
                try:
                    sb.disconnect()
                except Exception as e:
                    print("disconnect EXC", repr(e), flush=True)
                pyautogui.moveTo(px, py, 0.5)
                time.sleep(0.25)
                pyautogui.click(x=px, y=py)
                time.sleep(1.0)
                try:
                    sb.reconnect(2)
                except Exception as e:
                    print("reconnect EXC", repr(e), flush=True)
                    time.sleep(2)
                for i in range(90):
                    time.sleep(0.5)
                    if solved(sb):
                        break
                    if i and i % 10 == 0:
                        print("  waiting... %.0fs" % (i * 0.5), flush=True)
                if solved(sb):
                    print("✅ solved by disconnected widget click", dx, dy, flush=True)
                    break
                snap(sb, f"00_widget_{dx}_{dy}")
        print("FINAL solved:", solved(sb), flush=True)

        # 版本/UA 一致性
        try:
            print("[VERSION]", json.dumps(sb.driver.execute_cdp_cmd("Browser.getVersion", {}), ensure_ascii=False), flush=True)
            print("[UADATA]", json.dumps(sb.execute_script("return navigator.userAgentData ? {brands: navigator.userAgentData.brands, platform: navigator.userAgentData.platform, mobile: navigator.userAgentData.mobile} : null"), ensure_ascii=False), flush=True)
        except Exception as e:
            print("[VERSION] err", repr(e), flush=True)

        # 网络请求失败记录
        try:
            plogs = sb.driver.get_log("performance")
            req_map = {}
            failures = []
            bad_resp = []
            for e in plogs:
                try:
                    msg = json.loads(e.get("message", "{}")).get("message", {})
                except Exception:
                    continue
                m = msg.get("method")
                p = msg.get("params", {})
                if m == "Network.requestWillBeSent":
                    req_map[p.get("requestId")] = p.get("request", {}).get("url", "")
                elif m == "Network.loadingFailed":
                    url = req_map.get(p.get("requestId"), "")
                    failures.append({"url": url[:160], "err": p.get("errorText"), "blocked": p.get("blockedReason"), "type": p.get("type")})
                elif m == "Network.responseReceived":
                    resp = p.get("response", {})
                    if resp.get("status", 0) >= 400:
                        bad_resp.append({"url": resp.get("url", "")[:160], "status": resp.get("status")})
            print("[NET_FAILURES]", json.dumps(failures[-20:], ensure_ascii=False), flush=True)
            print("[NET_BAD]", json.dumps(bad_resp[-20:], ensure_ascii=False), flush=True)
        except Exception as e:
            print("[NET] err", repr(e), flush=True)

        # 浏览器控制台日志
        try:
            logs = sb.driver.get_log("browser")
            print("[BROWSERLOGS]", len(logs), flush=True)
            for e in logs[-40:]:
                print("  ", e.get("level"), str(e.get("message"))[:400], flush=True)
        except Exception as e:
            print("[BROWSERLOGS] err", repr(e), flush=True)

        # CDP pierce 查看 closed shadow DOM 里的 iframe / 错误码
        try:
            doc = sb.driver.execute_cdp_cmd("DOM.getDocument", {"depth": -1, "pierce": True})
            found = []
            def walk(n, path=""):
                if not isinstance(n, dict): return
                nm = n.get("nodeName") or ""
                attrs = n.get("attributes") or []
                amap = {attrs[i]: attrs[i+1] for i in range(0, len(attrs)-1, 2)}
                if nm.upper() == "IFRAME":
                    found.append({"depth": path, "attrs": {k: v[:200] for k, v in amap.items() if k in ("src","title","id","name","style")}})
                for ch in n.get("children") or []:
                    walk(ch, path + ">")
                for sr in n.get("shadowRoots") or []:
                    walk(sr, path + ">shadow")
            walk(doc.get("root"))
            print("[CDP_IFRAMES]", json.dumps(found, ensure_ascii=False), flush=True)
        except Exception as e:
            print("[CDP] err", repr(e), flush=True)
        return

        inspect_iframe(sb, "before")

        # 1) 当前脚本使用的点击方法
        for i in range(2):
            print("== uc_gui_click_captcha try", i, flush=True)
            try:
                ret = sb.uc_gui_click_captcha()
                print("   returned", ret, flush=True)
            except Exception as e:
                print("   EXC", repr(e), flush=True)
            for _ in range(16):
                time.sleep(0.5)
                if solved(sb):
                    print("✅ solved after uc_gui_click_captcha", flush=True)
                    break
            if solved(sb): break
            snap(sb, f"01_after_captcha_{i}")
        if not solved(sb):
            inspect_iframe(sb, "after_click")

        # 2) 直接按 iframe 坐标点击复选框
        if not solved(sb):
            try:
                rect = sb.execute_script("""
                    var f=document.querySelector('iframe');
                    if(!f) return null;
                    var r=f.getBoundingClientRect();
                    return {x:r.x,y:r.y,w:r.width,h:r.height,
                            innerH:window.innerHeight,
                            outerH:window.outerHeight,
                            sx:window.screenX,sy:window.screenY};
                """)
                print("rect for manual click:", rect, flush=True)
                import pyautogui
                if rect:
                    # browser chrome top offset
                    top = max(0, rect["outerH"] - rect["innerH"])
                    x = rect["sx"] + rect["x"] + 30
                    y = rect["sy"] + top + rect["y"] + 30
                    print("manual click at", x, y, flush=True)
                    pyautogui.moveTo(x, y, 0.5)
                    time.sleep(0.2)
                    pyautogui.click(x=x, y=y)
                    time.sleep(8)
                    snap(sb, "02_manual_click")
            except Exception as e:
                print("manual click EXC", repr(e), flush=True)

        # 3) 尝试 uc_gui_click_cf(retry=True)
        if not solved(sb):
            try:
                print("== uc_gui_click_captcha(retry=True)", flush=True)
                sb.uc_gui_click_captcha(retry=True)
                time.sleep(8)
                snap(sb, "03_retry")
            except Exception as e:
                print("retry EXC", repr(e), flush=True)

        print("FINAL solved:", solved(sb), flush=True)
        print("FINAL resp:", sb.execute_script("var i=document.querySelector('input[name=\"cf-turnstile-response\"]'); return i?(i.value||'').slice(0,40):'NOINPUT';"), flush=True)
        try:
            sb.save_screenshot("/tmp/diag_final.png")
        except Exception: pass

if __name__ == "__main__":
    main()
