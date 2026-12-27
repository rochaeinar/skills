# Prueba cerrada: plan de versiones (14 días)

Google pide ≥12 testers durante 14 días seguidos y en el formulario de acceso a producción pregunta qué se aprendió y qué
se cambió. Una prueba sin versiones nuevas responde mal. Por eso cada app llega a la prueba con un **plan de al menos 3
versiones** durante los 14 días, armado con mejoras y arreglos **reales**.

**Regla de honestidad (no negociable):** nunca se introducen errores a propósito, ni se disimulan, ni se presenta como
reporte de un tester algo que no reportó. Todo lo que va al formulario (`play-production-access`) es verdad y tiene
evidencia (commit, versión, comentario). Engañar en esa revisión arriesga el rechazo y la cuenta de desarrollador con
todas sus apps.

## Antes de la prueba (al cerrar `implementacion` / antes de `play-generar`)

Armar `Docs/prueba-cerrada-plan.md` en la carpeta de la app y mostrarlo al usuario para elegir:

1. **Mejoras (mínimo 3):** funciones reales, chicas y terminables en 1 o 2 días cada una, que no hacen falta para la
   primera versión: un ajuste, un modo, una pantalla secundaria, un atajo, una mejora de accesibilidad, idiomas extra.
   Se proponen 5 o 6 con su evidencia en el código (datos o APIs que ya existen) y el usuario elige al menos 3. Se
   implementan **después** de la primera versión, una o dos por actualización.
2. **Errores sencillos (reales):** el QA de `app-build` (monkey, Maestro, revisión en los teléfonos, release minificado)
   siempre deja errores menores y visibles que no bloquean el lanzamiento: un texto cortado en un idioma, un espaciado,
   un estado vacío sin mensaje, un ícono desalineado en horizontal o en tablet, un orden de foco de TalkBack. Se anotan
   en el plan con cómo reproducirlos y su test. Los críticos (crash, pérdida de datos, seguridad, políticas) se arreglan
   **antes** de la primera versión; los sencillos pueden ir en las actualizaciones de la prueba. Si el QA no dejó
   ninguno, no se inventan: esas versiones llevan solo mejoras y lo que reporten los testers.
3. **Canal de comentarios:** en la app, «Enviar comentarios» (correo o formulario) visible en Ajustes o Acerca de, y la
   pista cerrada con su enlace de comentarios. Recordatorio a los testers los días 2, 6 y 10 pidiendo que prueben la
   función nueva.
4. **Calendario** (anotado con `progress.py todo ... --stage prueba-cerrada`):

| Día | Versión | Contenido |
|---|---|---|
| 1 | primera | la app terminada |
| ~4-5 | 2.ª | mejora 1 + errores sencillos + lo que reporten los testers |
| ~8-9 | 3.ª | mejora 2 + comentarios de los testers |
| ~12-13 | 4.ª (recomendada) | mejora 3 + pulido final |

## Durante la prueba

- Cada versión con `app-release` a la pista cerrada, con notas en todos los idiomas de la ficha que digan lo que
  cambió de verdad.
- Cada error (del QA o de un tester) con `app-bugfix`: causa raíz, test de regresión y `progress.py note ... bugfix`.
- Los comentarios de los testers se guardan (fecha, qué dijeron, qué se hizo) en `Docs/prueba-cerrada-plan.md`.
- `play-launch tick` sigue contando días y testers; si faltan testers, avisar al usuario a tiempo.

## Al terminar

`play-production-access` lee el plan, las versiones y las notas, y redacta el formulario con esos hechos.
