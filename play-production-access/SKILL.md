---
name: play-production-access
description: Redacta las respuestas del formulario "Solicitar acceso a producción" de Google Play al terminar la prueba cerrada de 14 días (cuentas personales - 12 testers, 14 días seguidos) - lee las preguntas reales del formulario, analiza todo el historial de la app (commits, versiones subidas durante la prueba, bugs corregidos, comentarios de los testers, PROGRESO.md, ficha y estado en Play) y escribe para cada pregunta un texto claro, honesto, concreto y muy humano (primera persona, sin frases de IA ni marketing), dentro del límite de caracteres, listo para copiar y pegar. Úsalo cuando pidan "acceso a producción", "formulario de producción de Play", "terminó la prueba cerrada", "respuestas de los 14 días", "play-production-access" o cuando app-orchestrate llegue a la etapa acceso-produccion.
---

# Respuestas para el acceso a producción (Google Play)

Las cuentas personales nuevas necesitan una prueba cerrada con **al menos 12 testers inscritos 14 días seguidos** antes
de pedir producción; al pedirla, Google hace preguntas sobre la prueba, la app y si está lista
([ayuda oficial](https://support.google.com/googleplay/android-developer/answer/14151465)). Este skill **no envía
nada**: deja los textos listos y el usuario los copia y pega.

## 0. Requisitos (comprobar, sin preguntar)
- Carpeta de la app (`D:\Documents\Apps\<App>`), `app.json`, `play/launch/state.json` (fecha de inicio de la prueba,
  `closed_test_count`), repo de la app.
- `python ~/.claude/skills/play-launch/scripts/launch.py status` y `python ~/.claude/skills/play-console/scripts/play.py
  release-status --app <carpeta>/play`: día de la prueba y testers inscritos. **Menos de 14 días o de 12 testers →
  decirlo con la fecha en que se cumple y parar** (`progress.py todo … --owner user` si faltan testers).

## 1. Las preguntas reales
El formulario cambia: **las preguntas se toman del formulario vivo**, no de memoria.
- Con el navegador dedicado de `play-launch` abierto y la sesión iniciada:
  `console.py goto` al Panel → "Solicitar acceso a producción" y `console.py snapshot` (solo leer; nunca enviar).
- Si no hay sesión: pedir al usuario que pegue las preguntas (o una captura) del formulario.
- Guardar las preguntas con su límite de caracteres en `play/launch/texts/production-questions.json`.
- Referencia de lo que suele preguntar (para preparar el material, **verificar contra el vivo**): en `references/preguntas.md`.

## 2. Reunir los hechos (todo con evidencia)
Primero `references/desarrollador.md`: hechos fijos del desarrollador (reclutamiento por WhatsApp, dispositivos reales
Android 11-17 Samsung/Xiaomi, unit tests + Maestro, público 18+, comentarios por WhatsApp) que no se vuelven a preguntar.
Nunca escribir lo que no se hizo (p. ej. "no usé testers pagados").

| Fuente | Qué sale |
|---|---|
| `git log` desde el inicio de la prueba (`state.json`) y `progress.py changes` | Cambios hechos durante la prueba, en lenguaje de usuario |
| `play.py versions` / `release-status` | Versiones subidas a la prueba cerrada y sus notas (`play/changelogs/`) |
| Comentarios de los testers | Play Console → Prueba cerrada → comentarios privados (leer con `console.py`, o que el usuario los pegue); correos o mensajes que el usuario comparta |
| `PROGRESO.md` | Bugs corregidos (ciclo `bugfix`), decisiones, QA (`impl/qa-informe.md`) |
| `Docs/prueba-cerrada-plan.md` | Plan de versiones de la prueba (`app-orchestrate/references/prueba-cerrada.md`): mejoras salidas en cada versión, errores corregidos y comentarios de los testers con lo que se hizo. Solo se cuenta lo que pasó de verdad |
| Ficha y código | Para quién es la app, qué problema resuelve, qué la diferencia (verificado en el código) |
| `play/launch/texts/tester-message*.txt`, `state.json` | Cómo se reclutó a los testers |

Anotar en `play/launch/texts/production-facts.md` cada hecho con su fuente. **Nada inventado**: si no hubo
comentarios de un tipo, se dice así; si un número no se sabe, se pregunta al usuario.

## 3. Redactar (lo más importante)
Por cada pregunta, en el idioma del formulario (normalmente inglés; ofrecer también la versión en español para que el
usuario la entienda):
- **Humano y directo**: primera persona ("I", "we" si es un equipo), frases cortas, como lo contaría el desarrollador a
  otra persona. Sin "leverage", "seamless", "robust", "cutting-edge", "I'm thrilled", listas de adjetivos ni
  promesas.
- **Concreto**: números, nombres de pantallas, ejemplos reales ("a tester on a Galaxy A21s found the export button cut
  off in landscape; version 26.12.03 fixed it").
- **Honesto**: lo que no se hizo, no se dice. Pocos comentarios → explicar qué se hizo para pedirlos y qué se aprendió
  igual. Google rechaza respuestas genéricas o que no coinciden con lo que ve en la consola.
- Dentro del **límite de caracteres** de cada campo, con margen; sin Markdown (el formulario es texto plano).
- Coherente entre respuestas y con la ficha, las versiones y las notas que Google ya tiene.

## 4. Entregar
- `play/launch/texts/production-answers.md`: cada pregunta, la respuesta lista para pegar (en un bloque de texto),
  su conteo de caracteres y, debajo, la traducción al español y las fuentes. Mostrarlo en el chat en el mismo orden.
- Pasos para el usuario: Play Console → Panel → "Solicitar acceso a producción" → pegar cada respuesta → enviar.
  Google suele responder en días; `launch.py tick` vigila el resultado.
- Si el usuario pide cambios, editar solo esa respuesta y volver a mostrarla.

## Progreso e idempotencia
Cumple `~/.claude/skills/app-orchestrate/references/contrato.md`: etapa `acceso-produccion`. Si ya existe
`production-answers.md` y no hubo commits, versiones ni comentarios nuevos desde entonces, mostrarlo tal cual; si hay
hechos nuevos, actualizar solo las respuestas afectadas. Al enviarlo el usuario: `progress.py done … acceso-produccion`;
si Google lo rechaza, guardar el motivo (`note`) y rehacer las respuestas con eso.

## Archivos
- `references/preguntas.md`: lo que suele preguntar el formulario y qué material prepara cada respuesta.
- `references/desarrollador.md`: hechos fijos del desarrollador, iguales para todas las apps.
- Respaldo central de todos los skills: `D:/Projects/skills/`.
