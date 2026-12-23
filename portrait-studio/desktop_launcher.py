"""Native window around the local studio server.

    python desktop_launcher.py               # open the app
    python desktop_launcher.py --smoke-test  # open, wait for the page, close again
"""
import os
import sys
import threading
import time
import urllib.request

import webview

import app
import batch_processor

TITLE = "Portrait Studio Pro"


def wait_ready(url, seconds=60):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    end = time.time() + seconds
    while time.time() < end:
        try:
            with opener.open(url, timeout=2) as r:
                if r.status == 200:
                    return
        except OSError:
            time.sleep(.2)
    raise RuntimeError("The local server did not start.")


def main():
    smoke = "--smoke-test" in sys.argv
    demo, url = app.launch(block=False)          # server runs in a daemon thread on a free port
    wait_ready(url)
    print(f"ready {url}", flush=True)
    window = webview.create_window(TITLE, url, width=1440, height=900, min_size=(1100, 700))
    loaded = threading.Event()
    window.events.loaded += loaded.set
    result = {"ok": True}

    def auto_close():
        ok = loaded.wait(40)
        for _ in range(60):
            if ok and window.evaluate_js("!!document.querySelector('#stage button')"):
                break
            time.sleep(.5)
        else:
            ok = False
        result["ok"] = ok
        print("window rendered the interface" if ok else "window did not render", flush=True)
        window.destroy()

    try:
        webview.start(auto_close if smoke else None)     # returns on window close and on Cmd+Q
    finally:
        app.S.stop.set()
        batch_processor.CLEANED.close()
        demo.close()
        print("closed", flush=True)
        sys.stdout.flush()
        os._exit(0 if result["ok"] else 1)               # frees model memory at once, even mid-render


if __name__ == "__main__":
    main()
