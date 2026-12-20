#!/usr/bin/env python3
"""Verify a portable SEPA static preview; no network or publication."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re

MAX_FILES = 100_000
MAX_BYTES = 1_000_000_000
MAX_FILE_BYTES = 25 * 1024 * 1024
PREVIEW_HEADERS = b"/*\n  X-Robots-Tag: noindex, follow\n"
NOINDEX = re.compile(rb'<meta\s+name="robots"\s+content="noindex(?:,follow)?">', re.I)
CANONICAL = re.compile(rb'<link\s+rel="canonical"\s+href="([^"]+)">')
BASE = b"https://cryptopocket.io/tools/"

def verified_status(meta, status, now):
    version = meta.get("data_version")
    if not isinstance(version, str) or not re.fullmatch(r"[a-f0-9]{16}", version) or status.get("data_version") != version:
        raise ValueError("Source status and metadata do not match")
    checked = datetime.fromisoformat(status["checked"].replace("Z", "+00:00"))
    if checked.tzinfo is None or not -timedelta(minutes=5) <= now-checked <= timedelta(hours=36):
        raise ValueError("Source check not fresh")
    sources = status.get("sources")
    if not isinstance(sources, dict) or not sources or any(
        not isinstance(row, dict) or row.get("status") not in ("updated","unchanged") or row.get("error")
        for row in sources.values()):
        raise ValueError("Source checks not explicitly successful")
    return version

def verify(root, now, min_pages=30_000):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid preview root")
    tools = root/"tools"
    if tools.is_symlink() or not tools.is_dir():
        raise ValueError("Missing Tools tree")
    entries = []
    count = total = pages = 0
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("Symlink in export")
        if p.is_dir():
            continue
        rel = p.relative_to(root).as_posix()
        if not p.is_file() or not (rel.startswith("tools/") or rel in {"404.html", "_headers"}) or any(x.startswith(".") for x in rel.split("/")):
            raise ValueError("Unexpected export path")
        size = p.stat().st_size
        count += 1
        total += size
        if count>MAX_FILES or total>MAX_BYTES or size>MAX_FILE_BYTES:
            raise ValueError("Export exceeds tested package bounds")
        body = p.read_bytes()
        if rel == "_headers" and body != PREVIEW_HEADERS:
            raise ValueError("Unexpected preview security headers")
        if p.suffix.lower()==".html":
            if not NOINDEX.search(body):
                raise ValueError("Indexable preview page: "+rel)
            if p.name!="404.html":
                canonical = CANONICAL.findall(body)
                if len(canonical)!=1 or not canonical[0].startswith(BASE):
                    raise ValueError("Noncorporate preview canonical: "+rel)
            if rel.startswith(("tools/es/","tools/en/")) and p.name=="index.html":
                pages+=1
                expected=b"https://cryptopocket.io/"+rel.removesuffix("index.html").encode()
                if canonical[0]!=expected:
                    raise ValueError("Canonical mismatch: "+rel)
        entries.append({"path":rel,"size_bytes":size,"sha256":hashlib.sha256(body).hexdigest()})
    required = {"tools/index.html","tools/404.html","404.html","tools/es/index.html","tools/en/index.html",
                "tools/data/v2/status.json","tools/data/v2/meta.json","tools/assets/site.js",
                "tools/assets/sepa-engine.js","tools/sitemap.xml"}
    if not required <= {e["path"] for e in entries} or pages<min_pages:
        raise ValueError("Incomplete static export")
    data = tools/"data/v2"
    version = verified_status(json.loads((data/"meta.json").read_text()),json.loads((data/"status.json").read_text()),now)
    return {"data_version":version,"files":count,"bytes":total,"localized_pages":pages,"noindex":True,"entries":entries}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--manifest",type=Path,required=True)
    arg=parser.parse_args()
    result=verify(arg.root,datetime.now(timezone.utc))
    arg.manifest.write_text(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
    print("STATIC_PREVIEW_OK",json.dumps({k:v for k,v in result.items() if k!="entries"}))

if __name__=="__main__":
    main()
