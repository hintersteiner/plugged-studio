"""Startet Plugged Studio lokal und oeffnet den Browser. Ein Klick, fertig."""
import threading
import time
import webbrowser

import uvicorn

HOST = "127.0.0.1"
PORT = 8756
URL = f"http://{HOST}:{PORT}"


def open_browser():
    time.sleep(1.2)
    webbrowser.open(URL)


if __name__ == "__main__":
    print("=" * 46)
    print("  Plugged Studio - Producer Outreach")
    print(f"  Dashboard: {URL}")
    print("  Beenden: Fenster schliessen oder Strg+C")
    print("=" * 46)
    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("app.main:app", host=HOST, port=PORT, log_level="warning")
