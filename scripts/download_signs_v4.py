#!/usr/bin/env python3
"""Sign downloader v4: index from the right Wikimedia categories.

Best sources discovered:
- Catálogo Oficial de Señales de Circulación de España: files like P-1.png, S-22.png (direct code naming).
- Diagrams of <kind> road signs of Spain (subcats): SVGs like "Spain traffic signal p-1.svg".
- SVG road signs in Spain: SVGs for some signs.

We index ALL of these into one pool then match per-code.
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

CATEGORIES = [
    "Catálogo Oficial de Señales de Circulación de España",
    "SVG road signs in Spain",
    "Diagrams of road signs of Spain",
    "Diagrams of warning road signs of Spain",
    "Diagrams of mandatory road signs of Spain",
    "Diagrams of prohibitory road signs of Spain",
    "Diagrams of priority road signs of Spain",
    "Diagrams of regulatory road signs of Spain",
    "Diagrams of indication road signs of Spain",
    "Diagrams of service road signs of Spain",
    "Diagrams of information road signs of Spain",
    "Diagrams of lane movement road signs of Spain",
    "Diagrams of pictograms road signs of Spain",
    "Diagrams of additional road signs of Spain",
    "Diagrams of direction road signs of Spain",
    "Diagrams of distance road signs of Spain",
    "Diagrams of motorway exit signs of Spain",
    "Diagrams of other road signs of Spain",
    "Diagrams of road number signs of Spain",
    "Diagrams of route signs of Spain",
    "Diagrams of temporary road signs of Spain",
    "Road markings in Spain",
]

LAST_API = [0.0]
def http_get(url, retries=4, min_gap=1.0):
    elapsed = time.time() - LAST_API[0]
    if elapsed < min_gap:
        time.sleep(min_gap - elapsed)
    last_exc = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=30) as r:
                LAST_API[0] = time.time()
                return r.read()
        except Exception as e:
            last_exc = e
            wait = 4.0 * (attempt + 1)
            print(f"  retry in {wait:.0f}s ({str(e)[:80]})", file=sys.stderr)
            time.sleep(wait)
    LAST_API[0] = time.time()
    raise last_exc

def list_category_files(cat):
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

def build_index():
    all_files = set()
    for cat in CATEGORIES:
        try:
            files = list_category_files(cat)
            print(f"  {cat[:60]:60s}: {len(files)} files", file=sys.stderr)
            all_files.update(files)
        except Exception as e:
            print(f"  FAIL {cat}: {e}", file=sys.stderr)
    out = sorted(all_files)
    INDEX_CACHE.write_text(json.dumps(out, ensure_ascii=False, indent=2))
    return out

def code_variants(code):
    """All plausible filename fragments for a sign code."""
    cl = code.lower()
    variants = {cl, cl.replace("-", ""), cl.replace("-", " "), cl.replace("-", "_"),
                cl.replace(".", "-"), cl.replace(".", ""), cl.replace(".", "_")}
    # Also variants without leading category letter for tight matches:
    # e.g. "P-1" -> "p-1", but also as a Catálogo Oficial bare "P-1"
    return list(variants)

def match_filename(code, files):
    variants = code_variants(code)
    # word-boundary regex per variant
    patterns = [re.compile(rf"(?<![a-z0-9]){re.escape(v)}(?![a-z0-9])") for v in variants]
    candidates = []
    for f in files:
        fn = f.removeprefix("File:").lower()
        if any(p.search(fn) for p in patterns):
            candidates.append(f)
    if not candidates:
        return None
    def score(f):
        fn = f.lower()
        s = 0
        # Prefer Catálogo Oficial (filenames like "P-1.png", "S-22.png")
        # i.e. the filename basename starts with the code itself
        bare = re.match(rf"^{re.escape(code.lower())}(?:[a-z0-9]?)?\.(svg|png|gif|jpg|jpeg)$", fn)
        if bare: s += 20
        if "spain traffic signal" in fn: s += 8
        if "señal " in fn or "senal " in fn: s += 4
        if fn.endswith(".svg"): s += 5
        elif fn.endswith(".png"): s += 3
        elif fn.endswith(".gif"): s += 1
        if "diagram" in fn: s += 1
        if "historic" in fn or "obsolet" in fn or "non official" in fn or "non-official" in fn: s -= 10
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
    print("Building Wikimedia Commons sign index from official + diagram categories...", file=sys.stderr)
    if INDEX_CACHE.exists() and len(json.loads(INDEX_CACHE.read_text())) > 500:
        files = json.loads(INDEX_CACHE.read_text())
        print(f"using cached index: {len(files)} files", file=sys.stderr)
    else:
        files = build_index()
    print(f"Index size: {len(files)} files\n", file=sys.stderr)
    if not files:
        sys.exit(2)
    rows = list(csv.DictReader(MANIFEST.open()))
    resolved_rows, missing_rows = [], []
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
            # Downloads from upload.wikimedia.org have a separate rate-limit budget
            blob = http_get(url, min_gap=0.5)
            local.write_bytes(blob)
            resolved_rows.append([code, title, str(local.relative_to(ROOT)), "downloaded"])
        except Exception as e:
            missing_rows.append([code, title, f"dl_error:{str(e)[:80]}"])
        if i % 20 == 0:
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
