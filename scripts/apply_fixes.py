#!/usr/bin/env python3
"""Apply reviewer fixes to the clean card files.

Reads:  build/review/review_B*.json.raw  (reviewer output, may have preamble)
Writes: build/cards/clean/T*.json         (in place, with fixes applied)
        build/review/applied_report.txt
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REVIEW = ROOT / "build/review"
CLEAN = ROOT / "build/cards/clean"

def extract_array(text):
    start = text.find("[")
    if start < 0: return None
    depth, in_str, esc, end = 0, False, False, -1
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == '"': in_str = False
            continue
        if ch == '"': in_str = True
        elif ch == "[": depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                end = i; break
    if end < 0: return None
    blob = re.sub(r',(\s*[\]}])', r'\1', text[start:end+1])  # tolerate trailing commas
    try:
        return json.loads(blob)
    except json.JSONDecodeError as e:
        print(f"  parse error: {e}", file=sys.stderr)
        return None

# Gather all fixes keyed by card id
fixes = {}
issue_counts = {}
for raw_path in sorted(REVIEW.glob("review_B*.json.raw")):
    arr = extract_array(raw_path.read_text())
    if arr is None:
        print(f"  SKIP {raw_path.name}: bad parse", file=sys.stderr)
        continue
    for item in arr:
        cid = item.get("id")
        if not cid:
            continue
        fixes[cid] = item
        issue = item.get("issue", "UNKNOWN").upper().replace(" ", "_")
        issue_counts[issue] = issue_counts.get(issue, 0) + 1

print(f"Total flagged cards: {len(fixes)}")
for k, v in sorted(issue_counts.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v}")

# Apply
applied = 0
removed = 0
report_lines = []
for topic_path in sorted(CLEAN.glob("T*.json")):
    cards = json.loads(topic_path.read_text())
    changed = False
    new_cards = []
    for c in cards:
        f = fixes.get(c["id"])
        if not f:
            new_cards.append(c)
            continue
        fix = f.get("fix") or {}
        # If reviewer found a problem but offered no fix AND issue is severe, drop the card
        severe = f.get("issue", "").upper().replace(" ", "_") in (
            "FUERA_DE_TEMARIO", "CLOZE_ROTO", "ARTICULO_FALSO", "CONTRADICCION"
        )
        if not fix and severe:
            report_lines.append(f"  DROPPED {c['id']}: {f.get('issue')} — {f.get('reason','')[:120]}")
            removed += 1
            changed = True
            continue
        # Apply fix fields
        for k in ("pregunta", "opciones", "correcta", "explicacion"):
            if k in fix and fix[k] is not None:
                c[k] = fix[k]
        report_lines.append(f"  FIXED   {c['id']}: {f.get('issue')} — {f.get('reason','')[:120]}")
        new_cards.append(c)
        applied += 1
        changed = True
    if changed:
        topic_path.write_text(json.dumps(new_cards, ensure_ascii=False, indent=2))

print(f"\nApplied: {applied}    Dropped: {removed}")
(REVIEW / "applied_report.txt").write_text(
    f"Total flagged: {len(fixes)}\nApplied: {applied}\nDropped: {removed}\n\n" + "\n".join(report_lines)
)
