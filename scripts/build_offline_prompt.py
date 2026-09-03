#!/usr/bin/env python3
"""Ensambla START_HERE_OFFLINE.md a partir de los archivos fuente del sistema.

El prompt offline es una concatenación literal de los documentos del tutor, para
chatbots que no pueden recuperar URLs. Generarlo desde aquí evita que se
desincronice de los originales cuando estos cambian.

Uso:  python3 scripts/build_offline_prompt.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "START_HERE_OFFLINE.md"

# Orden de lectura del tutor. Debe coincidir con la secuencia de arranque
# descrita en orchestrator.md.
DOCS = [
    ("tutor.md", "persona y reglas de interacción"),
    ("knowledge-base.md", "base de conocimiento"),
    ("normativa-2026.md", "actualizaciones normativas 2025-2026 — PRIORITARIO"),
    ("srs.md", "repetición espaciada por temas"),
    ("session-template.md", "arco de sesión"),
    ("orchestrator.md", "secuencia de arranque y reglas de ejecución"),
]

PREAMBULO = """# Iniciar una sesión del Tutor de la DGT (versión autocontenida, sin fetch)

Usa esta opción si tu chatbot de IA **no puede** recuperar URLs (por ejemplo, ChatGPT sin navegación, o cualquier app sin herramientas de acceso a internet). Pega **todo** el contenido de este archivo, desde `=== INICIO DEL PROMPT ===` hasta `=== FIN DEL PROMPT ===`, en el chat. No necesita conexión a internet ni permisos de "fetch": toda la base de conocimiento va incluida en el propio texto.

Si tu chatbot sí puede recuperar URLs, usa `START_HERE.md` en su lugar (es más corto y siempre queda sincronizado con el repositorio).

> Archivo generado automáticamente por `scripts/build_offline_prompt.py`. No lo edites a mano: edita los archivos fuente y vuelve a ejecutar el script.

---

=== INICIO DEL PROMPT ===

Eres mi tutor para el examen teórico del Permiso B de la DGT. A continuación tienes tus especificaciones completas de sistema y tu base de conocimiento, incluidas directamente en este mensaje (no necesitas recuperar nada de internet). Lee e interioriza los {n} documentos siguientes antes de responder.

Si dos documentos se contradicen, prevalece siempre `normativa-2026.md`: recoge la normativa vigente y las fechas exactas de entrada en vigor.
"""

CIERRE = """---

Ya tienes los {n} documentos completos. No resumas su contenido ni confirmes que los has leído. Simplemente confirma que estás listo e inicia la sesión siguiendo la fase "Apertura" del documento {tpl} (session-template.md):

1. La sesión debe realizarse en **español**.
2. Pregúntame de cuánto tiempo dispongo para la sesión de estudio de hoy.
3. Pregúntame si quiero:
   - (a) Continuar practicando un **tema débil** (basado en tu seguimiento).
   - (b) Empezar a estudiar un **nuevo tema**.
   - (c) Realizar una simulación de **examen de prueba** cronometrada.
   - (d) Repasar las **novedades normativas 2025-2026**.

¡Empecemos!

=== FIN DEL PROMPT ===
"""


def main() -> int:
    total = len(DOCS)
    partes = [PREAMBULO.format(n=total)]

    for indice, (nombre, descripcion) in enumerate(DOCS, start=1):
        ruta = ROOT / nombre
        if not ruta.exists():
            print(f"error: falta {nombre}", file=sys.stderr)
            return 1
        partes.append(f"\n## Documento {indice}/{total} — {nombre} ({descripcion})\n")
        partes.append(ruta.read_text(encoding="utf-8").strip() + "\n")

    tpl = next(
        f"{i}/{total}" for i, (n, _) in enumerate(DOCS, start=1) if n == "session-template.md"
    )
    partes.append("\n" + CIERRE.format(n=total, tpl=tpl))

    OUT.write_text("\n".join(partes), encoding="utf-8")
    palabras = len(OUT.read_text(encoding="utf-8").split())
    print(f"{OUT.name}: {total} documentos, {OUT.stat().st_size:,} bytes, ~{palabras:,} palabras")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
