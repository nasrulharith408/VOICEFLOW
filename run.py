"""Start VoiceFlow and open it in your web browser.

Use Google Chrome or Microsoft Edge so that voice recognition works.
"""
import os
import threading
import webbrowser

from app import app

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    url = f"http://127.0.0.1:{port}/ivr"
    if not os.getenv("VOICEFLOW_NO_BROWSER"):
        threading.Timer(1.2, webbrowser.open, args=(url,)).start()
    print(f"VoiceFlow is running at {url}   (press Ctrl+C to stop)")
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
