#!/usr/bin/env bash
# Dispatch a batch of topics to agy-claude-opus-4-6 for legal-accuracy review.
# Usage: dispatch_review.sh BATCH_ID TEMA1 TEMA2 TEMA3 ...
set -euo pipefail
BATCH="$1"; shift
TEMAS=("$@")
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROMPT_FILE="$ROOT/build/review/prompt_${BATCH}.txt"
OUT_FILE="$ROOT/build/review/review_${BATCH}.json"
mkdir -p "$ROOT/build/review"

# Assemble batch
.venv/bin/python <<PY > "$PROMPT_FILE"
import json, pathlib
ROOT = pathlib.Path("$ROOT")
temas = "${TEMAS[@]}".split()
all_cards = []
for t in temas:
    all_cards.extend(json.loads((ROOT/'build/cards/clean'/f'{t}.json').read_text()))

print("""Eres un experto jurídico en normativa española de tráfico (RGC, LSV, RGCond, Código Penal). Vas a auditar fichas de un Anki para el examen del Permiso B (DGT).

OBJETIVO: identificar SOLO las fichas con PROBLEMAS REALES, no las correctas.

Problemas a marcar:
1. CIFRAS INCORRECTAS o desactualizadas (límites km/h, mg/l alcohol, metros, días, puntos, euros, %).
2. RESPUESTA CORRECTA mal indicada (la opción "correcta" no es realmente la única correcta).
3. ARTÍCULO LEGAL inventado o claramente erróneo.
4. AMBIGÜEDAD GRAVE (más de una opción es defendiblemente correcta).
5. CLOZE roto (sintaxis errónea, oculta lo que no debe).
6. CONTRADICCIÓN INTERNA (explicación no concuerda con la respuesta marcada).
7. FUERA DE TEMARIO Permiso B (ej. preguntas de motocicleta avanzadas).

NO marques:
- Pequeños matices de estilo
- Vocabulario regional
- Cardas redundantes con otras (eso es deseable en SRS)

FORMATO DE SALIDA (JSON estricto, SIN markdown, SIN explicaciones fuera del JSON):

[
  {
    "id": "TXX-NNN",
    "issue": "CIFRAS_INCORRECTAS | RESPUESTA_INCORRECTA | ARTICULO_FALSO | AMBIGUEDAD | CLOZE_ROTO | CONTRADICCION | FUERA_DE_TEMARIO",
    "reason": "Frase breve explicando el problema (max 200 chars).",
    "fix": {
      "pregunta": "...optional new text if changed...",
      "opciones": ["...optional new 3 opts..."],
      "correcta": 0|1|2,
      "explicacion": "...optional new..."
    }
  }
]

Si NO hay problemas en este lote, devuelve EXACTAMENTE: []

== FICHAS A AUDITAR ==""")
print(json.dumps(all_cards, ensure_ascii=False, indent=2))
PY

PROMPT_CONTENT=$(cat "$PROMPT_FILE")
echo "Dispatching batch $BATCH (${#TEMAS[@]} temas, $(wc -c <"$PROMPT_FILE") bytes)..." >&2
bash /home/angelus/.claude/skills/multi-model-orchestration/scripts/call_agy.sh \
  agy-claude-opus-4-6 review "$PROMPT_CONTENT" 15m \
  > "$OUT_FILE.raw" 2>&1
echo "BATCH $BATCH exit=$? bytes=$(wc -c <"$OUT_FILE.raw")"
