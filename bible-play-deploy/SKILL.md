---
name: bible-play-deploy
description: Deploy completo de Bible Versions (com.timeless.bible) a producción en Google Play, sin supervisión. Solo para esa app. Hace el build firmado con el versionCode y versionName nuevos, commit y push de la versión, el ensayo y la publicación, y activa el modo mantenimiento (Cloudflare/CDN). Después vigila cada 10 min, con un proceso independiente, hasta que Google aprueba y la ficha pública ofrece la versión nueva; entonces quita el mantenimiento y devuelve Cafecito a su modo. Usa android-release, play-console y cafecito. Úsalo cuando pidan "deploy a Play Store", "subir a producción con mantenimiento", "publicar la versión y avisar cuando la aprueben", "release + mantenimiento".
---

# Deploy de Bible Versions a Play Store con mantenimiento y vigilancia

**Solo para Bible Versions** (`D:/Projects/Android/bible-versions`): el modo mantenimiento es el `underMaintenance` de su manifest en el CDN.

Todo pasa por `scripts/deploy.py` (con `python`, **sin `-I`**), ejecutado **desde la raíz del proyecto Android** (o `--project`). Requiere los skills **android-release** (versión, build, publicación), **play-console** (API de Play) y **cafecito** (que la PC no se suspenda), ya configurados para la app.

## Configuración por app

En el `play.json` de la app (carpeta de datos de play-console):

```json
"deploy": {
  "interval_minutes": 10,
  "maintenance": {
    "file": "cdn/bible/manifest.json",
    "key": "underMaintenance",
    "publish": ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "scripts/publish-manifest.ps1"],
    "url": "https://cdn.timelesslabs.app/bible/manifest.json"
  }
}
```

`file` (relativo al proyecto) tiene un booleano `key`. `publish` es el comando que lo sube (credenciales fuera del repo). `url` es la dirección pública que leen las apps. El cambio de `true`/`false` **no genera commit**: se activa después del commit de versión y al volver a `false` el árbol queda limpio.

## Pasos

**Todas las preguntas van al principio.** Después de `ship`, ya no se pregunta nada.

1. **`deploy.py preflight`** devuelve un JSON con `blockers`, `warnings`, `questions`, la versión propuesta (`proposed`), las notas que faltan y los commits desde la última versión. Hace una **prueba real de la vigilancia**: lanza un proceso independiente igual al vigilante y comprueba que lee la API de Play, la ficha pública y Cafecito. Si hay `blockers`, parar y resolverlos con el usuario.
2. **Notas de versión** para `proposed.versionCode`: `changelogs/<lang>/<code>.txt` en **todos** los idiomas de `play.json` (máx. 500 caracteres). Solo cambios visibles para el usuario, sacados de `commits_since_last_version`, con el estilo de las notas anteriores (`<code-1>.txt`: emojis, una línea por cambio, «Mejoras de estabilidad» al final). Si `play.json` tiene `"rules"`, leer ese archivo antes. Cada idioma escrito en su idioma.
3. **Una sola ronda de preguntas** (AskUserQuestion) con las notas en español e inglés (el resto se lista), cada `question` del preflight y el % de lanzamiento (por defecto 100 %). Si Cafecito ya estaba en «No suspender nunca», preguntar **qué dejar al terminar**: seguir así (`--keep-always-on yes`) o volver al modo normal (`--keep-always-on no`). Si estaba en modo normal, al terminar vuelve al modo normal sin preguntar.
4. **`deploy.py ship --version-code N [--rollout 1] [--keep-always-on yes|no]`**, en segundo plano (`run_in_background`; tarda varios minutos). En orden, y cada paso queda registrado:
   1. Controles: el próximo versionCode es `N`, hay notas en todos los idiomas, el árbol está limpio, Cafecito corre.
   2. `release.py bump` → `release.py build` (tests + `bundleRelease` + firma verificada).
   3. Commit `Bump version to <name> (<N>)` con solo el `build.gradle`, después `git push`, y verifica que HEAD = remoto.
   4. Ensayo (`release.py publish` sin `--yes`; Google valida) y luego la publicación con `--yes`. Verifica que Play muestre `N` en producción.
   5. Cafecito en «No suspender nunca» (si no lo estaba) + un pedido (`hold`) atado al vigilante.
   6. Mantenimiento `true`: lo escribe, lo publica y **espera a que la URL pública lo sirva**.
   7. Lanza el **vigilante**, un proceso independiente (WMI, sin ventana): sobrevive aunque se cierre Claude.

   Si un paso falla, `ship` se detiene y explica qué pasó. Corregir y reanudar con **`ship --version-code N --resume`**, que sigue desde el paso que falló. Nunca repetir `release.py publish` a mano: un versionCode subido no se reutiliza.
5. **`deploy.py wait`** en segundo plano. Termina cuando hay algo que contar:

   | Salida | Significa | Qué hacer |
   |---|---|---|
   | 0 | **Listo**: publicada, mantenimiento `false` verificado, Cafecito restaurado | Informar |
   | 2 | **Requiere al usuario** (`attention`): aprobada sin publicar (publicación gestionada), cambios sin enviar a revisión, borrador | Decirle exactamente qué tocar en Play Console y volver a `wait` |
   | 1 | **Detenido**: rechazada, ya no está en producción, otra versión más nueva, 7 días sin publicarse, o no se pudo quitar el mantenimiento | Informar; **el mantenimiento sigue activo** hasta que el usuario decida |
   | 3 | El vigilante no corre (reinicio, cierre) | `deploy.py resume`, y luego `wait` otra vez |

## Cómo se decide que ya está en producción

El vigilante revisa cada `interval_minutes` y solo da la versión por publicada si se cumplen **las dos cosas a la vez**:

- La **API de revisión de Play** (`tracks.releases.list`) dice `published` para **ese versionCode**.
- La **ficha pública** de Play Store, en dos países (`en/US` y `es/BO`), ofrece **ese versionName** en su campo de versión (`"141":[[["<versión>"]]`, no en un texto suelto de la página).

Además, se debe repetir en una segunda verificación 1 min después. Cualquier dato ilegible (red, API, formato) cuenta como «desconocido» y nunca alcanza para decidir. Un rechazo o una anomalía solo detienen la vigilancia si se repiten en la verificación siguiente (10 min después). La lógica está en `scripts/checks.py`, con tests (`python -I -m unittest discover -s tests`).

**Nunca** decidir por el estado de la pista (`completed` aparece apenas se publica, con Google todavía revisando: el error del 26.11.19) ni buscando la versión en el HTML.

## Otros comandos

| Comando | Qué hace |
|---|---|
| `status` | Fase, pasos hechos, última verificación, si el vigilante corre, mantenimiento local y publicado |
| `check [--version-code N --version-name X]` | Una verificación ahora; no cambia nada |
| `resume` | Vuelve a lanzar un vigilante caído |
| `stop` | Deja de vigilar y restaura Cafecito; el mantenimiento queda como está |
| `maintenance on\|off\|status` | A mano. Se niega mientras hay un vigilante (salvo `--force`) |

Estado y registro: `<carpeta de datos>/deploy/state.json` y `deploy.log` (cada verificación con su motivo).

## Reglas

- Producción solo cuando el usuario lo pide. El ensayo debe pasar antes de publicar: si falla, `ship` se detiene sin publicar nada.
- No cambiar el mantenimiento ni Cafecito a mano mientras hay un vigilante. Él los restaura al confirmar.
- Si Cafecito no corre, no empezar: la PC se podría suspender durante la espera.
- Credenciales: solo en el Administrador de credenciales de Windows (las usan play-console y el script de publicación de la app). Nunca en el repo ni en el chat.

## Archivos

- `scripts/deploy.py` (orquestador y vigilante), `scripts/checks.py` (decisiones puras), `tests/test_checks.py`.
- Respaldo central de todos los skills: `D:/Projects/skills/` (con historial git). Después de cambiar el skill, copiarlo ahí.
