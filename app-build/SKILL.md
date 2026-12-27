---
name: app-build
description: Implementa al 100 % el diseño de una app móvil (Android por defecto) hecho en Claude Design - cada pantalla, estado y comportamiento, en teléfono y tablet, vertical y horizontal, claro y oscuro, en todos los idiomas - con arquitectura limpia (SOLID, patrones, código mantenible por personas sin IA), unit tests solo donde protegen lógica real, un happy path de humo por pantalla, automatización Maestro de todas las pantallas que corre en paralelo en varios dispositivos, "dobles reales" (emuladores en código de las interfaces externas, p. ej. una PC Bluetooth HID, el teléfono, la base de datos) para que nada bloquee las pruebas, y un cierre con rol de QA hasta dejarla lista para Google Play. Todo lo dudoso o no factible se pregunta al principio; después trabaja solo durante horas (toda la noche), probando en el teléfono conectado o en un emulador ya configurado y reintentando la conexión cada 10 minutos sin dejar de programar. Úsalo cuando pidan "implementar el diseño", "programar las pantallas del diseño", "pasar el diseño de Claude Design a código", "implementar el rediseño", "dejar la app lista para producción según el diseño" o "implementa todo lo de design/".
---

# Implementación de diseños de Claude Design

El objetivo es una app **100 % funcional, usable y lista para subir a Google Play**, idéntica al diseño. No es "que compile" ni "que funcione en el caso feliz": se implementa todo, se prueba como un QA exigente y se entrega código que cualquier persona puede mantener sin IA.

**Reglas de oro**
1. **Nada se omite.** Cada pantalla, variante, estado, diálogo, hoja, menú, snackbar, deslizable, animación, texto y caso borde del diseño se implementa. Si algo no es factible, se pregunta en la fase 2, nunca se deja a medias ni se reemplaza en silencio.
2. **Todo se resuelve al principio.** Después de la fase 2 no se vuelve a preguntar: se trabaja de forma autónoma (horas, toda la noche) y las dudas menores se deciden y se anotan.
3. **Un dispositivo desconectado no detiene el trabajo.** Solo detiene las pruebas en dispositivo real; el código sigue.
4. **Las dependencias externas nunca bloquean las pruebas.** Cada interfaz externa (hardware, otro equipo, red, base de datos, tiempo, permisos) tiene un doble real en código.
5. **Calidad de producción.** Arquitectura clara, SOLID, patrones donde ayudan, clean code; nada de código "de IA" difícil de seguir.

Referencias (leer cada una en la fase donde se usa):
- `references/arquitectura.md`: arquitectura móvil, capas, SOLID, patrones, clean code, Compose, adaptativo, temas, idiomas, errores. **Fase 3 y toda la implementación.**
- `references/dobles-reales.md`: cómo investigar una interfaz real y construir su emulador en código (puertos y adaptadores, escenarios, panel de pruebas). **Fase 1-3.**
- `references/tests.md`: qué merece un unit test y qué no, el happy path de humo por pantalla. **Fase 4-5.**
- `references/maestro.md`: estructura, ids, flujos independientes, paralelo en varios dispositivos, qué automatizar. **Fase 5.**
- `references/dispositivos.md`: teléfono conectado, emuladores existentes, reintento cada 10 minutos. **Fase 0 y 4-6.**
- `references/barras-sistema.md`: edge-to-edge e insets, el error recurrente de controles bajo la barra de navegación: diseño, implementación, unit tests, Maestro y QA. **Fase 1-6.**
- `references/qa.md`: el rol de QA, la lista de producción y Google Play, formato de bugs. **Fase 6.**
- `references/librerias-propias.md`: data-access (base de datos), RestLog4Android (logs y sus reglas de seguridad), synchronizer (Drive): cómo se incluyen y se usan. **Fase 0, 2, 3 y toda la implementación.**
- `references/seguridad.md`: OWASP MASVS aplicado (almacenamiento, logs, cripto, red, plataforma, privacidad) y cómo se verifica. **Fase 3 y 6.**
- `references/idiomas.md`: los 30 idiomas del diseño con su carpeta `values-`, escritura y lo que hay que probar. **Fase 6.**
- `references/politicas-google.md`: qué revisar en línea de las políticas de Google Play y de Android, y cómo proponer soluciones. **Fase 1-2 y 6.**
- `scripts/validar_strings.py`: compara cada `values-*/strings.xml` con el inglés (claves que faltan o sobran, marcadores, plurales, apóstrofos sin escapar). **Fase 6.**
- `scripts/monkey.py`: monkey testing en paralelo en todos los dispositivos, con resumen de crashes/ANR. **Fase 6.**
- `templates/`: `preguntas.md`, `plan.md`, `progreso.md`, `qa-informe.md`.
- `scripts/`: `cobertura_diseno.py` (matriz de pantallas y variantes desde el lienzo), `devices.py` (dispositivos y espera con reintento), `maestro_paralelo.py` (Maestro repartido entre todos los dispositivos).

## Carpeta de trabajo

Todo el estado queda en `impl/` en la raíz del proyecto (con él se retoma un trabajo interrumpido, también tras resumir el contexto):

| Archivo | Fase | Contenido |
|---|---|---|
| `impl/cobertura.md` | 1 | Matriz: cada pantalla y variante del diseño → archivo de código, test, flujo Maestro, QA. Generada con `cobertura_diseno.py` y mantenida a mano. |
| `impl/analisis.md` | 1 | Diseño leído, código actual, brechas, interfaces externas y su doble real, riesgos. |
| `impl/preguntas.md` | 2 | Todo lo no factible, ambiguo o contradictorio, con opciones y recomendación. |
| `impl/decisiones.md` | 2-6 | Cada decisión (del usuario o propia) y su motivo. |
| `impl/plan.md` | 3 | Arquitectura, módulos, orden de implementación, tests y flujos previstos. |
| `impl/progreso.md` | 4-6 | Lo hecho, lo que falta, estado de los dispositivos, siguiente paso. Se actualiza después de cada pantalla. |
| `impl/qa-informe.md` | 6 | Resultado del QA, bugs encontrados y corregidos, veredicto de producción. |

Si `impl/` ya existe: leer `progreso.md` y seguir desde ahí sin repetir fases cerradas.

## Flujo de trabajo

### 0. Entrada y entorno
- **El diseño**: por defecto `design/` del proyecto (lo que deja el skill `app-design`: `design/canvas/*.dc.html` + `canvas.json`, `pantallas/*.md`, `plan.md`, `decisiones.md`, `entrega.md`, `strings/`). Si pasan un enlace de Claude Design, leerlo con la herramienta Artifact (`read`, archivos `project/canvas.json` y cada `project/*.dc.html`) y guardar una copia en `design/canvas/`. Si no hay diseño, este skill no aplica: sugerir `app-design`.
- **Plataforma**: Android (Kotlin + Jetpack Compose + Material 3) salvo que el proyecto o el usuario digan otra cosa; respetar el stack existente si ya hay uno. **Lenguaje**: proyecto nuevo → **Kotlin**; proyecto **solo Java** → se sigue en **Java** (mismo estilo, mismas librerías de UI, sin mezclar Kotlin); proyecto **híbrido** (Java + Kotlin) → el código nuevo en **Kotlin**, sin reescribir el Java existente que no se toca. Detectarlo contando `.java` y `.kt` en `src/main` y mirando los plugins de Gradle.
- **Librerías propias** (`references/librerias-propias.md`): base de datos con **data-access** (`D:\Projects\Android\data-access`), logs con **RestLog4Android** (`D:\Projects\Android\RestLog4Android`) siguiendo sus reglas de seguridad, y si hay sincronización con Google Drive, **synchronizer** (`D:\Projects\Android\synchronizer`). Otra librería para lo mismo solo si el proyecto ya la usa o el usuario lo decide.
- **Entorno**: comprobar JDK, Android SDK, Gradle (`./gradlew --version`), `adb`, Maestro (`maestro --version`) y dispositivos con `python scripts/devices.py`. Lo que falte es una pregunta de la fase 2 (instalar Maestro es una acción del usuario o con su permiso). **Gradle**: todas las apps usan la misma versión (hoy **8.14.6**; ver la regla en `app-init`, paso 4). Si el *wrapper* tiene otra, proponer cambiar solo esa línea; nunca subir una app sola a otra versión, porque cada versión suma una caché de 0,7-2 GB.
- **Rama**: proponer trabajar en una rama (`feature/impl-design`) con commits por pantalla; es pregunta de la fase 2 (nunca commit ni push sin que el usuario lo autorice).

### 1. Análisis profundo (diseño + código)
1. `python scripts/cobertura_diseno.py design/canvas --out impl/cobertura.md` genera la lista de **todas** las pantallas, variantes (prop `v` y otras como `mode`, `os`), tableros adaptativos, flujos e idiomas del lienzo. Es el punto de partida, no reemplaza leer.
2. Leer **cada** tablero `.dc.html` completo y cada ficha de `design/pantallas/`: medidas, tokens, tipografía, espaciados, íconos, textos (clave en `strings/en.json`), estados, comportamientos y su disparador, transiciones, accesibilidad (etiquetas, orden de foco, `aria-live`), y las reglas de teléfono/tablet/horizontal/claro/oscuro/RTL.
3. Leer **todo** el código actual (cada archivo, clase y método): qué existe, qué se reutiliza, qué hay que reescribir. Anotar la deuda técnica que afecta la implementación.
4. **Brechas**: para cada elemento del diseño, ¿qué hace falta en código (datos, API del sistema, permiso, migración, servicio)? ¿Es factible en la plataforma y con los datos que hay? Lo dudoso va a la fase 2.
5. **Interfaces externas**: listar todo lo que la app no controla (hardware como Bluetooth/cámara/sensores, otro equipo como una PC o un TV, red/servidores, base de datos con datos reales, tiempo, permisos y diálogos del sistema, notificaciones, servicios de Google). Para cada una, investigar la interfaz real (documentación oficial, especificación, comportamiento observado) y definir su **doble real** (`references/dobles-reales.md`).
6. **Restricciones y políticas de Google (investigación en línea, obligatoria)**: con `WebSearch`/`WebFetch` sobre la documentación **vigente** (las políticas cambian varias veces al año), revisar cada función, permiso, API y librería del diseño y del código según `references/politicas-google.md`: políticas de Google Play (permisos restringidos, servicios en primer plano, accesibilidad, datos del usuario, pagos, anuncios, comportamiento engañoso), requisitos técnicos (targetSdk exigido, 16 KB de página, edge-to-edge) y restricciones de Android por versión. Cada riesgo va a `impl/analisis.md` §Políticas con la fuente (URL y fecha de consulta) y a `impl/preguntas.md` con **soluciones propuestas**.
7. Cierre: `impl/analisis.md` completo y `impl/cobertura.md` con todas las filas.

### 2. Preguntas (todo se resuelve ANTES de programar)
1. Escribir `impl/preguntas.md` con `templates/preguntas.md`. Siempre incluir:
   - Cada **riesgo de política de Google o restricción de implementación** encontrado en la fase 1 paso 6: qué política o restricción, la fuente, qué parte de la app la viola o podría violarla, y 2-3 soluciones concretas (cambiar el permiso o la API, pedir el permiso solo en el momento de uso, declaración en Play Console, quitar o cambiar la función) con la recomendada. Si no se encontró ninguno, decirlo con la lista de lo revisado.
   - Cada elemento del diseño **no factible** o factible solo en parte (con alternativas concretas y la recomendada). Nunca simplificar en silencio.
   - Contradicciones entre el diseño y el código o entre tableros.
   - Arquitectura y librerías: mantener lo existente o migrar (DI, navegación, persistencia); confirmar data-access + RestLog4Android (+ synchronizer si hay Drive) y cómo se incluyen (módulo local, JitPack o submódulo); versión mínima de Android; si se agregan análisis estático, tests de captura u otras prácticas de `references/arquitectura.md` §Extras.
   - Rama, commits por pantalla y si se hace push (y a qué remoto).
   - Dispositivos: cuáles hay, si se pueden usar emuladores ya creados (nunca se crean nuevos), si se puede instalar/desinstalar la app en ellos (borra datos).
   - Datos: migraciones de la base de datos y si hay usuarios con datos reales que conservar.
   - Lo que el QA necesita del mundo real (una PC, un TV, una cuenta) y que se probará con el doble real si no está.
   - Lo necesario para Google Play que no sale del código: firma, `applicationId`, ícono definitivo, ficha.
   - **No se pregunta ni se escribe** la política de privacidad, los términos, las licencias ni el contenido del Acerca de: son de `app-website` (etapa `legal-app`, pasos 1b y 5b), que los redacta desde el código final. Si el diseño tiene Acerca de o enlaces legales, se implementa la pantalla con el punto de entrada y un texto provisional mínimo, y se anota `progress.py todo <carpeta> "Textos legales y Acerca de" --owner claude --stage legal-app`.
2. Preguntar con `AskUserQuestion` (hasta 4 por vez, la recomendada primero); si son muchas, también se pueden responder editando el archivo. Anotar cada respuesta en `preguntas.md` y `decisiones.md`.
3. Repetir hasta que no quede **ninguna** pregunta abierta.
4. Antes de arrancar, un resumen corto: pantallas y variantes, dobles reales, tests y flujos previstos, dispositivos, duración estimada. Desde aquí no se vuelve a preguntar.

### 3. Plan y cimientos
- `impl/plan.md` (`templates/plan.md`): arquitectura (`references/arquitectura.md`), paquetes/módulos, el mapa pantalla → ViewModel → casos de uso → repositorios → fuentes de datos, los puertos de cada interfaz externa con su adaptador real y su doble, el orden de implementación (cimientos → flujo principal → secundarios → adaptativo → idiomas) y la lista de tests y flujos Maestro.
- Cimientos primero, en este orden: módulos de las librerías propias (DAL, RestLog con su `rest-log.json` de debug y de release y la fachada `AppLogger` con `redact()`, synchronizer si aplica), `network_security_config.xml` y reglas de respaldo (`references/seguridad.md`), tema (tokens claro/oscuro del diseño, tipografía, formas, movimiento), componentes del sistema de diseño, navegación, inyección de dependencias, puertos + adaptadores reales + dobles reales con su panel de pruebas (solo en debug), migraciones, textos **solo en inglés** (`values/strings.xml` desde `design/strings/en.json`, con todas las claves del diseño).

### 4. Implementación (autónoma)
- Pantalla por pantalla, en el orden del plan. Para cada una:
  1. Estado de UI inmutable + eventos (UDF) en el ViewModel; lógica en casos de uso/dominio, no en la UI.
  2. La UI fiel al diseño: medidas, tokens, textos por clave, íconos, **todos** los estados y comportamientos (cada diálogo, hoja, menú, snackbar con deshacer, deslizable, transición), con `testTag` estables para Maestro.
  3. Adaptativo según el diseño: teléfono vertical/horizontal, tablet vertical/horizontal (clases de tamaño de ventana; en tablet el layout del diseño, nunca el teléfono estirado), claro/oscuro, RTL, fuente grande.
  3b. **Barras del sistema** (`references/barras-sistema.md`, obligatorio): edge-to-edge sin opt-out desde Android 16; un solo mecanismo de insets por defecto para todas las pantallas (sin opt-in), ningún control bajo la barra de navegación (3 botones abajo o al costado) ni bajo la de estado, con su test de la regla y su test guardián.
  4. Previews de Compose de cada estado (claro/oscuro, teléfono/tablet).
  5. Unit tests de la lógica que lo merece y su happy path de humo (`references/tests.md`).
  6. `./gradlew` compila, tests y lint en verde. Marcar en `impl/cobertura.md` y `impl/progreso.md`; commit si se acordó.
- **Pruebas en dispositivo cuando convenga** (al terminar el flujo principal, cada flujo grande y al final): instalar el debug, correr los flujos Maestro de lo hecho, revisar capturas y `logcat` (crashes, ANR, StrictMode). Ver `references/dispositivos.md`.
- **Si el dispositivo se desconecta**: no detenerse. Lanzar en segundo plano `python scripts/devices.py --wait --interval 600` (avisa al volver a haber un dispositivo; reintenta cada 10 minutos), anotarlo en `progreso.md` y **seguir implementando todo**. Las pruebas pendientes se acumulan en `progreso.md` y se corren apenas vuelva un dispositivo. Si no vuelve, el usuario lo resolverá; el código se termina igual.
- **Dudas durante la ejecución**: decidir lo más conservador y coherente con el diseño y lo ya decidido (nunca recortar el diseño ni inventar funciones), anotarlo en `decisiones.md` como "decisión propia, revisar" y seguir. Solo se para ante un bloqueo real (sin SDK, el proyecto no compila por causas externas) y se deja el motivo en `progreso.md`.
- Trabajos largos: el usuario puede lanzarlo con `/loop` (sin intervalo); cada vuelta retoma desde `impl/progreso.md`.

### 5. Automatización Maestro
- Seguir `references/maestro.md`. **Todas las pantallas** tienen al menos un flujo que llega a ellas y comprueba lo esencial; **no** se automatiza cada opción: cada flujo recorre varias cosas en una pasada. El **núcleo** de la app (su funcionalidad principal) tiene más cobertura: caminos alternativos, errores y recuperación.
- Los flujos usan los dobles reales (escenarios por enlace de prueba) para no depender de hardware ni de otro equipo; donde hay hardware real disponible, una etiqueta `real` marca los flujos que lo usan.
- Cada flujo es **independiente** (limpia y prepara su propio estado), así se reparte en paralelo: `python scripts/maestro_paralelo.py .maestro` usa todos los dispositivos conectados.
- Cubrir también horizontal, tablet (si hay un dispositivo o emulador de tablet), oscuro y al menos un idioma largo y uno RTL.

### 6. QA y preparación para producción
- Tomar el rol de QA (`references/qa.md`): no basta con que "funcione". Probar con Maestro y a mano (capturas) la funcionalidad, la usabilidad, la fidelidad al diseño, la accesibilidad, la robustez (rotación, muerte del proceso, sin permisos, sin conexión, Bluetooth apagado, datos vacíos y muchos datos), el rendimiento y los crashes.
- Cada bug: registrarlo en `impl/qa-informe.md`, corregir la causa raíz, agregar el test o flujo que lo habría detectado, volver a probar. Los críticos (crash, datos, seguridad, políticas) se arreglan siempre antes del lanzamiento; los sencillos y visibles que no bloquean pueden quedar, con el acuerdo del usuario, para las versiones de la prueba cerrada (`app-orchestrate/references/prueba-cerrada.md`), anotados con cómo reproducirlos. Nunca se introducen errores a propósito.
- **Traducciones (recién al final, con todas las pantallas terminadas)**: los idiomas del diseño según `references/idiomas.md` (los 30 del skill `app-design`, o los que tenga `design/strings/`). Partir de `design/strings/<idioma>.json` si existe; las claves que la implementación agregó o cambió se traducen ahora (natural, no literal). Generar `values-<código>/strings.xml`, `locales_config.xml` (idioma por app) y las fuentes Noto de cada escritura; validar con `scripts/validar_strings.py` (claves, marcadores y plurales) y probar en el dispositivo alemán, árabe (RTL), hindi o birmano y japonés.
- Compilar el **release** (R8/minify activado) y correr el humo de Maestro sobre él: muchos errores solo aparecen ahí.
- **Monkey testing**: `python scripts/monkey.py <paquete> --events 10000` en todos los dispositivos, sobre un escenario de dobles reales (`--scenario`), en debug y en release. Cada crash o ANR es un bug: se reproduce con el mismo `--seed`, se corrige la causa y se agrega el test que lo cubre. Se repite hasta una pasada limpia.
- **Seguridad (OWASP MASVS)**: la tabla de `references/seguridad.md` completa (almacenamiento, logs sin datos sensibles, red solo HTTPS con `network_security_config`, componentes exportados, dobles fuera del release, permisos que agregan las librerías).
- Lista de Google Play de `references/qa.md` (targetSdk vigente, permisos justificados, seguridad de datos, AAB, versionado, 64 bits, ícono adaptativo, sin logs sensibles). La política de privacidad y los términos no se escriben ni se revisan aquí: los hace `app-website` en `legal-app`.
- `impl/qa-informe.md` termina con un veredicto: **listo para producción** o la lista exacta de lo que lo impide.
- Mensaje final al usuario: corto, con el veredicto, lo implementado (pantallas, variantes, tests, flujos), los dobles reales, las decisiones propias a revisar y lo que queda en manos del usuario (firma, ficha, publicación; lo siguiente lo dice `app-orchestrate`: legal-app, capturas, imagen destacada, web y `play-launch`).

## Cobertura del pedido original

Cada punto del pedido que dio origen a este skill y dónde se cumple:

| Pedido | Dónde |
|---|---|
| Implementar todas las pantallas al 100 %, sin omitir nada | Regla 1, fase 1 (`cobertura.md`), fase 4, fase 6 (matriz completa) |
| Si algo no es factible, preguntar al principio y resolverlo | Fase 1 paso 4, fase 2 |
| Resolver todo al principio y luego trabajar solo toda la noche | Regla 2, fase 2 punto 4, fase 4 |
| Todo el detalle del diseño en tablet/teléfono, claro/oscuro, horizontal/vertical | Fase 4 puntos 2-4, `arquitectura.md` §Adaptativo |
| Unit tests de la lógica crítica y compleja, inteligentes, sin tests inservibles | Fase 4 punto 5, `tests.md` |
| Happy path básico por pantalla para evitar crashes obvios | `tests.md` §Humo, fase 5 |
| Maestro en todas las pantallas, varias cosas por pasada, más en el núcleo | Fase 5, `maestro.md` |
| Probar en el teléfono conectado cuando convenga | Fase 4, `dispositivos.md` |
| Si se desconecta, no parar: terminar la implementación y reintentar cada 10 minutos | Regla 3, fase 4, `devices.py --wait --interval 600` |
| Usar un emulador si ya está configurado, sin crear emuladores | `dispositivos.md` |
| Maestro en paralelo en varios dispositivos | Fase 5, `maestro_paralelo.py`, `maestro.md` §Paralelo |
| Rol de QA: funcionalidad, usabilidad, UI/UX, listo para producción | Fase 6, `qa.md` |
| Dobles reales (un teléfono, un registro en la base, una PC Bluetooth HID) investigando las interfaces reales | Regla 4, fase 1 paso 5, `dobles-reales.md` |
| Que los dobles no bloqueen la automatización | `dobles-reales.md` §Escenarios, `maestro.md` |
| App 100 % funcional, lista para Google Play | Fase 6, `qa.md` §Google Play |
| Arquitectura y buenas prácticas móviles, patrones de diseño, clean code, SOLID | Regla 5, `arquitectura.md` |
| Código de alta calidad, mantenible por alguien sin IA | `arquitectura.md` §Mantenible por personas |
| Monkey testing con los dobles reales | Fase 6, `scripts/monkey.py`, `qa.md` |
| Seguridad OWASP MASVS: almacenamiento, logs, red | Fase 6, `seguridad.md` |
| data-access para base de datos, RestLog4Android para logs con buenas prácticas de seguridad, synchronizer si hay Drive | Fase 0, fase 3, `librerias-propias.md` |
| Si se empieza de cero, Kotlin; proyecto Java sigue en Java; híbrido sigue en Kotlin | Fase 0 |
| Traducciones recién al final, en los idiomas del diseño (en el skill o referenciados) | Fase 3 (solo inglés), fase 6, `idiomas.md`, `validar_strings.py` |
| Antes de implementar, investigar en línea restricciones y violaciones de políticas de Google y proponer soluciones en las preguntas iniciales | Fase 1 paso 6, fase 2, `politicas-google.md` |

## Errores que hay que evitar
- Empezar a programar con preguntas abiertas, o preguntar a mitad de la noche.
- "Simplificar" una pantalla, omitir un estado o un comportamiento, o dejar un TODO en lugar de implementarlo.
- Textos fijos en el código, colores o medidas sueltas en lugar de tokens, el tablet como teléfono estirado.
- **Controles, listas o paneles debajo de la barra de navegación** (error recurrente; `references/barras-sistema.md`): un mecanismo de insets que solo cubre algunas pantallas, sin test guardián, o probar solo con navegación por gestos.
- Detenerse porque no hay dispositivo, o crear un emulador nuevo.
- Tests que solo repiten la implementación (getters, mapeos triviales, mocks de todo) o que nunca fallarían.
- Flujos Maestro que dependen unos de otros, del orden o de hardware real sin etiqueta; `sleep` fijos en lugar de esperas por condición.
- Dobles reales que se cuelan en el build release.
- Datos sensibles en los logs (en cualquier nivel), el appender `rest` u `overlay` activo en release, o los permisos que agregan las librerías sin revisar.
- Mostrar un correo completo en pantalla, o un correo real en modo test: todo correo va enmascarado en el centro (primeros y últimos caracteres del nombre, `****` fijo, dominio visible: `jo****oe@gmail.com`) con un helper con unit test, y los builds de prueba, debug, simulados y las capturas o videos usan un correo falso (también enmascarado).
- Usar Room, Timber u otro sync en lugar de las librerías propias sin que el usuario lo decida; Java en un proyecto nuevo o híbrido, o Kotlin mezclado en un proyecto solo Java.
- Traducir antes de terminar las pantallas (cada cambio de texto obliga a retraducir 29 idiomas) o terminar sin traducir.
- Empezar a programar sin haber revisado las políticas vigentes de Google Play, o citar una política de memoria sin la fuente.
- Dar por terminado sin el QA, sin probar el release minificado o sin el veredicto de producción.

## Progreso e idempotencia

Cumple `~/.claude/skills/app-orchestrate/references/contrato.md`: registra su avance en `D:\Documents\Apps\<App>\PROGRESO.md` con `progress.py` (`begin`/`note`/`decide`/`todo`/`done`), etapa `implementacion`. Si `begin` dice que falta una etapa anterior, avisar cuál y no seguir salvo que el usuario lo decida. Lee el modo (estándar/fast/ultra, automático) de `PROGRESO.md` y aplica `app-orchestrate/references/modos.md`. Idempotente: con `impl/` existente se retoma desde `progreso.md`; si el diseño cambió (etapa `diseno` ♻️ o tableros nuevos), se implementa solo la diferencia; tests y Maestro solo de lo tocado más el humo.

