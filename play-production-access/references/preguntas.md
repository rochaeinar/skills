# Lo que suele preguntar el formulario (verificar siempre contra el vivo)

Fuente oficial: [Requisitos de prueba de las cuentas personales nuevas](https://support.google.com/googleplay/android-developer/answer/14151465)
— el formulario tiene tres partes: **sobre la prueba cerrada**, **sobre la app** y **preparación para producción**, y
pide resumir los comentarios de la prueba. Las preguntas exactas y sus límites cambian: **esta lista solo sirve para
preparar el material**; las respuestas se escriben sobre las preguntas leídas del formulario (`production-questions.json`).

## Parte 1: la prueba cerrada
| Tema habitual | Material que lo responde |
|---|---|
| Cómo se reclutó a los testers | `tester-message*.txt`, grupo de Google, a quiénes se invitó (familia, comunidad, colegas) |
| Qué tan fácil fue reclutarlos | Lo que pasó de verdad (cuántos se inscribieron, cuántos hubo que recordar) |
| Participación de los testers | Días activos, versiones instaladas, comentarios recibidos (número y tipo) |
| Resumen de los comentarios | Lista de comentarios reales agrupados: errores, usabilidad, pedidos |

## Parte 2: la app
| Tema habitual | Material |
|---|---|
| Público objetivo | Ficha + análisis de `app-design`/`app-website` (quién la usa y para qué) |
| Qué valor aporta | El problema concreto que resuelve, verificado en el código |
| Instalaciones esperadas el primer año | Estimación honesta del usuario (preguntarle si no hay dato) |

## Parte 3: preparación para producción
| Tema habitual | Material |
|---|---|
| Qué cambió por la prueba | `git log` y versiones de la prueba: cada cambio ligado al comentario que lo motivó |
| Cómo se decidió que está lista | QA (`impl/qa-informe.md`), crashes en cero en Play Vitals, comentarios resueltos |

## Señales de una respuesta débil (evitar)
- Igual para cualquier app ("We tested thoroughly and fixed all bugs").
- Números redondos sin respaldo, o que no coinciden con lo que la consola muestra.
- Cero cambios después de 14 días de prueba (si de verdad no hubo, explicar por qué y qué se verificó).
- Texto de marketing o con frases típicas de IA.
