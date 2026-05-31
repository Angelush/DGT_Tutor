#!/usr/bin/env python3
"""Download sign images from Wikimedia Commons.

Reads build/signs/signs_raw.csv, resolves each filename via the MediaWiki API
(handles spelling variants / redirects), downloads to build/signs/img/.
Skips files already present. Writes signs_resolved.csv with the actual URL
+ local path, and signs_missing.csv for files that could not be resolved.
"""
import csv, json, pathlib, sys, time, urllib.parse, urllib.request, concurrent.futures

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "build/signs/signs_raw.csv"
IMG_DIR = ROOT / "build/signs/img"
RESOLVED = ROOT / "build/signs/signs_resolved.csv"
MISSING = ROOT / "build/signs/signs_missing.csv"
API = "https://commons.wikimedia.org/w/api.php"
UA = "DGT-Anki-Builder/1.0 (offline study deck; contact: local)"
IMG_DIR.mkdir(parents=True, exist_ok=True)

def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()

def resolve_filename(name):
    """Use Wikimedia API to get the real file URL for File:<name>. Returns (final_name, url) or (None, None)."""
    candidates = [name]
    # Try lowercase variants too
    if name != name.lower():
        candidates.append(name.lower())
    # Try with hyphens removed in code (some files use "p1" not "p-1")
    if "-" in name:
        candidates.append(name.replace("-", ""))
    for cand in candidates:
        title = f"File:{cand}"
        q = urllib.parse.urlencode({
            "action": "query", "titles": title,
            "prop": "imageinfo", "iiprop": "url",
            "redirects": "1", "format": "json"
        })
        try:
            data = json.loads(http_get(f"{API}?{q}"))
            pages = data.get("query", {}).get("pages", {})
            for _pid, page in pages.items():
                if page.get("missing") is not None:
                    continue
                ii = page.get("imageinfo")
                if ii:
                    return page["title"].removeprefix("File:"), ii[0]["url"]
        except Exception as e:
            print(f"  api error for {cand}: {e}", file=sys.stderr)
    return None, None

def download_one(row):
    code = row["codigo"]
    fname = row["wikimedia_filename"].strip()
    if not fname:
        return code, None, None, "empty"
    # Local file: use sanitized code as filename, preserve extension
    ext = "." + fname.rsplit(".", 1)[-1] if "." in fname else ".svg"
    safe_code = code.replace("/", "_").replace(" ", "_")
    local = IMG_DIR / f"{safe_code}{ext}"
    if local.exists() and local.stat().st_size > 0:
        return code, fname, str(local.relative_to(ROOT)), "cached"
    real_name, url = resolve_filename(fname)
    if not url:
        return code, fname, None, "not_found"
    try:
        blob = http_get(url)
        local.write_bytes(blob)
        return code, real_name, str(local.relative_to(ROOT)), "downloaded"
    except Exception as e:
        return code, fname, None, f"dl_error:{e}"

def main():
    rows = list(csv.DictReader(MANIFEST.open()))
    print(f"manifest rows: {len(rows)}")
    results = []
    # Parallel downloads, but cap to be polite (8)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for i, res in enumerate(ex.map(download_one, rows), 1):
            results.append(res)
            if i % 25 == 0 or i == len(rows):
                ok = sum(1 for r in results if r[3] in ("downloaded", "cached"))
                print(f"  [{i}/{len(rows)}] ok={ok}  last={res}")
    # Write outputs
    with RESOLVED.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["codigo", "wikimedia_filename_resolved", "local_path", "status"])
        for r in results:
            if r[3] in ("downloaded", "cached"):
                w.writerow(r)
    with MISSING.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["codigo", "wikimedia_filename_attempted", "status"])
        for r in results:
            if r[3] not in ("downloaded", "cached"):
                w.writerow([r[0], r[1], r[3]])
    ok = sum(1 for r in results if r[3] in ("downloaded", "cached"))
    print(f"\nDONE: {ok}/{len(results)} resolved.  missing={len(results)-ok}")

if __name__ == "__main__":
    main()
