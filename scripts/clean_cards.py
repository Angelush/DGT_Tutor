#!/usr/bin/env python3
"""Strip preamble/postamble from raw card files and validate JSON.

Reads:  build/cards/raw/T*.json
Writes: build/cards/clean/T*.json  (only valid, deduped, schema-correct)
        build/cards/clean/REPORT.txt
"""
import json, pathlib, re, sys, hashlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "build/cards/raw"
CLEAN = ROOT / "build/cards/clean"
CLEAN.mkdir(parents=True, exist_ok=True)

def extract_json_array(text: str):
    """Find the outermost [...] array in the text and parse it."""
    # Drop leading non-bracket noise (Ripgrep warning, markdown fences, prose)
    start = text.find("[")
    if start < 0:
        return None, "no '[' found"
    # Walk to find matching closing bracket (handles nested objects/strings)
    depth = 0
    in_str = False
    esc = False
    end = -1
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                end = i
                break
    if end < 0:
        return None, "unbalanced brackets"
    blob = text[start:end+1]
    try:
        return json.loads(blob), None
    except json.JSONDecodeError as e:
        return None, f"parse error: {e}"

def validate_card(c):
    """Return (is_valid, why)."""
    if not isinstance(c, dict):
        return False, "not an object"
    cid = c.get("id")
    if not isinstance(cid, str) or not cid:
        return False, "missing id"
    tipo = c.get("tipo")
    if tipo not in ("mcq", "cloze"):
        return False, f"bad tipo: {tipo}"
    if not c.get("pregunta"):
        return False, "no pregunta"
    if tipo == "mcq":
        opts = c.get("opciones")
        if not isinstance(opts, list) or len(opts) != 3:
            return False, "mcq needs 3 opciones"
        if c.get("correcta") not in (0, 1, 2):
            return False, "correcta must be 0|1|2"
    elif tipo == "cloze":
        if "{{c" not in (c.get("pregunta") or ""):
            return False, "cloze needs {{cN::...}}"
    nivel = c.get("nivel")
    if nivel not in (1, 2, 3, 4):
        return False, f"bad nivel: {nivel}"
    return True, ""

def card_signature(c):
    """Dedup signature based on question text + tipo (catches duplicates)."""
    base = (c.get("pregunta", "").strip().lower(), c.get("tipo"))
    return hashlib.md5(repr(base).encode()).hexdigest()

report_lines = []
totals = {"raw_cards": 0, "valid": 0, "invalid": 0, "dedup_removed": 0}
per_topic = {}

for raw_path in sorted(RAW.glob("T*.json")):
    tema = raw_path.stem
    text = raw_path.read_text()
    arr, err = extract_json_array(text)
    if arr is None:
        line = f"{tema}: EXTRACT FAIL -- {err}"
        report_lines.append(line); print(line, file=sys.stderr)
        continue
    valid_cards = []
    seen = set()
    n_invalid = 0
    n_dup = 0
    nivel_counts = {1:0,2:0,3:0,4:0}
    tipo_counts = {"mcq":0,"cloze":0}
    for c in arr:
        ok, why = validate_card(c)
        if not ok:
            n_invalid += 1
            continue
        sig = card_signature(c)
        if sig in seen:
            n_dup += 1
            continue
        seen.add(sig)
        valid_cards.append(c)
        nivel_counts[c["nivel"]] += 1
        tipo_counts[c["tipo"]] += 1
    out_path = CLEAN / f"{tema}.json"
    out_path.write_text(json.dumps(valid_cards, ensure_ascii=False, indent=2))
    totals["raw_cards"] += len(arr)
    totals["valid"] += len(valid_cards)
    totals["invalid"] += n_invalid
    totals["dedup_removed"] += n_dup
    per_topic[tema] = {
        "raw": len(arr), "valid": len(valid_cards), "invalid": n_invalid, "dup": n_dup,
        "niveles": nivel_counts, "tipos": tipo_counts,
    }
    line = f"{tema}: raw={len(arr):3d} valid={len(valid_cards):3d} invalid={n_invalid} dup={n_dup}  niveles={nivel_counts}  tipos={tipo_counts}"
    report_lines.append(line); print(line)

summary = (
    f"\n=== TOTAL ===\n"
    f"raw_cards     = {totals['raw_cards']}\n"
    f"valid         = {totals['valid']}\n"
    f"invalid       = {totals['invalid']}\n"
    f"dedup_removed = {totals['dedup_removed']}\n"
)
print(summary)
(CLEAN / "REPORT.txt").write_text("\n".join(report_lines) + summary)
