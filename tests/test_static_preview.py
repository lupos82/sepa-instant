from datetime import datetime, timezone
from pathlib import Path
import json
import sys
import unittest
import tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"site"))
from verify_static_preview import verify, PREVIEW_HEADERS, MAX_FILE_BYTES
import build_railway_preview as railway_build

NOW=datetime(2026,12,20,12,tzinfo=timezone.utc)

def fixture(root):
    for path in ["tools/index.html","tools/es/index.html","tools/en/index.html","tools/404.html","404.html"]:
        p=root/path;p.parent.mkdir(parents=True,exist_ok=True)
        route="/tools/en/" if path=="tools/index.html" else "/"+path.removesuffix("index.html")
        p.write_text('<meta name="robots" content="noindex,follow"><link rel="canonical" href="https://cryptopocket.io'+route+'">')
    for path in ["tools/assets/site.js","tools/assets/sepa-engine.js","tools/sitemap.xml"]:
        p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text("test")
    data=root/"tools/data/v2";data.mkdir(parents=True)
    version="a"*16
    (data/"meta.json").write_text(json.dumps({"data_version":version}))
    (data/"status.json").write_text(json.dumps({"data_version":version,"checked":"2026-12-20T11:00:00Z","sources":{"epc":{"status":"unchanged","error":""}}}))

class PreviewTests(unittest.TestCase):
    def test_bundled_status_is_authoritative(self):
        for corrupt in (False, True):
            with self.subTest(corrupt=corrupt), tempfile.TemporaryDirectory() as d:
                root=Path(d)
                data=root/"data/v2";data.mkdir(parents=True)
                version="a"*16
                (data/"meta.json").write_text(json.dumps({"data_version":version}))
                status={"data_version":version,"checked":datetime.now(timezone.utc).isoformat(),
                        "sources":{"epc":{"status":"error" if corrupt else "unchanged"}}}
                (data/"status.json").write_text(json.dumps(status))
                with patch.object(railway_build,"ROOT",root), patch.object(railway_build,"urlopen") as network:
                    if corrupt:
                        with self.assertRaises(ValueError): railway_build.fetch_status()
                    else: railway_build.fetch_status()
                    network.assert_not_called()

    def test_complete_preview(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);fixture(root)
            r=verify(root,NOW,min_pages=2)
            self.assertTrue(r["noindex"])
            self.assertEqual(r["localized_pages"],2)
            self.assertEqual(r["files"],10)
            self.assertEqual(len({e["path"] for e in r["entries"]}),10)

    def test_railway_headers_and_file_limit(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);fixture(root)
            (root/"_headers").write_bytes(PREVIEW_HEADERS)
            self.assertEqual(verify(root,NOW,min_pages=2)["files"],11)
            (root/"_headers").write_text("/*\n  X-Robots-Tag: index\n")
            with self.assertRaises(ValueError):verify(root,NOW,min_pages=2)
            (root/"_headers").write_bytes(PREVIEW_HEADERS)
            with (root/"tools/oversize.dat").open("wb") as f:
                f.truncate(MAX_FILE_BYTES+1)
            with self.assertRaises(ValueError):verify(root,NOW,min_pages=2)

    def test_fail_closed(self):
        for change in ("noindex","canonical","symlink","stale","blocked","version"):
            with self.subTest(change=change),tempfile.TemporaryDirectory() as d:
                root=Path(d);fixture(root)
                p=root/"tools/es/index.html"
                if change=="noindex":p.write_text(p.read_text().replace("noindex,follow","index,follow"))
                elif change=="canonical":p.write_text(p.read_text().replace("cryptopocket.io","wrong.invalid"))
                elif change=="symlink": (root/"tools/unsafe").symlink_to(p)
                else:
                    status=root/"tools/data/v2/status.json"
                    value=json.loads(status.read_text())
                    if change=="stale":value["checked"]="2026-12-17T12:00:00Z"
                    elif change=="blocked":value["sources"]["epc"]["status"]="blocked"
                    else:value["data_version"]="b"*16
                    status.write_text(json.dumps(value))
                with self.assertRaises(ValueError):verify(root,NOW,min_pages=2)

if __name__=="__main__":
    unittest.main()
