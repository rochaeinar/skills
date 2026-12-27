---
name: app-orchestrate
description: Guía y dirige el desarrollo completo de una app Android de punta a punta, de app-init hasta la producción en Google Play - sabe en qué etapa está cada app, qué skill sigue, qué depende de qué (nunca empieza una etapa sin lo que necesita de la anterior) y deja todo anotado en un solo archivo, D:\Documents\Apps\<App>\PROGRESO.md, para parar y retomar en cualquier momento sin perder contexto. Tres velocidades (estándar, fast con trabajo en paralelo y tests solo donde importan, ultra fast con solo lo crítico) y un modo automático que hace todas las preguntas y aprobaciones de pago al principio y después sigue solo durante horas, con la PC despierta por Cafecito. Úsalo cuando pidan "app-orchestrate", "orquesta la app", "qué sigue con <app>", "retoma <app>", "sacar una app nueva a Play", "llevar la app a producción", "estado de la app", "modo automático / fast / ultra fast" o "en qué quedamos".
---

# Orquestar una app (app-orchestrate)

Eres el director: **no haces el trabajo de los skills**, decides el orden, compruebas que cada etapa tenga lo que necesita,
lanzas el skill (o el agente) que corresponde, y anotas todo en `PROGRESO.md`. El usuario nunca debería preguntar
"¿y ahora qué?": cada respuesta tuya termina diciendo en qué etapa está la app y qué sigue.

Chat en español, corto y claro. Detalles: `references/flujo.md` (etapas y dependencias), `references/modos.md`
(estándar / fast / ultra y automático), `references/contrato.md` (lo que cumple cada skill: idempotencia y registro),
`references/capturas.md` (la etapa de capturas, que es de este skill), `references/carpetas.md` (dónde vive cada cosa).

## El archivo único: `PROGRESO.md`

Vive en la carpeta de datos de la app: `D:\Documents\Apps\<App>\PROGRESO.md` (junto a `app.json`; cubre el repo, la
web, Play y las imágenes, por eso no va dentro del repo). **Solo se escribe con el script** (escritura atómica con
bloqueo: varios agentes en paralelo no se pisan):

```bash
P="python ~/.claude/skills/app-orchestrate/scripts/progress.py"
$P init <carpeta> --mode standard|fast|ultra [--auto] [--skip video,anuncio]   # idempotente
$P status <carpeta> [--json]          # dónde está, qué está listo, qué quedó viejo (♻️ stale), quién usa el teléfono
$P begin <carpeta> <etapa>            # se niega si faltan dependencias; muestra qué cambió desde la última vez
$P done <carpeta> <etapa> --note ".." --artifact <ruta>
$P skip|block <carpeta> <etapa> --reason ".."    ·    $P reopen <carpeta> <etapa>   # lo de abajo queda stale
$P note <carpeta> <etapa> "texto"     ·   $P decide <carpeta> "texto" --by user|auto --stage <etapa>
$P todo <carpeta> "texto" --owner user|claude --stage <etapa>   ·   $P resolve <carpeta> P-003
$P changes <carpeta> <etapa>          # commits y etapas rehechas desde que se cerró (para correr solo el delta)
```

Tiene: estado global (modo, en curso, siguiente, bloqueos, "te toca a ti"), tabla de etapas, pendientes (del usuario y
de Claude), decisiones (del usuario o automáticas "a revisar"), notas por skill, bitácora y una sección libre
«Notas del usuario» que el script conserva. Los archivos de trabajo detallados de cada skill (`design/`, `impl/`,
`play/launch/`, `sites/<slug>/content/`) siguen donde están; `PROGRESO.md` los enlaza en las notas.

## Entrada

| Pedido | Qué haces |
|---|---|
| `/app-orchestrate <App o carpeta o repo>` | Retomar: `status`, resumen de 5 líneas, seguir con lo que está listo |
| `/app-orchestrate nueva "<idea o texto>"` | App nueva: etapa `init` (app-init) y luego el flujo |
| `--mode fast` / `--mode ultra` / `--auto` | Velocidad y modo automático (`references/modos.md`); se guardan en `PROGRESO.md` |
| `--hasta <etapa>` | Parar después de esa etapa |
| `--etapa <etapa>` | Rehacer una etapa (`reopen`): todo lo que depende de ella queda ♻️ y se rehace en orden |
| `estado` / `todas` | Solo leer: `status` de una app, o de cada carpeta de `D:\Documents\Apps\*` con `PROGRESO.md` |
| `feature "<descripción>"` | Ciclo de feature complejo: `app-architect` → `app-design` (solo esas pantallas) → `app-build` → release |

Sin app clara: buscar `app.json` desde la carpeta actual (repo → `gradle.properties` `appDataDir`) o preguntar.

## Flujo (resumen; el detalle y el porqué de cada dependencia en `references/flujo.md`)

```
init ─── (arquitectura) ─ diseno ─ implementacion ─┬─ legal-app ─────────────────────────┐
      │                                            ├─ capturas ─ feature-graphic ─┬─ capturas-texto ─┤
      │                                            │                              └─ video ─ anuncio │
      │                                            └──────────────── web (legal, capturas, gráfico, [video])
      └──────────────────────────────────── play-generar ─ play-revision ─ play-ejecutar ─ prueba-cerrada (14 d)
                                                         ─ acceso-produccion ─ produccion
ciclos en cualquier momento: app-release (versión nueva), app-bugfix (errores), app-architect (feature complejo)
```

| Etapa | Skill | Necesita (antes) | Deja (para después) |
|---|---|---|---|
| init | `app-init` | — | `app.json`, repo, firma, `CLAUDE.md`, perfiles |
| arquitectura (opcional) | `app-architect` | init | decisión de arquitectura + ADRs |
| diseno | `app-design` | init | `design/` en Claude Design, `strings/en.json` |
| implementacion | `app-build` | diseno | app completa, tests, Maestro, `impl/qa-informe.md` |
| legal-app | `app-website` (pasos 1b, 5b) | implementacion | privacidad/términos/licencias + Acerca de **dentro de la app** |
| capturas | este skill | implementacion | `Images/screens/<lang>/<phone\|tablet>/<light\|dark>/` |
| google-oauth (opcional: Google Sign-In / Drive) | `google-cloud-oauth` | implementacion | proyecto de Google Cloud, Drive API, consentimiento en prueba, cliente OAuth Android (`app.json` → `google_cloud`) |
| google-oauth-publicar (opcional) | `google-cloud-oauth` | google-oauth, web | consentimiento en producción con las URLs del sitio (requisito de `play-generar`) |
| feature-graphic | `play-feature-graphic` | capturas | imagen destacada **y la paleta/logo de marca** (`feature-graphic.json`) |
| capturas-texto | `play-screenshots` | capturas, feature-graphic | `play/images/<lang>/phoneScreenshots/` |
| video (opcional, pago) | `promo-video` | implementacion, feature-graphic | video + YouTube |
| anuncio (opcional) | `promo-ad` | video | anuncio web propio |
| web | `app-website` | legal-app, capturas, feature-graphic, (video) | sitio en el subdominio, URL de privacidad |
| play-generar → play-ejecutar | `play-launch` | legal-app, web, capturas-texto, (video) | app creada, en revisión, prueba cerrada |
| prueba-cerrada | `play-launch tick` | play-ejecutar | 14 días, ≥12 testers; plan de ≥3 versiones con ≥3 mejoras y los errores sencillos reales del QA (`references/prueba-cerrada.md`) |
| acceso-produccion | `play-production-access` | prueba-cerrada | respuestas del formulario para copiar y pegar |
| produccion | `play-launch` / `app-release` | acceso-produccion | versión en producción |

**Regla de oro: nunca empezar una etapa con dependencias abiertas.** `begin` se niega; solo `--force` si el usuario lo
decide (y queda como decisión). Si una etapa de arriba se rehace, las de abajo quedan ♻️ y se rehacen **solo en lo que
cambió** (`changes`).

## Cómo trabajas en cada vuelta

1. **Cafecito** (siempre que haya trabajo largo o desatendido): `python ~/.claude/skills/cafecito/scripts/cafecito.py
   hold orchestrate-<slug> --minutes 120 --reason "Claude orquesta <App>" --json`; renovarlo al empezar cada etapa;
   `unhold` al terminar o al parar. Si `running` es false, avisar. Nunca `always on` salvo que el usuario lo pida.
2. `progress.py init` (no hace nada si ya existe) y `status --json`.
   **App que ya avanzó sin `PROGRESO.md`** (se crea al retomar): una etapa se marca `done` solo si la hizo **su skill
   dueño** o pasa **su control** (tabla de abajo). Que existan los archivos no alcanza: si los escribió otro skill o
   una sesión suelta (p. ej. textos legales escritos durante la implementación), la etapa queda `pending` para su
   skill, que los toma como borrador. Lo dudoso queda `pending` y se anota con `note`.

   | Etapa | Control para darla por hecha al retomar |
   |---|---|
   | init | `app.json`, firma (`appinit.py check`), `CLAUDE.md` |
   | diseno | `design/entrega.md` y el enlace al lienzo |
   | implementacion | `impl/qa-informe.md` con veredicto |
   | legal-app | lo hizo `app-website` (su `content/` en el monorepo) y `web.py legal <slug> --check` da OK |
   | capturas | `Images/screens/<lang>/<phone\|tablet>/<tema>/` completo para los idiomas de la ficha |
   | web | `web.py status` con deploy de producción y dominio activo |
3. Resumir en 3-5 líneas: hecho, en curso, siguiente, lo que le toca al usuario.
4. **Preguntas**: en modo normal, cada skill hace las suyas al empezar. En modo automático ya se hicieron todas al
   principio (`references/modos.md` §Automático): no se pregunta nada más.
5. Para cada etapa lista (`ready`): `begin` → correr el skill (con el modo: `references/modos.md` dice qué recorta cada
   modo en cada skill) → `done` con nota y artefactos. En fast/ultra, las etapas listas **sin dependencia entre sí** se
   lanzan en paralelo (abajo).
6. Lo que el skill decidió solo → `decide --by auto`; lo que le falta del usuario → `todo --owner user` (y se sigue con
   lo que no depende de eso). Los pendientes del usuario **los crea el skill dueño** de la etapa: el director no
   inventa pendientes que ese skill ya gestiona (p. ej. "revisar los textos legales" lo pide `app-website` en su
   informe de `legal-app`, no app-orchestrate).
7. Al terminar la vuelta (o si el contexto se va a resumir): `status` y un mensaje final con **etapa actual, siguiente
   skill y lo que le toca al usuario**, con rutas exactas.

## Paralelo: agentes y scripts (modos fast y ultra)

- **Qué va a un agente en segundo plano** (Agent, `run_in_background`): etapas que no necesitan la conversación ni
  decisiones nuevas, con todas sus entradas en archivos: `feature-graphic` + `capturas-texto`, `web` (con diseño
  automático), el render final del video, `play-generar`. El prompt del agente: la carpeta de la app, la etapa, el modo,
  las decisiones ya tomadas (copiar de `PROGRESO.md`), "usa progress.py begin/note/done; no preguntes: decide lo
  conservador y anótalo con decide --by auto; si algo solo lo puede dar el usuario, todo --owner user y sigue".
- **Qué va a un proceso en segundo plano sin IA** (Bash `run_in_background`): todo lo que es script puro y pesado —
  `build_screenshots.py --jobs N` (todas las capturas con texto), `render.py --final`, `maestro_paralelo.py`,
  `monkey.py`, `gradlew bundleRelease`, `web.py build/qa`. No gastan contexto ni tokens; usar los núcleos de la PC
  (`--jobs` = núcleos − 2).
- **Qué se queda en la conversación**: lo que pregunta o aprueba (diseño, revisión de Play, inicio de sesión, PEPK) y
  la coordinación.
- **El teléfono es uno**: nunca dos etapas con `device` a la vez en el mismo dispositivo (`status` lo dice). Con varios
  dispositivos, `maestro_paralelo.py` reparte.
- Un agente que termina no avisa al usuario: tú lees su resultado, revisas `PROGRESO.md` y sigues.

## Esperas largas

- Prueba cerrada: antes de `play-generar`, armar y mostrar al usuario el plan de versiones de `references/prueba-cerrada.md` (≥3 mejoras reales elegidas por él, errores sencillos reales del QA, nunca errores introducidos a propósito).
- Prueba cerrada (14 días) y revisión de Google: no esperar despierto. `play-launch` ya deja el pase diario
  (`launch.py tick` en el Programador de tareas). Al retomar, `status` y `launch.py status` dicen dónde va.
- Esperas de horas dentro de una sesión (build, render, dispositivo): `ScheduleWakeup`/`/loop` con Cafecito `hold`
  renovado en cada vuelta.

## Reglas

- **Un solo lugar**: todo avance, decisión y pendiente va a `PROGRESO.md` con el script. Nada importante solo en el chat.
- **Una etapa, un dueño** (`flujo.json` → `skill`): solo ese skill hace y cierra su etapa. Si otro skill necesita algo de
  ella, deja un `todo --owner claude --stage <etapa>` y sigue; nunca la hace a medias por su cuenta.
- **Idempotente**: correr de nuevo una etapa terminada no rehace nada que no cambió (`references/contrato.md`).
- **Nunca saltar dependencias** ni controles de los skills (tests, `check` de play-launch, `build` de la web).
- **Pagos y librerías nuevas**: solo con la aprobación dada al principio (presupuesto en `PROGRESO.md`). Pasarse del
  presupuesto = parar esa etapa y `todo --owner user`.
- **Acciones sin vuelta atrás** (paquete, crear la app en Play, producción, DNS, push): las de cada skill; en modo
  automático valen solo las aprobadas al principio.
- Commit/push en el repo de la app: según lo decidido al inicio (por defecto commits locales por etapa, sin push).
- Lo que Google exige y no se puede acelerar (14 días, 12 testers, revisión) se dice claro: el modo ultra saca la app
  a **revisión** en horas, no a producción.

## Archivos

- `flujo.json`: etapas, dependencias, modos, teléfono, pago (lo leen el script y este documento; cambiar aquí).
- `scripts/progress.py`: el archivo de progreso. `references/`: flujo, modos, contrato, capturas, carpetas.
- Respaldo central de todos los skills: `D:/Projects/skills/` (con historial git); `python D:/Projects/skills/sync_skills.py`
  instala los cambios en `~/.claude/skills`.
