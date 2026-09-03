# Fuentes oficiales

Copias íntegras de los textos legales en los que se basa [`../normativa-2026.md`](../normativa-2026.md), descargadas del Boletín Oficial del Estado. Sirven para verificar cualquier afirmación del tutor sin depender de una conexión a internet ni de resúmenes de terceros.

Descargadas y verificadas el **3 de septiembre de 2026**.

| Archivo | Norma | Vigencia | BOE |
| :--- | :--- | :--- | :--- |
| [`RD-465-2025-senalizacion.md`](RD-465-2025-senalizacion.md) | Real Decreto 465/2025, de 10 de junio — modifica el RGC en materia de **señalización de tráfico** | ✅ Desde el 1-7-2025 | [BOE-A-2025-12199](https://www.boe.es/buscar/doc.php?id=BOE-A-2025-12199) |
| [`RD-518-2026-usuarios-vulnerables.md`](RD-518-2026-usuarios-vulnerables.md) | Real Decreto 518/2026, de 24 de junio — modifica el RGC en materia de **protección a usuarios vulnerables de la vía** | 📅 Desde el 1-10-2026 | [BOE-A-2026-13889](https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-13889) |
| [`RD-52-2026-registro-VMP.md`](RD-52-2026-registro-VMP.md) | Real Decreto 52/2026, de 28 de enero — **Registro de Vehículos Personales Ligeros** (VMP) | ✅ Desde el 31-1-2026 | [BOE-A-2026-2140](https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-2140) |

## No incluidos aquí (por tamaño o por ser texto consolidado vivo)

- **Catálogo oficial de señales de la circulación y marcas viales** (anexo del RD 465/2025, tomos I y II): PDF de 27 MB con todos los pictogramas.
  <https://www.boe.es/boe/dias/2025/06/17/pdfs/BOE-A-2025-12199.pdf>
- **Reglamento General de Circulación** (RD 1428/2003), texto consolidado — se actualiza continuamente:
  <https://www.boe.es/buscar/act.php?id=BOE-A-2003-23514>
- **Ley sobre Tráfico, Circulación de Vehículos a Motor y Seguridad Vial** (RDLeg 6/2015), texto consolidado:
  <https://www.boe.es/buscar/act.php?id=BOE-A-2015-11722>
- **Reglamento General de Vehículos** (RD 2822/1998), texto consolidado:
  <https://www.boe.es/buscar/act.php?id=BOE-A-1999-1826>
- **Reglamento General de Conductores** (RD 818/2009), texto consolidado:
  <https://www.boe.es/buscar/act.php?id=BOE-A-2009-9481>

## Cómo comprobar si hay novedades

El BOE publica el análisis de modificaciones de cada norma consolidada en una API abierta. Para ver qué disposiciones han modificado el Reglamento General de Circulación:

```sh
curl -s -H "Accept: application/xml" \
  "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/BOE-A-2003-23514/analisis"
```

Sustituyendo el identificador se obtiene lo mismo para la Ley de Tráfico (`BOE-A-2015-11722`), el Reglamento General de Vehículos (`BOE-A-1999-1826`) o el Reglamento General de Conductores (`BOE-A-2009-9481`). El texto íntegro de cualquier disposición se descarga con `https://www.boe.es/diario_boe/xml.php?id=<identificador>`.
