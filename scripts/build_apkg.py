#!/usr/bin/env python3
"""Assemble the final .apkg from reviewed card JSON + sign images.

Reads:
  build/cards/clean/*.json   (per-topic card arrays, post-review)
  build/signs/signs_raw.csv  (sign manifest)
  build/signs/signs_resolved.csv  (which signs were actually downloaded)

Writes:
  build/dist/dgt_permiso_b.apkg
"""
import csv, json, hashlib, pathlib, sys
import genanki

ROOT = pathlib.Path(__file__).resolve().parent.parent
CARDS_DIR = ROOT / "build/cards/clean"
SIGNS_CSV = ROOT / "build/signs/signs_raw.csv"
RESOLVED_CSV = ROOT / "build/signs/signs_resolved.csv"
IMG_DIR = ROOT / "build/signs/img"
SYLLABUS = json.loads((ROOT / "build/syllabus/syllabus.json").read_text())
OUT_DIR = ROOT / "build/dist"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_PATH = OUT_DIR / "dgt_permiso_b.apkg"

# Topic id -> nombre
TOPIC_NAME = {t["id"]: t["nombre"] for t in SYLLABUS["temas"]}

def stable_id(label: str, salt: str = "") -> int:
    """Deterministic 31-bit ID from a label so re-imports update existing notes."""
    h = hashlib.sha1((salt + ":" + label).encode("utf-8")).digest()
    return int.from_bytes(h[:4], "big") & 0x7FFFFFFF

DECK_ID = stable_id("DGT_PERMISO_B_DECK", "deck")
MODEL_MCQ_ID = stable_id("MCQ", "model")
MODEL_CLOZE_ID = stable_id("CLOZE", "model")
MODEL_SIGN_ID = stable_id("SIGN", "model")

CSS = """
.card{font-family:'Helvetica Neue',Arial,sans-serif;font-size:18px;line-height:1.4;color:#222;background:#fff;text-align:left;padding:14px;}
.q{font-weight:600;margin-bottom:12px;}
ol.opts{list-style-type:upper-alpha;padding-left:1.5em;margin:0;}
ol.opts li{margin:6px 0;}
.correct{background:#d4edda;border-left:4px solid #28a745;padding:6px 10px;margin-top:10px;border-radius:4px;}
.expl{margin-top:10px;font-size:0.94em;color:#444;border-top:1px solid #ddd;padding-top:8px;}
.meta{font-size:0.78em;color:#888;margin-top:10px;}
.tier-1{border-left:4px solid #6cb;} .tier-2{border-left:4px solid #6c6;}
.tier-3{border-left:4px solid #c96;} .tier-4{border-left:4px solid #c66;}
img{max-width:280px;display:block;margin:8px auto;}
.cloze{font-weight:bold;color:#0a58ca;}
"""

MODEL_MCQ = genanki.Model(
    MODEL_MCQ_ID, "DGT MCQ",
    fields=[{"name": "ID"}, {"name": "Pregunta"}, {"name": "A"}, {"name": "B"}, {"name": "C"},
            {"name": "Correcta"}, {"name": "Explicacion"}, {"name": "Tema"}, {"name": "Nivel"}],
    templates=[{
        "name": "Card 1",
        "qfmt": '<div class="tier-{{Nivel}}"><div class="q">{{Pregunta}}</div>'
                '<ol class="opts"><li>{{A}}</li><li>{{B}}</li><li>{{C}}</li></ol>'
                '<div class="meta">Tema: {{Tema}} · Nivel {{Nivel}}</div></div>',
        "afmt": '<div class="tier-{{Nivel}}"><div class="q">{{Pregunta}}</div>'
                '<ol class="opts"><li>{{A}}</li><li>{{B}}</li><li>{{C}}</li></ol>'
                '<div class="correct"><b>Respuesta correcta: {{Correcta}}</b></div>'
                '<div class="expl">{{Explicacion}}</div>'
                '<div class="meta">Tema: {{Tema}} · Nivel {{Nivel}}</div></div>',
    }],
    css=CSS,
)

MODEL_CLOZE = genanki.Model(
    MODEL_CLOZE_ID, "DGT Cloze",
    fields=[{"name": "ID"}, {"name": "Texto"}, {"name": "Explicacion"}, {"name": "Tema"}, {"name": "Nivel"}],
    templates=[{
        "name": "Cloze",
        "qfmt": '<div class="tier-{{Nivel}}">{{cloze:Texto}}<div class="meta">Tema: {{Tema}} · Nivel {{Nivel}}</div></div>',
        "afmt": '<div class="tier-{{Nivel}}">{{cloze:Texto}}<div class="expl">{{Explicacion}}</div>'
                '<div class="meta">Tema: {{Tema}} · Nivel {{Nivel}}</div></div>',
    }],
    model_type=genanki.Model.CLOZE,
    css=CSS,
)

MODEL_SIGN = genanki.Model(
    MODEL_SIGN_ID, "DGT Señal (imagen)",
    fields=[{"name": "ID"}, {"name": "Imagen"}, {"name": "Codigo"}, {"name": "Nombre"},
            {"name": "Categoria"}, {"name": "Significado"}],
    templates=[{
        "name": "Identificar señal",
        "qfmt": '<div>{{Imagen}}<div class="q" style="text-align:center;margin-top:10px;">¿Qué significa esta señal?</div></div>',
        "afmt": '<div>{{Imagen}}<div class="correct"><b>{{Codigo}} — {{Nombre}}</b></div>'
                '<div class="expl">{{Significado}}</div>'
                '<div class="meta">Categoría: {{Categoria}}</div></div>',
    }],
    css=CSS,
)

MODEL_SIGN_TEXT_ID = stable_id("SIGN_TEXT", "model")
MODEL_SIGN_TEXT = genanki.Model(
    MODEL_SIGN_TEXT_ID, "DGT Señal (texto)",
    fields=[{"name": "ID"}, {"name": "Codigo"}, {"name": "Nombre"}, {"name": "Categoria"}, {"name": "Significado"}],
    templates=[
        {
            "name": "Codigo -> Significado",
            "qfmt": '<div class="q">¿Qué indica la señal <b>{{Codigo}}</b> ({{Nombre}})?</div>'
                    '<div class="meta">Categoría: {{Categoria}}</div>',
            "afmt": '<div class="q">¿Qué indica la señal <b>{{Codigo}}</b> ({{Nombre}})?</div>'
                    '<div class="correct">{{Significado}}</div>'
                    '<div class="meta">Categoría: {{Categoria}}</div>',
        },
    ],
    css=CSS,
)

deck = genanki.Deck(DECK_ID, "DGT Permiso B")
media_files = []
n_mcq = n_cloze = n_sign = 0
n_skipped = 0

# --- MCQ + cloze cards from per-topic JSON files ---
for path in sorted(CARDS_DIR.glob("*.json")):
    try:
        cards = json.loads(path.read_text())
    except Exception as e:
        print(f"  SKIP {path.name}: {e}", file=sys.stderr)
        continue
    for c in cards:
        cid = c.get("id", "")
        tema_id = cid.split("-")[0] if "-" in cid else path.stem
        tema_name = TOPIC_NAME.get(tema_id, tema_id)
        nivel = str(c.get("nivel", "2"))
        subtema_id = c.get("subtema_id", tema_id).replace(".", "_")
        guid = genanki.guid_for(cid, "dgt-b")
        tags = [
            f"Tema::{tema_id}_{tema_name.replace(' ', '_')[:30]}",
            f"Subtema::{subtema_id}",
            f"Nivel::N{nivel}",
        ] + [t.replace(" ", "_") for t in c.get("tags", [])]
        if c.get("tipo") == "mcq":
            opts = c.get("opciones") or ["", "", ""]
            if len(opts) != 3:
                n_skipped += 1; continue
            correct_idx = c.get("correcta")
            if correct_idx not in (0, 1, 2):
                n_skipped += 1; continue
            correct_letter = ["A", "B", "C"][correct_idx]
            note = genanki.Note(
                model=MODEL_MCQ, guid=guid,
                fields=[cid, c.get("pregunta", ""), opts[0], opts[1], opts[2],
                        correct_letter, c.get("explicacion", ""), tema_name, nivel],
                tags=tags,
            )
            deck.add_note(note); n_mcq += 1
        elif c.get("tipo") == "cloze":
            texto = c.get("pregunta", "")
            if "{{c" not in texto:
                n_skipped += 1; continue
            note = genanki.Note(
                model=MODEL_CLOZE, guid=guid,
                fields=[cid, texto, c.get("explicacion", ""), tema_name, nivel],
                tags=tags,
            )
            deck.add_note(note); n_cloze += 1
        else:
            n_skipped += 1

# --- Sign cards: image where available, text-only otherwise ---
if SIGNS_CSV.exists():
    sign_meta = {r["codigo"]: r for r in csv.DictReader(SIGNS_CSV.open())}
    resolved = {}
    if RESOLVED_CSV.exists():
        for r in csv.DictReader(RESOLVED_CSV.open()):
            resolved[r["codigo"]] = r
    n_sign_text = 0
    for code, meta in sign_meta.items():
        tags = [f"Senales::{meta.get('categoria','').replace(' ','_')}", f"Codigo::{code.replace('-','_')}"]
        # Try image card first
        r = resolved.get(code)
        if r and (ROOT / r["local_path"]).exists():
            local_path = ROOT / r["local_path"]
            media_files.append(str(local_path))
            note = genanki.Note(
                model=MODEL_SIGN, guid=genanki.guid_for(code, "dgt-sign-img"),
                fields=[code, f'<img src="{local_path.name}"/>', code, meta.get("nombre", ""),
                        meta.get("categoria", ""), meta.get("significado", "")],
                tags=tags,
            )
            deck.add_note(note); n_sign += 1
        else:
            # Text-only fallback
            note = genanki.Note(
                model=MODEL_SIGN_TEXT, guid=genanki.guid_for(code, "dgt-sign-txt"),
                fields=[code, code, meta.get("nombre", ""), meta.get("categoria", ""), meta.get("significado", "")],
                tags=tags + ["Senales::Texto_only"],
            )
            deck.add_note(note); n_sign_text += 1
    print(f"  (sign-text fallback cards: {n_sign_text})")

pkg = genanki.Package(deck)
pkg.media_files = media_files
pkg.write_to_file(OUT_PATH)

total = n_mcq + n_cloze + n_sign
print(f"\nWrote {OUT_PATH}")
print(f"  MCQ:    {n_mcq}")
print(f"  Cloze:  {n_cloze}")
print(f"  Sign:   {n_sign}  (media files: {len(media_files)})")
print(f"  Total:  {total}")
print(f"  Skipped (malformed): {n_skipped}")
