"""A new date in one source must not rewrite every bank page.

Static hosts upload by content hash. A site-wide date in the footer of the
~35,000 detail pages turned small data updates into complete re-uploads.
"""
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from build_fixture_dataset import build

def generate(data_root, out):
    env = dict(os.environ, SEPA_TOOLS_ROOT=str(data_root), OUT_DIR=str(out), NOINDEX="1")
    subprocess.run([sys.executable, str(ROOT / "site/build_site.py")], env=env, check=True,
                   cwd=ROOT, stdout=subprocess.DEVNULL)
    pages = out / "tools"
    return {p.relative_to(pages).as_posix(): p.read_bytes() for p in pages.rglob("index.html")}


def test_source_date_change_leaves_detail_pages_identical(tmp_path):
    data_root = tmp_path / "root"
    build(str(data_root))
    before = generate(data_root, tmp_path / "before")
    meta_path = data_root / "data/v2/meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["sources"]["ecb_mfi"]["last_change"] = "2099-12-28"
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    after = generate(data_root, tmp_path / "after")

    assert before.keys() == after.keys()
    codes = {c.lower() for f in (data_root / "data/v2/banks").glob("*.json")
             for c in json.loads(f.read_text(encoding="utf-8"))["codes"]}
    banks = [p for p in before if re.match(r"(es/banco|en/bank)/[^/]+/index\.html$", p)]
    by_code = [p for p in before if p.startswith(("es/codigo-banco/", "en/bank-code-lookup/"))
               and p.count("/") == 4 and p.split("/")[3] in codes]
    assert banks and by_code
    detail = banks + by_code
    assert [p for p in detail if before[p] != after[p]] == []
    # The date is still published where it is a single page.
    assert before["en/index.html"] != after["en/index.html"]
    # The year would otherwise rewrite every page each 1 January.
    assert not [p for p in detail if re.search(rb"\xc2\xa9 20\d\d", after[p])]


def test_bank_code_titles_start_with_the_bank_name(tmp_path):
    data_root = tmp_path / "root"
    build(str(data_root))
    pages = generate(data_root, tmp_path / "out")
    catalog = json.loads((data_root / "data/v2/banks/ES.json").read_text(encoding="utf-8"))["codes"]
    code, bank = next((c, b["n"]) for c, b in catalog.items())
    page = next(p for n, p in pages.items() if n.startswith("es/codigo-banco/") and n.endswith(f"/{code}/index.html"))
    title = html.unescape(re.search(r"<title>([^<]+)", page.decode()).group(1))
    assert title.startswith(bank + ": ") and code in title
