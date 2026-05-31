#!/usr/bin/env bash
# Dispatch a batch of topics to gemini-3-flash-preview for legal-accuracy review.
# Usage: dispatch_review_gemini.sh BATCH_ID TEMA1 TEMA2 TEMA3 ...
set -euo pipefail
BATCH="$1"; shift
TEMAS=("$@")
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROMPT_FILE="$ROOT/build/review/prompt_${BATCH}.txt"
OUT_FILE="$ROOT/build/review/review_${BATCH}.json"
mkdir -p "$ROOT/build/review"

# Assemble batch prompt
.venv/bin/python <<PY > "$PROMPT_FILE"
import json, pathlib
ROOT = pathlib.Path("$ROOT")
temas = "${TEMAS[@]}".split()
all_cards = []
for t in temas:
    all_cards.extend(json.loads((ROOT/'build/cards/clean'/f'{t}.json').read_text()))

# Compact each card to reduce input tokens (drop tags + verbose subtema_id)
compact = []
for c in all_cards:
    cc = {"id": c["id"], "tipo": c["tipo"], "pregunta": c["pregunta"]}
    if c["tipo"] == "mcq":
        cc["opciones"] = c["opciones"]
        cc["correcta"] = c["correcta"]
    cc["explicacion"] = c.get("explicacion", "")
    compact.append(cc)

print("""Eres un experto jurídico en normativa española de tráfico (RGC, LSV, RGCond, Código Penal). Auditas fichas de Anki para el examen del Permiso B (DGT).

OBJETIVO: identificar SOLO las fichas con PROBLEMAS REALES.

Problemas a marcar:
1. CIFRAS INCORRECTAS o desactualizadas (km/h, mg/l alcohol, metros, días, puntos, euros, %).
2. RESPUESTA CORRECTA mal indicada (la opción correcta no es realmente la única correcta).
3. ARTICULO_FALSO: artículo legal inventado o claramente erróneo.
4. AMBIGUEDAD: más de una opción es defendiblemente correcta.
5. CLOZE_ROTO: sintaxis errónea, oculta lo que no debe.
6. CONTRADICCION: explicación no concuerda con la respuesta marcada.
7. FUERA_DE_TEMARIO: pregunta no del Permiso B (ej. solo aplicable a moto avanzada).

NO marques pequeños matices de estilo ni redundancias.

FORMATO DE SALIDA: SOLO un array JSON, sin markdown, sin texto fuera. Si no hay problemas, devuelve [].

Esquema de cada elemento:
{"id":"TXX-NNN","issue":"<tipo>","reason":"<frase>","fix":{"pregunta":"...","opciones":["..."],"correcta":0,"explicacion":"..."}}

El bloque "fix" es OPCIONAL. Incluye SOLO los campos a cambiar. Omite "fix" si no sabes cómo arreglarlo.

== FICHAS A AUDITAR ==""")
print(json.dumps(compact, ensure_ascii=False, indent=1))
PY

PROMPT_CONTENT=$(cat "$PROMPT_FILE")
PROMPT_BYTES=$(wc -c <"$PROMPT_FILE")
echo "Dispatching batch $BATCH (${#TEMAS[@]} temas, $PROMPT_BYTES bytes)..." >&2
bash /home/angelus/.claude/skills/multi-model-orchestration/scripts/call_gemini.sh \
  gemini-3-flash-preview review "$PROMPT_CONTENT" \
  > "$OUT_FILE.raw" 2> "$ROOT/build/review/log_${BATCH}.err"
echo "BATCH $BATCH exit=$? bytes=$(wc -c <"$OUT_FILE.raw")"
