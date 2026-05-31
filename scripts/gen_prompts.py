#!/usr/bin/env python3
"""Generate per-topic card-generation prompts for the DGT deck."""
import json, pathlib, textwrap, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
syllabus = json.loads((ROOT / "build/syllabus/syllabus.json").read_text())
corpus = json.loads((ROOT / "build/test-corpus/dgt_samples.json").read_text())
samples = corpus["samples"]

# Pre-format ~15 reference samples (compact)
ref_block = ""
for s in samples[:18]:
    opts_str = " | ".join(f"{chr(65+i)}) {o}" for i, o in enumerate(s["opts"]))
    ref_block += f'- "{s["q"]}"  ::  {opts_str}  ::  CORRECTA={chr(65+s["correct"])}  ::  TEMA={s["tema"]}\n'

PROMPT_TPL = """Eres un redactor experto en el examen teórico del Permiso B (DGT España). Vas a generar fichas Anki para UN tema concreto del temario, en formato JSON.

=== TEMA A CUBRIR ===
ID: {tema_id}
Nombre: {tema_nombre}
Descripción: {tema_desc}
Subtemas (con cifras y artículos):
{subtemas_block}

Errores frecuentes a explotar como trampas:
{errores_block}

=== ESTILO DE PREGUNTA (referencia: preguntas REALES del examen DGT) ===
{ref_block}
Observaciones de estilo: registro formal-legal ("Como norma general", "¿Está permitido...?", "Esta señal..."), distractores realistas tipo "Sí, pero...", cifras exactas, términos técnicos precisos (calzada, arcén, MMA, travesía, vía interurbana, conjunto).

=== TU TAREA ===
Genera ENTRE 45 Y 55 fichas en JSON cubriendo este tema en una ESCALERA PROGRESIVA de 4 niveles. Cada ficha es un objeto con estos campos OBLIGATORIOS:

{{
  "id": "{tema_id}-NNN",                    // numeración secuencial 001, 002, ...
  "nivel": 1|2|3|4,                          // 1=Definición/concepto, 2=Regla básica, 3=Aplicación simple, 4=Trampa estilo examen
  "subtema_id": "{tema_id}.X",               // del esquema de arriba
  "tipo": "mcq" | "cloze",                   // mcq para regla/aplicación/trampa; cloze para cifras y definiciones
  "pregunta": "...",                         // En español. Para cloze, usa la sintaxis Anki {{{{c1::texto oculto}}}}.
  "opciones": ["A...", "B...", "C..."],      // Solo para mcq. EXACTAMENTE 3 opciones. null si es cloze.
  "correcta": 0|1|2,                         // Solo para mcq. Índice de la correcta. null si es cloze.
  "explicacion": "...",                      // Una o dos frases explicando el porqué, citando art. cuando proceda.
  "tags": ["nivel::N", "subtema::..."]       // tags Anki adicionales (sin espacios; usa ::)
}}

DISTRIBUCIÓN OBLIGATORIA por nivel (aprox):
- Nivel 1 (definición/concepto, MAYORÍA cloze): 8-10 fichas. Introduce vocabulario, conceptos, qué-es-qué.
- Nivel 2 (regla básica, MCQ simple): 12-15 fichas. Reglas claras, una respuesta obvia.
- Nivel 3 (aplicación, MCQ escenario): 12-15 fichas. Situaciones concretas con un único correcto razonable.
- Nivel 4 (trampa-examen, MCQ estilo DGT real): 12-15 fichas. Imita la ambigüedad y los distractores plausibles del examen oficial.

REQUISITOS DE CALIDAD:
1. CIFRAS Y ARTÍCULOS EXACTOS (usa los que te he dado en los subtemas; NO inventes).
2. UNA sola respuesta correcta defendible por pregunta MCQ.
3. NUNCA repitas la misma pregunta. Cubre TODO el espectro del tema.
4. Para cloze, oculta SOLO la cifra/concepto clave, no frases enteras.
5. Los tags deben incluir SIEMPRE "nivel::1|2|3|4" y "subtema::<subtema_id sin puntos>" (ej. subtema::T01_1).

SALIDA: SOLO un array JSON ([ {{...}}, {{...}}, ... ]). Sin markdown, sin fences, sin texto explicativo alrededor.
"""

out_dir = ROOT / "build/cards/prompts"
out_dir.mkdir(parents=True, exist_ok=True)

for tema in syllabus["temas"]:
    subtemas_block = ""
    for sub in tema["subtemas"]:
        cifras = ", ".join(f"{k}={v}" for k, v in sub.get("cifras_criticas", {}).items())
        refs = ", ".join(sub.get("referencias_legales", []))
        subtemas_block += f"  • {sub['id']} {sub['nombre']}\n"
        for pc in sub.get("puntos_clave", []):
            subtemas_block += f"     - {pc}\n"
        if cifras:
            subtemas_block += f"     [cifras: {cifras}]\n"
        if refs:
            subtemas_block += f"     [refs: {refs}]\n"
    errores_block = "\n".join(f"  • {e}" for e in tema.get("errores_frecuentes", [])) or "  (ninguno listado)"
    prompt = PROMPT_TPL.format(
        tema_id=tema["id"],
        tema_nombre=tema["nombre"],
        tema_desc=tema["descripcion"],
        subtemas_block=subtemas_block.rstrip(),
        errores_block=errores_block,
        ref_block=ref_block.rstrip(),
    )
    out_path = out_dir / f"prompt_{tema['id']}.txt"
    out_path.write_text(prompt)
    print(f"{tema['id']}  {len(prompt):5d} chars  -> {out_path.name}")
