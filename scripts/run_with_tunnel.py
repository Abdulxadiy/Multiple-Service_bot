#!/usr/bin/env python3
"""
scripts/run_with_tunnel.py
Kompyuteringizda domensiz, bepul HTTPS tunnel orqali Bot va Mini Appni bir zumda ishga tushiruvchi yordamchi skript.
"""
import os
import sys
import re
import time
import signal
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
os.chdir(BASE_DIR)

def start_tunnel(port: int = 8080):
    print(f"🚀 Bepul HTTPS tunnel ulanmoqda (Port: {port})...")
    proc = subprocess.Popen(
        ["npx", "localtunnel", "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True
    )

    url = None
    start_time = time.time()
    while time.time() - start_time < 20:
        line = proc.stdout.readline()
        if not line:
            break
        match = re.search(r"https://[a-zA-Z0-9.-]+\.loca\.lt", line)
        if match:
            url = match.group(0)
            break

    if not url:
        proc.terminate()
        print("❌ Tunnel yaratishda vaqt tugadi. Internet aloqasini tekshiring.")
        return None, None

    return proc, url

def main():
    port = int(os.getenv("API_PORT", os.getenv("PORT", 8080)))
    tunnel_proc, tunnel_url = start_tunnel(port)

    if not tunnel_url:
        sys.exit(1)

    print("\n" + "=" * 65)
    print(f"✨ Mini App uchun bepul HTTPS havola tayyor!")
    print(f"🌐 Mini App URL: {tunnel_url}")
    print("=" * 65 + "\n")

    os.environ["MINI_APP_URL"] = tunnel_url

    # Botni ishga tushirish
    try:
        import asyncio
        from main import main as bot_main
        asyncio.run(bot_main())
    except (KeyboardInterrupt, SystemExit):
        print("\nBot to'xtatildi.")
    finally:
        if tunnel_proc:
            tunnel_proc.terminate()
            print("Tunnel yopildi.")

if __name__ == "__main__":
    main()
