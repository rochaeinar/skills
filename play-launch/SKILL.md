---
name: play-launch
description: Publica una app Android en Google Play casi sin intervención, en tres etapas que nunca se mezclan - 1) GENERAR todo sin tocar Play Console (análisis del build release, respuestas de todas las declaraciones con evidencia en el código y la regla de Google, textos de la ficha y de las declaraciones, capturas, imagen destacada, videos con Maestro, CSV de seguridad de los datos, AAB firmado) con controles automáticos; 2) el usuario REVISA en una página (los textos primero, editables) y aprueba, por app o en lote; 3) después de que el usuario inicia sesión, Claude EJECUTA exactamente lo aprobado - API oficial para la ficha, testers, versiones y seguridad de los datos, y scripts de Playwright en el navegador dedicado del usuario para las pantallas sin API - verificando cada pantalla y guardando evidencia; luego sigue la prueba cerrada, la solicitud de producción y la revisión de Google con un pase diario. Úsalo cuando pidan "publicar la app en Play", "lanzar una app nueva", "subir la app por primera vez", "llenar el contenido de la app / declaraciones / clasificación", "preparar todo para Play", "pipeline de publicación" o "estado de las apps en Play".
---

# Lanzar apps en Google Play (generar → revisar → ejecutar)

**Antes del primer uso en una PC o con una cuenta de desarrollador nueva: `SETUP.md`.** Plan y razones: `D:/Documents/Apps/plan-publicacion-automatica.md`.

Scripts (con `python`, **sin `-I`**: usan Playwright y `cryptography` del sitio de usuario):
- `scripts/launch.py`: expediente, análisis, controles, revisión, aprobación, estados, pase diario, políticas.
- `scripts/console.py`: el navegador dedicado (abrir, cuenta, capturas, pantallas sin API).
- `play-console/scripts/play.py`: todo lo que tiene API (ficha, imágenes, AAB, pistas, `details`, `data-safety`, `testers`, `release-status`, `reviews`).

Cada app guarda su estado en `D:/Documents/Apps/<App>/play/launch/`: `expediente.json` (todo lo que se enviará), `facts.json` (lo que dice el build), `check.json`, `approval.json`, `state.json`, `texts/`, `evidence/<fecha>/`, `console-log.txt`.

## Etapa 3 es autónoma (no preguntar)

Con la aprobación válida y la sesión iniciada, Claude **ejecuta todo de corrido sin pedir confirmaciones**: crear la app, firma, primer AAB, declaraciones, ficha, prueba cerrada y envío a revisión. Lo aprobado ya es la autorización. Solo se detiene si (a) falta algo que solo el usuario puede dar (contraseña, archivo personal), (b) una pantalla pide algo que no está en lo aprobado o contradice la evidencia, o (c) una acción afectaría a otras apps o a la cuenta (p. ej. políticas de Google Cloud). Si un camino falla (p. ej. la API sin permiso), usa otro (la consola) sin preguntar. Al final, un solo informe con lo hecho, la evidencia y lo pendiente. Producción sigue necesitando confirmación o preaprobación (día 14).

## Guiar al usuario (Claude lleva el proceso, no el usuario)

- **Claude corre todos los comandos** (abrir el navegador dedicado, `whoami`, `next`, pantallas, API). Al usuario solo se le piden acciones físicas o personales: iniciar sesión, escribir una contraseña, subir un archivo a su Drive, aprobar. Una a la vez, con el paso exacto (qué abrir, qué botón, qué pegar dónde) y qué decir al terminar.
- **Antes de cada acción importante o sin vuelta atrás** (crear la app, la clave de firma, enviar a revisión, pedir producción) explicar en 2-3 líneas qué va a pasar y qué queda fijo (p. ej. "el paquete queda registrado para siempre; el certificado se fija en el paso siguiente, no aquí"), sobre todo si la pantalla muestra algo nuevo (recuadros, avisos, opciones por defecto). Nunca pasar por encima de un recuadro o aviso de la consola sin leerlo y contarlo.
- Cada decisión pendiente va con la opción recomendada y su porqué; si el usuario no contesta, seguir con lo que no depende de ella.
- El usuario nunca debería tener que preguntar "¿y ahora qué?" o "¿dónde?": si lo pregunta, la respuesta anterior estuvo incompleta.

## Informar al usuario (siempre, al terminar cualquier paso)

El usuario no sabe en qué etapa está ni dónde mirar si no se lo dicen. **Cada respuesta que cierra un paso termina con `launch.py next`** (o su contenido) en palabras simples:

1. **En qué etapa está cada app** (1 generar · 2 tu revisión · 3 ejecución · 4 prueba y producción).
2. **Dónde revisar**: el enlace de la página de revisión (`state.json` → `review_url`), las rutas exactas de los archivos que tiene que mirar o subir.
3. **Qué tiene que hacer él**, en pasos numerados y concretos (qué botón, qué decirle a Claude al terminar).
4. **Qué falta y quién lo resuelve** (Claude o él), incluidos los pendientes que bloquean la aprobación.
5. Las decisiones que se le piden, una por una.

Nunca terminar con "falta la etapa 2" sin el enlace y los pasos. La revisión puede empezar con hasta 3 pendientes (`MAX_PENDING_FOR_REVIEW`): la página los muestra en rojo y no deja aprobar hasta resolverlos.

## Reglas que no cambian

- **Las etapas no se mezclan.** Nada llega a Play Console antes de la aprobación; en la etapa 3 no se genera ni se reescribe nada. Si falta algo, se vuelve a la etapa 1 para eso y a la 2 para revisarlo.
- **Fail-closed.** Toda respuesta del expediente lleva `evidence` (`archivo:línea` o salida del build) y `rule` (URL de Google). Sin las dos, `check` falla. Si una pantalla pide algo que no está en el expediente, se detiene y se pregunta: nunca se inventa una respuesta.
- **Siempre la verdad.** Las declaraciones describen lo que hace el build release, no lo que se quisiera. Una respuesta dudosa se pregunta al usuario.
- **Nada para ocultar la automatización**: ni navegadores anti-detección, ni huellas falsas, ni testers falsos o intercambiados. La sesión es la del usuario, iniciada a mano, en un navegador visible; una pestaña y una app a la vez, a ritmo humano, mismo equipo y red.
- **Nunca automatizar**: crear la cuenta, pagar, verificar la identidad, aceptar acuerdos, el inicio de sesión, ni contraseñas (la de la clave para PEPK la escribe el usuario en una ventana aparte).
- **Ritmo de una cuenta nueva** (plan §6): primero una app hasta producción, luego 1 por semana; subir el ritmo solo sin avisos de política.
- **Producción**: solo con aprobación válida y, si `production_criteria.preapproved` es `false`, con la confirmación del usuario el día 14.

## Etapa 1: generar (sin Play Console, sin la sesión del usuario)

1. `launch.py init D:/Documents/Apps/<App>`: crea el expediente y registra la app en `play-console` (perfil `profiles.play` de `app.json`).
2. Build release: `./gradlew :app:assembleRelease :app:bundleRelease` en el repo (firma de `app-init`). Escribir la ruta del AAB en `expediente.aab`.
3. `launch.py analyze --app <carpeta>`: lee el APK release con `aapt2` (permisos, servicios en primer plano, `targetSdk`) y las dependencias (inventario de `app-website`, `web.py licenses`). Deriva lo mecánico: ID de publicidad, anuncios, servicios en primer plano, permisos sensibles.
4. **Claude responde el resto** en `expediente.json`, leyendo el código de la app y la copia de la política en `policies/snapshots/` (no de memoria): `privacy_policy`, `app_access`, `content_rating` (cada respuesta del cuestionario IARC), `target_audience`, `data_safety`, `news_app`, `government_app`, `financial_features`, `health_apps`, `category`. Cada una con `value`, `evidence`, `rule` y `"status": "answered"`. Lo que dependa de una decisión del usuario (edad mínima, correo público) se le pregunta.
5. **Textos** (los escribe Claude, verificados en el código; reglas de `play-console` y `REGLAS-FICHA.md` si la app las tiene):
   - Ficha por idioma: `play/listing/<lang>/title.txt` (≤ 30), `short.txt` (≤ 80), `full.txt` (≤ 4000).
   - Notas: `play/changelogs/<lang>/default.txt` (≤ 500).
   - Declaraciones: `launch/texts/fgs-<tipo>.txt` por servicio en primer plano (y `expediente.texts.fgs_<tipo>`), `app-access.txt`, `tester-message.txt`.
6. **Capturas de la tienda (regla del usuario):** siempre con la **resolución que captura el teléfono**, sin escalar ni recortar el contenido. Solo se quitan la barra de estado (hora, batería) y la de navegación, y se completa el ancho con el color de fondo de la app lo mínimo para no pasar de 2:1. **No** se rehacen en 9:16 aunque la consola escriba "16:9 o 9:16": la consola acepta hasta 2:1 (probado el 2026-11-15). Con un teléfono de 720 px no califican para la promoción de Play (pide 1080 px por lado); eso se acepta.
   **Recursos** (skills existentes): capturas por idioma con Maestro en `play/images/<lang>/phoneScreenshots/` (y tablets 7"/10"), ícono 512 y `featureGraphic.png` (`play-feature-graphic`), video promocional (`promo-video`, el gasto se aprueba en la revisión), **video de cada servicio en primer plano** (flujo Maestro del uso real + `screenrecord`, subido oculto; el enlace va en `expediente.videos.fgs_<tipo>`).
7. **Seguridad de los datos**: el CSV con los ids de Play (`launch/data-safety.csv`). La plantilla se exporta una vez desde Play Console (*App content > Data safety > Export to CSV*) y se guarda en `templates/data-safety-template.csv`; Claude la llena desde el análisis. **Cuentas (obligatorio desde 2026-12):** `PSL_SUPPORTED_ACCOUNT_CREATION_METHODS` (sin cuentas: `PSL_ACM_NONE` = TRUE) y, solo con `PSL_ACM_NONE`, `PSL_HAS_OUTSIDE_APP_ACCOUNTS` (TRUE/FALSE); sin esa respuesta la API da "Response missing for PSL_SUPPORTED_ACCOUNT_CREATION_METHODS". Un inicio de sesión de Google solo para el respaldo en Drive no es una cuenta de la app.
8. `launch.py check --app <carpeta>`: límites de caracteres, palabras prohibidas por la política de metadatos, tamaños de imágenes, declaraciones con evidencia y regla, coherencia (anuncios y analítica del build contra lo declarado, video y texto por servicio en primer plano, `targetSdk` mínimo, CSV, AAB, contacto), y que la política de privacidad responda. **Sin errores** pasa a `generated`.

## Etapa 2: revisión del usuario

1. `launch.py review-export --app <carpeta> [--app ...] --out <scratchpad>/review`: datos de la página (un documento por texto, imagen, video, declaración y la configuración), las imágenes y los pendientes de `check.json` (hasta 3; se ven en rojo y bloquean la aprobación).
2. Copiar `templates/review.html` a esa carpeta y publicarlo con la herramienta Artifact (la primera vez con `icon: "checklist"`), `files` = el mapa de `files.json`, `capabilities: {db: {}, user: {}}`. Después, cargar los datos con `ArtifactData` `batch` por cada lista de `batches.json` (escrituras `set` con `file_path`, rutas con `/`), y una lectura `list` de `apps` para comprobar. Una sola página sirve para todas las apps del lote: actualizarla publicando el mismo archivo.
3. `launch.py review-published <url> --app <carpeta> [--app ...]`: guarda el enlace en cada app e imprime el mensaje para el usuario. Dárselo tal cual (ver "Informar al usuario"). En la página ve **los textos primero**, editables, con su conteo y el idioma base al lado; marca cada texto como revisado, deja notas y aprueba por app o todas.
   - **Lo que solo el usuario puede dar** (enlace del video de una declaración, correo de contacto...) va como **campo en la sección "Lo que falta de ti"**, arriba de todo, con los pasos en español para conseguirlo (`user_inputs` en `launch.py`; agregar ahí cada caso nuevo). Nunca pedirlo solo en el chat ni dejarlo como un error técnico en rojo: el usuario tiene que poder pegarlo en la página. La aprobación queda bloqueada hasta que el campo sea válido.
   - **Actualizar una página ya publicada sin pisar al usuario**: nunca volver a escribir con `set` los documentos que ya existen (borraría sus ediciones y sus "Revisado"). Exportar a otra carpeta y escribir solo los documentos nuevos (`set`) y los cambios puntuales (`update` con `if_version`, p. ej. `pending` de `apps`); la plantilla se republica con el mismo archivo.
4. `ArtifactData list` de `items`, `apps` y `approvals` con `out_dir=<scratchpad>/review-in`, y `launch.py review-import --from <scratchpad>/review-in`: aplica los textos editados a sus archivos, guarda las notas en `review-notes.md` y registra la aprobación con el hash de todos los archivos. **Con notas no se registra la aprobación**: Claude las aplica, vuelve a correr `check` y `review-export`, y el usuario aprueba de nuevo.
5. `launch.py approval`: la aprobación vale mientras ningún archivo cambie. Cualquier cambio posterior la anula.

## Etapa 3: ejecución (después de que el usuario inicia sesión) — sin cortes

**Garantía:** después de la firma no hay ninguna pregunta. Todo lo que la consola pide sale del expediente aprobado; lo que la consola pregunte y no esté en el expediente es un hueco de la etapa 1 (agregarlo a `templates/expediente.json`, a los controles de `launch.py` y a `console_flows.py`), nunca una pregunta en vivo. Preguntas que aparecen solo en la consola y ya están en el expediente: correo del certificado IARC (`iarc_email`), lista de testers (`testers_list`), declaración de recursos de IA de la ficha (`declarations.ai_assets`), opción de cada servicio en primer plano. La **única** parada es la contraseña de la clave (PEPK), que escribe el usuario.

Orden exacto (Claude corre todo; `--app D:/Documents/Apps/<App>`):

1. `console.py whoami --profile <perfil>` (abre el navegador con `console.py open` si no está; si la cuenta no está vinculada, `console.py bind`). `launch.py approval` debe dar OK.
2. **Una vez por cuenta**, si `play.py status` dice "No key": cuenta de servicio (ver `play-console/SETUP.md`, *Hallazgos*: proyecto sin organización y sin facturación, excepción de la política de claves solo en ese proyecto, permisos de la cuenta para todas las apps). Lo hace Claude en el navegador dedicado.
3. `console.py run create_app` → `console.py bind-app`.
4. **Firma** (`references/firma-en-play.md`): Protegido con Play → Firma de apps → Cambiar clave → "Exportar y subir una clave desde un almacén de claves Java" → Claude baja PEPK y la clave pública → abre una ventana de PowerShell con el comando listo → **el usuario escribe la contraseña** → Claude sube `output.zip`, guarda y compara las huellas.
5. Si la web tiene cambios aprobados (p. ej. documentos legales), `web.py legal` → `deploy --prod --yes` antes de declarar la URL de privacidad.
6. Primer AAB: `play.py release <aab> --track internal --yes` → `launch.py verify-signing --version-code <N>` (debe dar OK) → `play.py data-safety <csv> --yes` → `play.py promote --from internal --to alpha --draft --yes`.
7. `console_flows.py all`: declaraciones del contenido de la app, configuración de la tienda (categoría y contacto), ficha predeterminada en cada idioma (textos, ícono, gráfico, capturas **una por una**), etiquetas de IA, prueba cerrada (lista de testers, todos los países), notas de la versión en cada idioma, y **envío a revisión**. Cada paso deja captura en `evidence/<fecha>/`. Si un paso falla, se corrige el flujo (se graba con `console.py goto`/`snapshot`), se respalda el skill y se sigue: no se le pregunta nada al usuario.
8. `launch.py set-state in-review-by-google` (lo hace `send-review`) y el mensaje para los testers con el enlace `https://play.google.com/apps/testing/<paquete>` en `launch/texts/tester-message-ready.txt`.
9. Un solo informe final al usuario.

Reglas de la consola aprendidas (no repetir los errores):
- La API **no** edita la ficha hasta que existe la ficha predeterminada creada en la consola (404/403 engañosos): `console_flows.py listing` la crea.
- Una app nunca revisada solo acepta versiones en **borrador** en la prueba cerrada (`--draft`).
- `play.json` debe tener todos los idiomas antes del primer AAB (lo hace `init`), o la versión sube con notas en un solo idioma.
- Capturas: la resolución del teléfono, sin barras, hasta 2:1 (regla del usuario; la consola dice "16:9 o 9:16" pero acepta 2:1).
- La encuesta de Play Console tapa botones: `console.py` la quita sola. Las conexiones se cortan a veces: todo reintenta.
- Formularios: guardar después de cada idioma ("Guardar como borrador"), porque *Descartar* borra lo subido sin guardar. Los ensayos nunca dejan formularios llenos.

## Después: prueba cerrada, producción, revisión

- `launch.py tick` (diario, Programador de tareas; ver SETUP.md): consulta el estado de revisión por API, cuenta los días de la prueba cerrada y avisa lo que necesita al usuario. Nunca toca pantallas.
- Día 14 (≥12 testers): las respuestas del formulario "Solicitar acceso a producción" las redacta el skill **`play-production-access`** desde la prueba real (commits, versiones, comentarios de los testers) en `launch/texts/production-answers.md`; el usuario las copia y envía.
- Aprobada: `play.py promote --from alpha --to production --rollout <production_rollout> --yes`, luego subir al 100 % (`app-release`).
- `launch.py status`: todas las apps y su estado. `launch.py next`: lo mismo en palabras para el usuario (dónde revisar, qué hacer, qué falta).

## Políticas

`launch.py policies fetch` (semanal, y antes de cada etapa 1): copia con fecha de cada página de `policies/sources.json` en `policies/snapshots/<id>/`. Si una cambió, `policies/changes.json` dice cuál y a qué respuestas afecta: Claude lee el cambio, revisa esas respuestas en cada app y, si cambian, la app vuelve a la etapa 2. `rules/metadata.json` (palabras prohibidas, `targetSdk` mínimo, SDK de anuncios y analítica) se actualiza con lo que digan las políticas.

## Errores frecuentes

| Error | Qué hacer |
|---|---|
| `check`: "not answered" | Responder esa declaración en el expediente con `value`, `evidence`, `rule` y `"status": "answered"` |
| `review-export`: "stage 1 is not complete" | Corregir los errores de `check.json` y correr `check` |
| `run`: "approval files changed after the approval" | Algo cambió después de aprobar: `check` → `review-export` → el usuario aprueba de nuevo |
| `run`: "WRONG ACCOUNT" | El navegador tiene otra cuenta abierta: el usuario cambia de cuenta; nada se tocó |
| `run`: "STOPPED" con captura y `.aria.yaml` | La pantalla cambió: leer ambos, corregir `screens/<pantalla>.json`, `--dry-run`, y repetir |
| "The dedicated browser is not running" | `console.py open --profile <perfil>` |
| `play.py`: HTTP 404 en una edición | La app aún no tiene su primer AAB (pantalla `first_aab`) |

## Progreso e idempotencia

Cumple `~/.claude/skills/app-orchestrate/references/contrato.md`: registra su avance en `D:\Documents\Apps\<App>\PROGRESO.md` con `progress.py` (`begin`/`note`/`decide`/`todo`/`done`), etapa `play-generar`, `play-revision`, `play-ejecutar`, `prueba-cerrada` y `produccion`. Si `begin` dice que falta una etapa anterior, avisar cuál y no seguir salvo que el usuario lo decida. Lee el modo (estándar/fast/ultra, automático) de `PROGRESO.md` y aplica `app-orchestrate/references/modos.md`. Idempotente: el estado propio sigue en `play/launch/state.json` y la aprobación por hash; `PROGRESO.md` refleja cada cambio de etapa. El día 14, las respuestas del formulario de producción las hace el skill `play-production-access` (etapa `acceso-produccion`).

## Archivos

- `scripts/launch.py`, `scripts/console.py`, `scripts/console_flows.py` (flujos de la consola sin API, grabados en es-419), `templates/expediente.json`, `templates/review.html`, `rules/metadata.json`, `policies/sources.json`, `policies/snapshots/`, `screens/` (pantallas grabadas y `README.md`), `SETUP.md`. `accounts.json` (perfil → cuenta y puerto) y `last-tick.json` son por PC.
- Respaldo central de todos los skills: `D:/Projects/skills/` (con historial git). Después de cambiar el skill, copiarlo ahí; no hacer copias en otros lugares.
