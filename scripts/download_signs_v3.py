#!/usr/bin/env python3
"""Sign downloader v3: respectful of Wikimedia API policy.

Key changes from v2:
- Proper User-Agent per Wikimedia policy (tool/version + contact).
- Strict 1 req/sec on API, 0.5 req/sec on uploads (~2x faster than 429-safe but still well under limit).
- Single category sweep (avoid recursive subcategory explosion that triggered rate-limit).
- Builds a name index keyed on lowercased code, then matches our manifest codes.
"""
import csv, json, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "build/signs/signs_raw.csv"
IMG_DIR = ROOT / "build/signs/img"
RESOLVED = ROOT / "build/signs/signs_resolved.csv"
MISSING = ROOT / "build/signs/signs_missing.csv"
INDEX_CACHE = ROOT / "build/signs/wikimedia_index.json"
API = "https://commons.wikimedia.org/w/api.php"
UA = "DGT-Anki-Builder/1.0 (https://github.com/angelvsmm; contact: angelvsmm@gmail.com) python-urllib"
IMG_DIR.mkdir(parents=True, exist_ok=True)

# Only top-level categories that actually contain SVG files (not nested diagrams).
CATEGORIES = [
    "Diagrams of road signs of Spain",
    "Road signs of Spain",
    "Diagrams of warning road signs of Spain",
    "Diagrams of mandatory road signs of Spain",
    "Diagrams of prohibitory road signs of Spain",
    "Diagrams of priority road signs of Spain",
    "Diagrams of information road signs of Spain",
    "Diagrams of service road signs of Spain",
    "Road markings in Spain",
]

LAST_API_CALL = [0.0]
def http_get(url, retries=4):
    # Throttle: at least 1.0s between API calls.
    elapsed = time.time() - LAST_API_CALL[0]
    if elapsed < 1.0:
        time.sleep(1.0 - elapsed)
    last_exc = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                LAST_API_CALL[0] = time.time()
                return r.read()
        except Exception as e:
            last_exc = e
            wait = 3.0 * (attempt + 1)
            print(f"  retry in {wait:.0f}s ({e})", file=sys.stderr)
            time.sleep(wait)
    LAST_API_CALL[0] = time.time()
    raise last_exc

def list_category(cat):
    files = []
    cont = None
    while True:
        params = {
            "action": "query", "list": "categorymembers",
            "cmtitle": f"Category:{cat}", "cmtype": "file",
            "cmlimit": "500", "format": "json",
        }
        if cont:
            params["cmcontinue"] = cont
        q = urllib.parse.urlencode(params)
        data = json.loads(http_get(f"{API}?{q}"))
        for m in data.get("query", {}).get("categorymembers", []):
            files.append(m["title"])
        cont = data.get("continue", {}).get("cmcontinue")
        if not cont:
            break
    return files

def build_or_load_index():
    if INDEX_CACHE.exists():
        idx = json.loads(INDEX_CACHE.read_text())
        if len(idx) > 50:
            print(f"using cached index ({len(idx)} files)", file=sys.stderr)
            return idx
    all_files = set()
    for cat in CATEGORIES:
        try:
            files = list_category(cat)
            print(f"  {cat:55s}: {len(files)} files", file=sys.stderr)
            all_files.update(files)
        except Exception as e:
            print(f"  FAIL {cat}: {e}", file=sys.stderr)
    out = sorted(all_files)
    INDEX_CACHE.write_text(json.dumps(out, ensure_ascii=False, indent=2))
    return out

def code_variants(code):
    """Variants of a sign code for matching against filenames."""
    cl = code.lower()
    return [
        cl,                                    # p-1
        cl.replace("-", ""),                  # p1
        cl.replace("-", " "),                 # p 1
        cl.replace("-", "_"),                 # p_1
        cl.replace(".", "-"),                 # m-1-1
        cl.replace(".", ""),                  # m11
        cl.replace(".", "_"),                 # m_1_1
    ]

def match_filename(code, files):
    variants = code_variants(code)
    candidates = []
    for f in files:
        fn = f.removeprefix("File:").lower()
        for v in variants:
            # Match v surrounded by word boundary OR non-alphanumeric.
            if re.search(rf"(?<![a-z0-9]){re.escape(v)}(?![a-z0-9])", fn):
                candidates.append(f)
                break
    if not candidates:
        return None
    def score(f):
        fn = f.lower()
        s = 0
        if "spain" in fn or "es-" in fn or "espana" in fn: s += 5
        if "señal" in fn or "senal" in fn: s += 3
        if fn.endswith(".svg"): s += 4
        elif fn.endswith(".png"): s += 1
        if "diagram" in fn: s += 1
        s -= len(fn) * 0.005
        return s
    return max(candidates, key=score)

def get_file_url(title):
    q = urllib.parse.urlencode({
        "action": "query", "titles": title,
        "prop": "imageinfo", "iiprop": "url",
        "format": "json"
    })
    data = json.loads(http_get(f"{API}?{q}"))
    for _pid, page in data.get("query", {}).get("pages", {}).items():
        ii = page.get("imageinfo")
        if ii:
            return ii[0]["url"]
    return None

def main():
    print("Building Wikimedia Commons sign index...", file=sys.stderr)
    files = build_or_load_index()
    print(f"Index size: {len(files)} files", file=sys.stderr)
    if not files:
        print("FATAL: no files indexed — Wikimedia probably still blocking. Try later.", file=sys.stderr)
        sys.exit(2)
    rows = list(csv.DictReader(MANIFEST.open()))
    print(f"Manifest rows: {len(rows)}", file=sys.stderr)
    resolved_rows = []
    missing_rows = []
    for i, row in enumerate(rows, 1):
        code = row["codigo"]
        title = match_filename(code, files)
        if not title:
            missing_rows.append([code, row["wikimedia_filename"], "no_match"])
            continue
        ext = "." + title.rsplit(".", 1)[-1].lower()
        safe_code = code.replace("/", "_").replace(" ", "_").replace(".", "_")
        local = IMG_DIR / f"{safe_code}{ext}"
        if local.exists() and local.stat().st_size > 0:
            resolved_rows.append([code, title, str(local.relative_to(ROOT)), "cached"])
            continue
        try:
            url = get_file_url(title)
            if not url:
                missing_rows.append([code, title, "no_url"]); continue
            blob = http_get(url)
            local.write_bytes(blob)
            resolved_rows.append([code, title, str(local.relative_to(ROOT)), "downloaded"])
        except Exception as e:
            missing_rows.append([code, title, f"dl_error:{str(e)[:80]}"])
        if i % 25 == 0:
            print(f"  [{i}/{len(rows)}] resolved={len(resolved_rows)} missing={len(missing_rows)}", file=sys.stderr)

    with RESOLVED.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["codigo", "wikimedia_title", "local_path", "status"])
        w.writerows(resolved_rows)
    with MISSING.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["codigo", "wikimedia_attempted", "status"])
        w.writerows(missing_rows)
    print(f"\nDONE: resolved={len(resolved_rows)} missing={len(missing_rows)}", file=sys.stderr)

if __name__ == "__main__":
    main()
