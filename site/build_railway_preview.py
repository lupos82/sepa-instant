#!/usr/bin/env python3
"""Build a fail-closed, public-only Railway Website candidate."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import Request, urlopen

from verify_static_preview import verify, verified_status, PREVIEW_HEADERS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"
SOURCE = "https://sepa.cryptopocket.io/tools/data/v2/status.json"


def fetch_status():
    meta = json.loads((ROOT / "data/v2/meta.json").read_text())
    bundled = ROOT / "data/v2/status.json"
    # Release branches contain the status from the exact successful sync run.
    # Never substitute a network response for a malformed bundled status.
    if bundled.exists() or bundled.is_symlink():
        if bundled.is_symlink() or not bundled.is_file() or bundled.stat().st_size > 2_000_000:
            raise ValueError("Invalid bundled source status")
        verified_status(meta, json.loads(bundled.read_bytes()), datetime.now(timezone.utc))
        print("Using verified bundled source status", flush=True)
        return
    for attempt in range(10):
        try:
            request = Request(SOURCE, headers={"Cache-Control": "no-cache"})
            with urlopen(request, timeout=30) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ValueError("Source status is too large")
            verified_status(meta, json.loads(raw), datetime.now(timezone.utc))
            (ROOT / "data/v2/status.json").write_bytes(raw)
            return
        except (OSError, ValueError, KeyError, TypeError) as err:
            print(f"Source status not ready ({attempt + 1}/10): {err}", flush=True)
            if attempt == 9:
                raise
            time.sleep(15)


def main():
    if OUT.exists() or OUT.is_symlink():
        raise ValueError("Build output must not already exist")
    fetch_status()
    env = dict(os.environ, PUBLIC_BASE="https://cryptopocket.io", NOINDEX="1",
               OUT_DIR=str(OUT), SEPA_TOOLS_ROOT=str(ROOT))
    for key in ("EXTRA_HEAD_FILE", "EXTRA_BODY_END_FILE", "SEPA_PUBLISHED_BANKS_DIR",
                "SEPA_PUBLISHED_DATES_FILE", "CONTACT_URL"):
        env.pop(key, None)
    subprocess.run([sys.executable, str(ROOT / "site/build_site.py")],
                   env=env, check=True, cwd=ROOT)
    (OUT / "404.html").write_bytes((OUT / "tools/404.html").read_bytes())
    (OUT / "_headers").write_bytes(PREVIEW_HEADERS)
    result = verify(OUT, datetime.now(timezone.utc))
    print("RAILWAY_STATIC_PREVIEW_OK", json.dumps({
        k:v for k,v in result.items() if k != "entries"
    }), flush=True)


if __name__ == "__main__":
    main()
