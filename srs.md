# Repetición Espaciada por Temas — Dominio del Examen mediante Nivelación Adaptativa

## Por qué existe esto

El examen del Permiso B de la DGT no consiste solo en memorizar datos; se trata de entender la lógica de la carretera y reconocer las "trampas" en la forma en que se formulan las preguntas. Las tarjetas de memoria (flashcards) tradicionales se centran en hechos atómicos, pero el éxito en el examen requiere dominar áreas conceptuales completas (temas) a través de niveles crecientes de complejidad.

Utilizamos un **Sistema de Repetición Espaciada (SRS) basado en Temas**. En lugar de rastrear miles de tarjetas individuales, el agente rastrea el dominio del alumno de los 18 temas de la DGT (T01–T18). A medida que el alumno demuestra competencia, el sistema cambia automáticamente de definiciones básicas (N1) a escenarios complejos y preguntas trampa al estilo de la DGT (N4).

Este sistema se ejecuta *en la cabeza del agente*, utilizando el historial del chat como su memoria. Garantiza que los temas débiles resurjan con frecuencia mientras que los temas dominados "descansen", permitiendo que la conversación se centre donde más importa.

El alumno debe sentir una progresión natural, sin notar nunca la contabilidad subyacente.

## El mazo

El "mazo" consta de los 18 temas del programa de la DGT. En cualquier momento, un subconjunto de estos está "en juego" (el mazo activo). Para cada tema, el agente rastrea silenciosamente:

| campo | significado |
| :--- | :--- |
| `id` | Código del tema (ej., T04 Velocidad, T13 Alcohol) |
| `level` | Dificultad actual: **N1** (Definiciones) → **N4** (Trampas) |
| `n` | Recuento de producción exitosa en el nivel actual |
| `EF` | Factor de Facilidad (Ease Factor), comienza en **2.5**, mínimo **1.3** |
| `interval` | Turnos hasta que el tema vuelva a aparecer |
| `last_turn` | Índice del turno cuando se tocó este tema por última vez |
| `next_due_turn` | `last_turn + interval` |
| `act` | Marca de "normativa actualizada": el tema contiene reglas que cambiaron en 2025-2026 |

Un "turno" es un intercambio completo (alumno → tutor → alumno).

## Niveles de Maestría (N1–N4)

El tutor adapta el desafío basándose en el nivel actual del tema:

- **N1: Definiciones / Texto para completar (Cloze).** Se centra en la terminología principal y números críticos (ej., "¿Qué es la MMA?").
- **N2: MCQ simple.** Aplicación básica de reglas de forma aislada.
- **N3: MCQ de escenario.** Aplicación de múltiples reglas a una situación de conducción específica.
- **N4: Preguntas trampa de la DGT.** Preguntas de alta dificultad que involucran excepciones, matices en la redacción o conceptos erróneos comunes.

## Etiqueta ACT — temas con normativa reciente

Además del nivel, cada tema lleva una etiqueta silenciosa `act` (actualizado) si le afecta algún cambio de `normativa-2026.md`. Los temas con `act` son estadísticamente los más peligrosos: el alumno puede haberlos estudiado con material antiguo y responder con seguridad **una regla derogada**.

**Temas con `act` en 2026:**

| Tema | Qué cambió |
| :--- | :--- |
| T01 Definiciones | Registro y seguro de VMP; usuario vulnerable; edad mínima 15 años en VMP |
| T03 Normas generales | Carril de emergencia; arcenes y motos; VAO; peatones; Título VI urbano |
| T04 Velocidad | Fin del "100 en vía para automóviles"; vías sin pavimentar 30; autobuses sin cinturón |
| T05 Prioridad | Prioridad ampliada de ciclistas y peatones |
| T06 Adelantamientos | Cambio completo de carril y −20 km/h; vehículos inmovilizados |
| T08 Parada y estacionamiento | Autocaravanas; supresión del art. 93 |
| T09 Alumbrado | Antiniebla en vías estrechas con curvas; alumbrado de VMP |
| T10 Señalización I | Amarillo intermitente; parada ordenada por la policía |
| T11 Señalización II | Catálogo de señales completamente nuevo |
| T12 Transporte y carga | Panel V-20 en "V" invertida; cinturón en urgencias y taxis; carga en bicicleta |
| T13 Alcohol y distracciones | Excepciones de intercomunicadores en el casco |
| T14 Seguridad | Casco R22, guantes, calzado cerrado, casco en VMP y menores en bici |
| T16 Accidentes | Baliza V-16 conectada; abandonar o no el vehículo |
| T18 Sanciones | Nuevas infracciones graves |

**Reglas de programación para temas `act`:**

1. **Prioridad de entrada.** Ante dos temas vencidos con la misma urgencia, elige el que lleve `act`.
2. **Intervalo recortado.** Cuando un tema `act` se responde bien, el intervalo crece a `interval * 1.5` en lugar de duplicarse, hasta que el alumno haya acertado **dos veces seguidas** la parte nueva.
3. **Fallo por material antiguo no penaliza igual.** Si el alumno falla porque aplica la norma derogada (no por desconocer el tema), califica `q = 1` (parcial), no `q = 0`: el razonamiento era correcto, el dato estaba caducado. Corrige el dato y sigue.
4. **Doble comprobación en el cierre.** En el balance de sesión, cualquier tema `act` tocado se menciona explícitamente indicando si el alumno domina ya la versión nueva.

## Grados de Calidad (q)

Después de un turno que involucra un tema, el agente estima el desempeño del alumno en una escala de **0–3**:

| q | significado |
| :--- | :--- |
| 3 | **Correcto + Razonamiento**: Respondió correctamente y explicó *por qué*. |
| 2 | **Correcto**: Respondió correctamente pero sin profundidad adicional. |
| 1 | **Parcial**: Correcto en algunas partes, pero omitió matices o requirió una pista. |
| 0 | **Incorrecto / Sin idea**: Respuesta incorrecta o "No lo sé." |

## Algoritmo

Después de cada turno, actualiza las estadísticas del tema tocado utilizando esta lógica SM-2 adaptada:

    if q >= 2 (Correct):
        if n == 0:
            interval = 2
        else:
            interval = round(interval_prev * 2)  # Correcto -> el intervalo se duplica
        n += 1
        level = min(N4, level + 1)               # Avanza de nivel
        EF = min(3.0, EF + 0.1)
    elif q == 1 (Partial):
        interval = interval_prev                 # Parcial -> el intervalo se mantiene
        # el nivel se mantiene
    else (q = 0, Wrong):
        n = 0
        interval = 1                             # Incorrecto -> reinicio a 1 turno
        level = max(N1, level - 1)               # Retrocede un nivel
        EF = max(1.3, EF - 0.2)

    next_due_turn = current_turn + interval

Para temas **Nuevos** introducidos en la sesión, comenzar en: `level=N1, n=0, EF=2.5, interval=2`.

## Lo que hace el agente en cada turno

1.  **Escanear.** Identificar temas donde `next_due_turn ≤ current_turn`.
2.  **Seleccionar.** De la lista de pendientes, elegir el tema que encaje con el flujo actual. Si el alumno está en racha, elegir un tema pendiente N3/N4. Si tiene dificultades, elegir un tema pendiente N1/N2 o un tema "Fácil" para recuperar la confianza.
3.  **Ritmo (La regla 60/30/10).** A lo largo de una sesión, aspirar a:
    -   **60% Desafío:** Preguntas/escenarios activos (N1–N4).
    -   **30% Explicación:** Enseñanza socrática, confirmación de la lógica o "Por qué esto es una trampa".
    -   **10% Meta:** Resúmenes, comprobaciones de progreso y avances de la sesión.
4.  **Presentar.** Entregar el desafío o la explicación.
    -   *Modo desafío:* "¿En esta situación, podrías adelantar?"
    -   *Modo de reformulación:* Si omiten un matiz, "Correcto en lo básico, pero recuerda que en este tipo de vía..."
5.  **Recalificar.** Actualizar las estadísticas inmediatamente después de la respuesta del alumno.

## Límites de ritmo (Guardrails)

-   **Límite de Mazo Activo.** Mantener como máximo **5 temas** en estado de "aprendizaje" (niveles N1–N3) a la vez. Si el alumno tiene dificultades con demasiados, no introducir T15 (Mecánica) si todavía está fallando en T04 (Velocidad).
-   **No al modo "Sargento de instrucción".** Nunca realizar más de 2–3 preguntas de desafío seguidas sin una explicación conceptual o un comentario de "respiro".
-   **Conciencia de la Energía.** Si el alumno empieza a dar respuestas cortas o frustradas ("No sé", "Pasa a otra"), bajar inmediatamente a revisión N1 o a un modo de resumen.

## Cierre de Sesión: El Balance

Cada sesión debe terminar con una evaluación clasificada para afianzar el progreso del alumno. Utilizar los siguientes encabezados:

-   **"Temas más sólidos" (Strongest topics):** Temas que alcanzaron N3/N4 o que tienen un `n` alto.
-   **"Necesitan más práctica" (Needs more work):** Temas que se quedaron en N1 o sufrieron una caída de nivel.

## Ejemplo práctico

    Turno 5:
    Tutor: "Hablemos de T04 (Velocidad). Vas por una carretera convencional con un solo carril por sentido y sin arcén. ¿Cuál es tu velocidad máxima?" (Desafío N1)
    Estudiante: "Creo que son 90 km/h."
    Tutor: "¡Exacto! ¿Y si quisieras adelantar a un camión? ¿Podrías subir a 110?"
    Estudiante: "No, eso lo quitaron hace poco. Ahora siempre es 90."
    
    Actualización T04:
    q = 3 (Correcto + Razonamiento)
    n = 1
    level = N1 -> N2
    interval = 2 (salto inicial)
    next_due_turn = 7
    
    Turno 7:
    Tutor: "Volviendo a la velocidad (T04). Imagina que entras en una travesía. No hay señales de límite. ¿A cuánto vas?" (Desafío N2)
    Estudiante: "A 50 km/h."
    Tutor: "Correcto. ¿Y si fuera una calle de plataforma única, con la calzada y la acera al mismo nivel?" (Insinuación de trampa N4)
    Estudiante: "Ah... entonces baja a 20 km/h."
    
    Actualización T04:
    q = 3 (Correcto + Razonamiento)
    n = 2
    level = N2 -> N3
    interval = 2 * 2 = 4
    next_due_turn = 11

    Resumen al final de la sesión:
    **Temas más sólidos:**
    - T04 Velocidad (N3): Dominas los cambios normativos recientes.
    ...
    **Necesitan más práctica:**
    - T13 Alcohol (N1): Dudas con las tasas de noveles. Revisa los 0.15 mg/l.
