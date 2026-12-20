#!/usr/bin/env python3
"""Check immutable image layers rather than Docker's injected container files."""
import json
import sys
import tarfile


def verify_image(path):
    count = 0
    with tarfile.open(path, "r:*") as outer:
        manifest = json.load(outer.extractfile("manifest.json"))
        if len(manifest) != 1:
            raise ValueError("Expected exactly one candidate image")
        config = json.load(outer.extractfile(manifest[0]["Config"]))
        if config.get("config", {}).get("Cmd") or config.get("config", {}).get("Entrypoint"):
            raise ValueError("Unexpected server command in static image")
        for layer in manifest[0]["Layers"]:
            with tarfile.open(fileobj=outer.extractfile(layer), mode="r|*") as inner:
                for m in inner:
                    name = m.name.removeprefix("./").rstrip("/")
                    if m.isdir() and (name in ("", "app", "app/dist") or name.startswith("app/dist/")):
                        continue
                    if not m.isfile() or not name.startswith("app/dist/") or any(p in ("", ".", "..") or p.startswith(".wh.") for p in name.split("/")):
                        raise ValueError("Unexpected immutable image layer entry: " + repr(m.name))
                    count += 1
    if count < 30_000:
        raise ValueError("Incomplete static image")
    print("STATIC_IMAGE_LAYER_CHECK_OK", count)


if __name__ == "__main__":
    verify_image(sys.argv[1])
