"""Keep Streamlit Community Cloud apps awake.

Community Cloud puts an app to sleep after about 12 hours without a real visit.
A plain HTTP ping does not count, so this opens each app in a headless browser,
clicks "Yes, get this app back up!" if the app is asleep, and waits until the
app itself has rendered.

Usage: python scripts/keep_awake.py https://retro-intake-kp.streamlit.app [--also url url ...]

URLs before --also must load or the run fails. URLs after --also are visited too (other portfolio apps), but a
problem with one of them is only reported, so it never fails this repository's run.
"""
import sys
import time

from playwright.sync_api import sync_playwright

WAKE_TEXT = "get this app back up"
READY_SELECTOR = '[data-testid="stSidebar"], [data-testid="stAppViewContainer"]'


def _slug(url):
    return url.split("//")[-1].split(".")[0]


def find_ready(page):
    for frame in page.frames:
        try:
            if frame.query_selector(READY_SELECTOR):
                return True
        except Exception:
            pass
    return False


def app_error(page):
    """Return the text of an uncaught exception the app is showing, if any."""
    for frame in page.frames:
        try:
            el = frame.query_selector('[data-testid="stException"]')  # a crash, not an st.error an app shows on purpose
            if el:
                return el.inner_text()[:500]
        except Exception:
            pass
    return None


def page_title(page):
    """The app's first heading, to confirm which version is live."""
    for frame in page.frames:
        try:
            if frame.query_selector(READY_SELECTOR):
                h = frame.query_selector("h1")
                return h.inner_text().strip()[:80] if h else "?"
        except Exception:
            pass
    return "?"


def click_wake(page):
    for frame in page.frames:
        try:
            btn = frame.get_by_role("button", name=lambda n: n and WAKE_TEXT in n.lower())
            if btn.count():
                btn.first.click()
                return True
        except Exception:
            try:
                el = frame.get_by_text(WAKE_TEXT, exact=False)
                if el.count():
                    el.first.click()
                    return True
            except Exception:
                pass
    return False


def visit_all(browser, urls, timeout_s=360):
    """Open every app at once, wake any that sleep, and wait until each has rendered (or time runs out).

    Waking apps in parallel keeps a run to a few minutes even when many apps were asleep."""
    pages = {}
    for url in urls:
        try:
            pg = browser.new_page()
            pg.goto(url, wait_until="domcontentloaded", timeout=120_000)
            pages[url] = {"page": pg, "woke": False, "done": None}
        except Exception as exc:
            print(f"ERROR {url}  {exc}")
            pages[url] = {"page": None, "woke": False, "done": False}
    start = time.time()
    while time.time() - start < timeout_s and any(v["done"] is None for v in pages.values()):
        for url, v in pages.items():
            if v["done"] is not None:
                continue
            page = v["page"]
            try:
                if find_ready(page):
                    page.wait_for_timeout(8_000)  # let the page finish rendering before the proof screenshot
                    err = app_error(page)
                    page.screenshot(path=f"keep_awake_{_slug(url)}.png", full_page=True)
                    if err:
                        print(f"FAIL  {url}  app shows an error: {err}")
                        v["done"] = False
                    else:
                        print(f"OK    {url}  ({'woken up' if v['woke'] else 'already awake'}, {time.time() - start:.0f}s)  "
                              f"page title: {page_title(page)}")
                        v["done"] = True
                elif not v["woke"] and click_wake(page):
                    v["woke"] = True
                    print(f"SLEEP {url}  clicked wake button")
            except Exception as exc:
                print(f"ERROR {url}  {exc}")
                v["done"] = False
        time.sleep(3)
    for url, v in pages.items():
        if v["done"] is None:
            print(f"FAIL  {url}  app did not render within {timeout_s}s")
            try:
                v["page"].screenshot(path=f"keep_awake_FAILED_{_slug(url)}.png", full_page=True)
            except Exception:
                pass
            v["done"] = False
    return {url: v["done"] for url, v in pages.items()}


def main(args):
    required = args[:args.index("--also")] if "--also" in args else args
    optional = args[args.index("--also") + 1:] if "--also" in args else []
    required = required or ["https://retro-intake-kp.streamlit.app"]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        results = visit_all(browser, required + optional)
        browser.close()
    ok = all(results[u] for u in required)
    warnings = [u for u in optional if not results[u]]
    for url in warnings:
        print(f"::warning::{url} did not load; check it on share.streamlit.io")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
