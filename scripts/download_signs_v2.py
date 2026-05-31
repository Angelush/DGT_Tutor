#!/usr/bin/env python3
"""Better sign downloader: enumerate Wikimedia Commons categories first,
then match our codes to actual filenames.

Strategy:
  1. List all files in "Category:Road signs of Spain" + relevant subcats.
  2. Build a name index keyed on the sign code (P-1, R-101, ...).
  3. Match each row of signs_raw.csv to the best filename.
  4. Download serially with 0.3s delay (polite, avoids 429).
"""
import csv, json, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "build/signs/signs_raw.csv"
IMG_DIR = ROOT / "build/signs/img"
RESOLVED = ROOT / "build/signs/signs_resolved.csv"
MISSING = ROOT / "build/signs/signs_missing.csv"
INDEX_CACHE = ROOT / "build/signs/wikimedia_index.json"
API = "https://commons.wikimedia.org/w/api.php"
UA = "DGT-Anki-Builder/1.0 (offline study deck)"
IMG_DIR.mkdir(parents=True, exist_ok=True)

CATEGORIES = [
    "Diagrams of road signs of Spain",
    "Road signs of Spain",
    "Warning road signs in Spain",
    "Mandatory road signs in Spain",
    "Prohibitory road signs in Spain",
    "Priority road signs in Spain",
    "Information road signs in Spain",
    "Road markings in Spain",
]

def http_get(url, retries=4):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:
            last = e
            wait = 1.5 * (attempt + 1)
            print(f"  retry in {wait}s ({e})", file=sys.stderr)
            time.sleep(wait)
    raise last

def list_category(cat):
    """List all File: titles in a category (paginating)."""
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
        time.sleep(0.3)
    return files

def list_subcategories(cat):
    """List sub-categories one level deep."""
    params = {
        "action": "query", "list": "categorymembers",
        "cmtitle": f"Category:{cat}", "cmtype": "subcat",
        "cmlimit": "500", "format": "json",
    }
    q = urllib.parse.urlencode(params)
    data = json.loads(http_get(f"{API}?{q}"))
    return [m["title"].removeprefix("Category:") for m in data.get("query", {}).get("categorymembers", [])]

def build_or_load_index():
    if INDEX_CACHE.exists():
        return json.loads(INDEX_CACHE.read_text())
    seen = set()
    to_visit = list(CATEGORIES)
    while to_visit:
        cat = to_visit.pop(0)
        if cat in seen:
            continue
        seen.add(cat)
        try:
            subs = list_subcategories(cat)
            for s in subs:
                if "spain" in s.lower() or "spanish" in s.lower() or "español" in s.lower() or "espana" in s.lower():
                    if s not in seen:
                        to_visit.append(s)
        except Exception as e:
            print(f"  subcat fail {cat}: {e}", file=sys.stderr)
    print(f"categories to scan: {len(seen)}: {sorted(seen)[:8]}...", file=sys.stderr)
    all_files = []
    for cat in sorted(seen):
        try:
            files = list_category(cat)
            print(f"  {cat}: {len(files)} files", file=sys.stderr)
            all_files.extend(files)
        except Exception as e:
            print(f"  cat fail {cat}: {e}", file=sys.stderr)
        time.sleep(0.3)
    all_files = sorted(set(all_files))
    INDEX_CACHE.write_text(json.dumps(all_files, ensure_ascii=False, indent=2))
    return all_files

# Match a code (e.g. "P-1", "R-101", "S-13", "M-1.1") to a filename.
CODE_VARIANTS_RE = lambda code: [
    code.lower(),                       # p-1
    code.lower().replace("-", ""),     # p1
    code.lower().replace("-", " "),    # p 1
    code.lower().replace(".", "-"),    # m-1-1
    code.lower().replace(".", ""),     # m11
]

def match_filename(code, files):
    """Find best filename for a sign code, preferring SVG."""
    code_l = code.lower()
    variants = CODE_VARIANTS_RE(code)
    candidates = []
    for f in files:
        fn = f.removeprefix("File:").lower()
        if any(re.search(rf"(?<![a-z0-9]){re.escape(v)}(?![a-z0-9])", fn) for v in variants):
            candidates.append(f)
    if not candidates:
        return None
    # Prefer Spain* or es-* prefixes, SVG over PNG, shortest name
    def score(f):
        fn = f.lower()
        s = 0
        if "spain" in fn or "es-" in fn or "españa" in fn or "espana" in fn: s += 5
        if fn.endswith(".svg"): s += 3
        elif fn.endswith(".png"): s += 1
        if "diagram" in fn: s += 1
        s -= len(fn) * 0.01
        return s
    return max(candidates, key=score)

def get_file_url(title):
    """Resolve a File: title to its actual download URL."""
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
    print("Building Wikimedia Commons index of Spanish sign files...", file=sys.stderr)
    files = build_or_load_index()
    print(f"Index size: {len(files)} files", file=sys.stderr)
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
        # Local filename
        ext = "." + title.rsplit(".", 1)[-1].lower()
        safe_code = code.replace("/", "_").replace(" ", "_")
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
            missing_rows.append([code, title, f"dl_error:{e}"])
        if i % 25 == 0:
            print(f"  [{i}/{len(rows)}] resolved={len(resolved_rows)} missing={len(missing_rows)}", file=sys.stderr)
        time.sleep(0.25)  # polite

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
