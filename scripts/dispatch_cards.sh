#!/usr/bin/env bash
# Dispatch one topic's card-generation prompt to gemini-3.1-flash-lite-preview.
# Output: build/cards/raw/<tema_id>.json
set -euo pipefail
TEMA="$1"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROMPT_PATH="$ROOT/build/cards/prompts/prompt_${TEMA}.txt"
OUT_DIR="$ROOT/build/cards/raw"
LOG_DIR="$ROOT/build/cards/logs"
mkdir -p "$OUT_DIR" "$LOG_DIR"
PROMPT=$(cat "$PROMPT_PATH")
bash /home/angelus/.claude/skills/multi-model-orchestration/scripts/call_gemini.sh \
  gemini-3.1-flash-lite-preview extraction "$PROMPT" \
  > "$OUT_DIR/${TEMA}.json" 2> "$LOG_DIR/${TEMA}.err"
echo "DONE $TEMA exit=$?  bytes=$(wc -c < "$OUT_DIR/${TEMA}.json")"
