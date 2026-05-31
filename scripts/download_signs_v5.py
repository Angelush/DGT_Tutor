#!/usr/bin/env python3
"""Sign downloader v5: use the actual Wikimedia naming convention discovered
via per-sign category inspection:

  Spain traffic sign <code>.svg      (older convention)
  Spain traffic signal <code>.svg    (current convention)
  Spain traffic signal <code>.png
  Spain traffic signal s<code>.svg   (some s-signs)

with <code> = lowercased manifest code WITH hyphen removed (p-1 -> p1, r-400d -> r400d).
Marcas viales (M-) also try Spain road marking m1.1.svg.

API supports batch title lookup with titles=X|Y|Z (up to 50). For 257 manifest
codes × ~5 candidate names each → ~25 batched calls.
"""
import csv, json, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "build/signs/signs_raw.csv"
IMG_DIR = ROOT / "build/signs/img"
RESOLVED = ROOT / "build/signs/signs_resolved.csv"
MISSING = ROOT / "build/signs/signs_missing.csv"
API = "https://commons.wikimedia.org/w/api.php"
UA = "DGT-Anki-Builder/1.0 (https://github.com/angelvsmm; contact: angelvsmm@gmail.com) python-urllib"
IMG_DIR.mkdir(parents=True, exist_ok=True)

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

def candidate_names(code):
    """Return ordered list of plausible File:... titles for a sign code."""
    # Normalise: remove hyphens, lowercase
    bare = code.lower().replace("-", "")
    bare_dot = code.lower().replace("-", "")  # keeps dots in M-1.1 -> m1.1
    # Some marcas viales use just m1-1 or m11
    bare_nodots = bare.replace(".", "")
    bare_dashdot = bare.replace(".", "-")
    candidates_raw = []
    # SVG variants
    candidates_raw.append(f"Spain traffic signal {bare}.svg")
    candidates_raw.append(f"Spain traffic sign {bare}.svg")
    if bare != bare_nodots:
        candidates_raw.append(f"Spain traffic signal {bare_nodots}.svg")
        candidates_raw.append(f"Spain road marking {bare_dashdot}.svg")
        candidates_raw.append(f"Spain road marking {bare_nodots}.svg")
    # PNG variants
    candidates_raw.append(f"Spain traffic signal {bare}.png")
    candidates_raw.append(f"Spain traffic sign {bare}.png")
    # Bare-code (Catálogo Oficial style)
    candidates_raw.append(f"{code}.svg")
    candidates_raw.append(f"{code}.png")
    candidates_raw.append(f"{code}.gif")
    # ES-prefixed (some autonomous community signs)
    candidates_raw.append(f"ES {code}.svg")
    candidates_raw.append(f"ES {bare.upper()}.svg")
    # dedup while preserving order
    seen = set(); out = []
    for c in candidates_raw:
        if c not in seen:
            seen.add(c); out.append(c)
    return out

def batch_query(titles):
    """Query up to 50 titles at once. Returns {title_normalized -> url|None}."""
    out = {}
    for chunk_start in range(0, len(titles), 50):
        chunk = titles[chunk_start:chunk_start+50]
        prefixed = "|".join(f"File:{t}" for t in chunk)
        q = urllib.parse.urlencode({
            "action": "query", "titles": prefixed,
            "prop": "imageinfo", "iiprop": "url",
            "redirects": "1", "format": "json"
        })
        data = json.loads(http_get(f"{API}?{q}"))
        # Build a redirect map (api may have followed redirects)
        # Map normalized form back to a canonical url
        pages = data.get("query", {}).get("pages", {})
        for pid, p in pages.items():
            title = p.get("title", "").removeprefix("File:")
            if p.get("missing") is not None:
                continue
            ii = p.get("imageinfo")
            if ii:
                out[title] = ii[0]["url"]
        # Also map original titles to discovered URLs via redirects
        for r in data.get("query", {}).get("redirects", []) or []:
            frm = r.get("from", "").removeprefix("File:")
            to = r.get("to", "").removeprefix("File:")
            if to in out and frm not in out:
                out[frm] = out[to]
        # Also map normalized titles
        for n in data.get("query", {}).get("normalized", []) or []:
            frm = n.get("from", "").removeprefix("File:")
            to = n.get("to", "").removeprefix("File:")
            if to in out and frm not in out:
                out[frm] = out[to]
    return out

def main():
    rows = list(csv.DictReader(MANIFEST.open()))
    print(f"Manifest rows: {len(rows)}", file=sys.stderr)

    # Build the full candidate list per code, and a flat list for batch lookup
    per_code_candidates = {}
    all_titles = set()
    for r in rows:
        code = r["codigo"]
        cands = candidate_names(code)
        per_code_candidates[code] = cands
        for c in cands:
            all_titles.add(c)
    all_titles = sorted(all_titles)
    print(f"Total candidate titles to probe: {len(all_titles)}", file=sys.stderr)
    print(f"Estimated API calls: {(len(all_titles)+49)//50}", file=sys.stderr)

    # Batch query
    title_to_url = batch_query(all_titles)
    print(f"Resolved URLs: {len(title_to_url)}", file=sys.stderr)

    # For each code, pick the first candidate that resolved
    resolved_rows = []
    missing_rows = []
    for r in rows:
        code = r["codigo"]
        cands = per_code_candidates[code]
        url = None; chosen_title = None
        for c in cands:
            if c in title_to_url:
                url = title_to_url[c]; chosen_title = c; break
        if not url:
            missing_rows.append([code, "|".join(cands[:3]), "no_match_batch"])
            continue
        ext = "." + chosen_title.rsplit(".", 1)[-1].lower()
        safe_code = code.replace("/", "_").replace(" ", "_").replace(".", "_")
        local = IMG_DIR / f"{safe_code}{ext}"
        if local.exists() and local.stat().st_size > 0:
            resolved_rows.append([code, chosen_title, str(local.relative_to(ROOT)), "cached"])
            continue
        try:
            blob = http_get(url, min_gap=0.3)
            local.write_bytes(blob)
            resolved_rows.append([code, chosen_title, str(local.relative_to(ROOT)), "downloaded"])
            if len(resolved_rows) % 20 == 0:
                print(f"  downloaded {len(resolved_rows)}/{len(title_to_url)}", file=sys.stderr)
        except Exception as e:
            missing_rows.append([code, chosen_title, f"dl_error:{str(e)[:80]}"])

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
