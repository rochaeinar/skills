# Skills de Claude Code

Copia de seguridad de los skills propios. Claude Code los carga desde `%USERPROFILE%\.claude\skills\` (Windows) o `~/.claude/skills/` (macOS y Linux): esta carpeta es el respaldo y el historial. **`python sync_skills.py`** dice qué difiere; **`--apply`** lo instala.

## Nombres: familia-acción

`app-*` construir la app · `play-*` Google Play · `promo-*` marketing · `bible-*` solo Bible Versions · `cafecito`, `explain`, `repo-create` utilidades.
Renombrados el 2026-12-09 (el script de sincronización renombra las carpetas instaladas): orchestrate → `app-orchestrate`, feature-architect → `app-architect`, app-screen-design → `app-design`, app-design-implementation → `app-build`, bugfix → `app-bugfix` (el `bugfix` del repo de Bible Versions sigue siendo su skill de proyecto), android-release → `app-release`, cloudflare-site → `app-website`, app-promo-video → `promo-video`, ad-creator → `promo-ad`, play-image-text → `play-screenshots`.

## El ciclo de una app

`/app-orchestrate <App>` dice en qué etapa está la app y qué sigue, y lo anota en `D:\Documents\Apps\<App>\PROGRESO.md` (un solo archivo para parar y retomar). Orden: `app-init` → (`app-architect`) → `app-design` → `app-build` → `app-website` (legal en la app) ‖ capturas → `play-feature-graphic` → `play-screenshots` ‖ `promo-video` → `promo-ad` ‖ `app-website` (sitio) → `play-launch` → 14 días → `play-production-access` → producción. Ciclos: `app-release`, `app-bugfix`. Detalle: `app-orchestrate/references/flujo.md`; carpetas: `app-orchestrate/references/carpetas.md`.

| Skill | Qué hace | Configuración |
|---|---|---|
| `app-orchestrate` | Dirige el ciclo completo de una app: etapas y dependencias (`flujo.json`), `PROGRESO.md` único con decisiones y pendientes, modos estándar/fast/ultra y automático (todas las preguntas y aprobaciones de pago al principio), trabajo en paralelo con agentes y scripts, Cafecito para la PC despierta; hace la etapa de capturas | `app-orchestrate/SKILL.md` |
| `app-architect` | Arquitectura e infraestructura de un feature móvil complejo antes de diseñar o programar (hardware, segundo plano, sincronización, datos, pagos, políticas): opciones, spike, robustez, ADRs | `app-architect/SKILL.md` |
| `app-bugfix` | Bug o crash con causa raíz, lógica extraída, test de regresión que falla antes y pasa después; usa el `bugfix` del proyecto si existe | `app-bugfix/SKILL.md` |
| `play-production-access` | Respuestas humanas, concretas y con evidencia para el formulario de acceso a producción al terminar la prueba cerrada de 14 días, listas para copiar y pegar | `play-production-access/SKILL.md` |
| `explain` | Explica cualquier cosa en 1-2 líneas simples | `explain/SKILL.md` |
| `app-init` | Primer skill de cada app: carpeta de datos `D:\Documents\Apps\<App>\` con `app.json` y la referencia desde el repo, certificado de subida sin contraseñas en disco (Administrador de credenciales, respaldo en Bitwarden paso a paso), firma Gradle para Groovy y Kotlin DSL, proyecto base Kotlin + Compose, librerías propias, `CLAUDE.md` y `.claude` con las reglas comunes, marca y paquete, perfiles de Play/Cloudflare/YouTube y repo en Bitbucket por la API; ordena paso a paso un repo existente y termina con un resumen | `app-init/SETUP.md` |
| `play-feature-graphic` | Imagen destacada de Google Play (1024×500) desde capturas reales, en varios idiomas | `play-feature-graphic/SETUP.md` |
| `play-console` | Ficha de Play Store (textos, video, ícono, imagen destacada, capturas) y versiones (AAB, pistas, notas, lanzamiento escalonado) desde archivos, para varias cuentas de desarrollador | `play-console/SETUP.md` |
| `play-launch` | Publicación de apps nuevas en Google Play casi sin intervención, en tres etapas: genera todo sin tocar Play Console (análisis del build release, declaraciones con evidencia y regla de Google, textos, capturas, videos, CSV de seguridad de los datos) con controles automáticos; el usuario revisa en una página (textos primero, editables) y aprueba; tras su inicio de sesión ejecuta lo aprobado por la API y con Playwright en un navegador dedicado, verifica y guarda evidencia; sigue la prueba cerrada, producción y la revisión con un pase diario y vigila los cambios de las políticas | `play-launch/SETUP.md` |
| `app-release` | Versión nueva a Google Play de punta a punta: versión = fecha de hoy y código verificado contra Play, tests, AAB release firmado, notas por idioma y publicación con `play-console` | `app-release/SETUP.md` |
| `bible-play-deploy` | Deploy a producción sin supervisión: preflight con prueba real de la vigilancia, notas aprobadas al inicio, bump + build firmado, commit y push de la versión, ensayo y publicación (`app-release`), modo mantenimiento en el CDN verificado en la URL pública. Después, un vigilante independiente (WMI, sobrevive al cierre de Claude) revisa cada 10 min y solo quita el mantenimiento cuando la API de revisión dice `published` para ese versionCode y la ficha pública ofrece ese versionName, dos veces seguidas. Mantiene la PC despierta con `cafecito` y al final la devuelve a su modo. Se reanuda si algo falla | `bible-play-deploy/SKILL.md` (sección `deploy` del `play.json`) |
| `repo-create` | Repositorio privado en Bitbucket para cualquier carpeta (apps, webs, scripts) por la API, idempotente y con plan previo: git init, origin, `.gitignore` según lo detectado y siempre los secretos, workspace y proyecto (o uno nuevo); primer commit y push solo si se pide, con revisión de secretos y el token del Administrador de credenciales (`Bitbucket-API`, el mismo de `app-init`) sin escribirlo en disco | `repo-create/SKILL.md` (`config.json` por PC desde `config.example.json`) |
| `cafecito` | Que Windows no se suspenda mientras un programa o Claude espera sin trabajar: pedidos con vencimiento y pid (`hold`/`unhold`), estado y «No suspender nunca» de la app Cafecito (`D:\Projects\cafecito`), para cualquier skill o script | `cafecito/SKILL.md` |
| `app-website` | Web oficial de cada app (Astro estático, un subdominio por app) en Cloudflare Pages desde un monorepo, con varias cuentas de Cloudflare: análisis de la app, capturas, mockups en Claude Design, controles de calidad y deploy con wrangler; integra la app con su web: privacidad, términos y licencias de código abierto redactados desde el código, mostrados en Markdown en el Acerca de de la app (Compose o Views) con el enlace al sitio, la privacidad publicada en la web y su URL registrada en la carpeta de Play | `app-website/SETUP.md` |
| `promo-video` | Videos promocionales de apps (TikTok, Reels, Shorts, YouTube y Google Play): grabación con Maestro, voz y música con ElevenLabs, gancho con IA (fal.ai), edición con Remotion, control de calidad y subida a YouTube | `promo-video/SETUP.md` |
| `promo-ad` | Anuncio intersticial web (custom_web) de cada app a partir de su video promocional vertical: mismo gancho de IA, mismas frases, cuadros reales de las grabaciones en un teléfono animado y cierre con el logo, en inglés y español, con control de calidad por capturas; si no hay video, hace antes las etapas gratis de `promo-video` | `promo-ad/SKILL.md` |
| `bible-download` | Paso 1 de 5 de los idiomas de Bible Versions: Biblias de Bible.com (capítulo por capítulo, con caché) o de getBible (un pedido) a `Modules\languages\<idioma>\sources\` y su registro | `bible-download/SKILL.md` |
| `bible-language-pack` | Paso 2: idiomas nuevos de Bible Versions, uno a la vez: Biblias descargadas → numeración KJV, validación de calidad (reporte + hoja de revisión humana), criterio pastoral y paquete `.obb` (también en/es/es-lite) con la regla de versiones | `bible-language-pack/SETUP.md` |
| `bible-devotional-translate` | Paso 3: reflexión diaria de Bible Versions (`coffee_es.dev`) en otros idiomas: traducción desde el español con el inglés de apoyo, por tandas e incremental (solo filas nuevas o cambiadas), validación y módulo con Id registrado en el paquete del idioma y `languages.json` | `bible-devotional-translate/SETUP.md` |
| `bible-language-ship` | Paso 4: del paquete validado a "listo para publicar": subida a R2 y manifiesto, idioma en la app (voz, interfaz, Acerca de con los créditos de los módulos), web (sin deploy), ficha y capturas de Play, test Maestro del texto bíblico; pensado para correr sin parar idioma por idioma | `bible-language-ship/SETUP.md` |
| `app-design` | Diseño de pantallas de apps en Claude Design: revisión profunda de todo el código (o de un texto), mejoras reales como PO, archivo de preguntas resuelto antes de empezar y luego diseño autónomo por flujos con todos los estados y comportamientos, teléfono/tablet en vertical y horizontal, claro/oscuro y 30 idiomas | `app-design/SKILL.md` |
| `app-build` | Implementación al 100 % de un diseño de Claude Design (cada pantalla, estado y comportamiento; teléfono/tablet, vertical/horizontal, claro/oscuro, idiomas) con arquitectura limpia y SOLID, unit tests solo donde protegen lógica, humo por pantalla, Maestro de todas las pantallas en paralelo en varios dispositivos, dobles reales de las interfaces externas (p. ej. una PC Bluetooth HID) y QA final hasta dejarla lista para Google Play; preguntas al principio y luego trabajo autónomo, reintentando el dispositivo cada 10 min | `app-build/SKILL.md` |

Los cuatro skills bible-* comparten la carpeta de datos `D:\Documents\BibleVersions\Modules\` (con su `config.json` y un `README.md` del flujo completo); cada uno se ejecuta solo y no llama a los otros.

## Instalar en otra PC

1. `python D:\Projects\skills\sync_skills.py --apply` (o copiar cada carpeta de skill a `%USERPROFILE%\.claude\skills\`):
   ```powershell
   Copy-Item -Recurse D:\Projects\skills\app-init, D:\Projects\skills\promo-video, D:\Projects\skills\promo-ad, D:\Projects\skills\play-feature-graphic, D:\Projects\skills\play-console, D:\Projects\skills\play-launch, D:\Projects\skills\app-release, D:\Projects\skills\bible-play-deploy, D:\Projects\skills\cafecito, D:\Projects\skills\repo-create, D:\Projects\skills\app-website, D:\Projects\skills\bible-download, D:\Projects\skills\bible-language-pack, D:\Projects\skills\bible-language-ship, D:\Projects\skills\bible-devotional-translate, D:\Projects\skills\app-design, D:\Projects\skills\app-build "$env:USERPROFILE\.claude\skills\"
   ```
2. Seguir el `SETUP.md` de cada skill (herramientas, cuentas y claves). **Las claves nunca están en esta carpeta**: se crean de nuevo en cada PC, en el Administrador de credenciales de Windows.
3. Abrir una sesión nueva de Claude Code: los skills aparecen en la lista. Para usarlos, pedir por ejemplo "haz un video promocional de mi app" o "genera la imagen destacada de Play".

## Mantener el respaldo al día

Después de cambiar un skill, copiarlo otra vez aquí (sin `remotion/node_modules` ni `__pycache__`, que se regeneran solos) y hacer commit.

## Ejemplo real

Bible Versions (`com.timeless.bible`): configuración en `D:\Documents\BibleVersions\Images\promo-video\video.json` y `...\feature-graphic\feature-graphic.json`; flujos de grabación en `D:\Projects\Android\bible-versions\.maestro\promo\`; historia y decisiones en `plans/promo-video-skill-plan.md` de ese repo.
