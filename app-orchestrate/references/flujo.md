# Etapas y dependencias (por qué este orden)

La fuente es `flujo.json`; aquí, el porqué de cada flecha. Si una dependencia no tiene porqué, sobra. Entre paréntesis: dependencias suaves — se usan si existen, no se esperan (salvo que estén en curso) y, si se rehacen después, la etapa queda ♻️ para actualizar solo eso (p. ej. el video llega a la web con `web.py video`).

| Etapa | Depende de | Por qué |
|---|---|---|
| `init` | — | Sin `app.json`, paquete, firma y repo, ningún skill sabe dónde leer ni escribir. El paquete es definitivo. |
| `arquitectura` | init | Solo si hay un feature complejo (hardware, sincronización, tiempo real, servicio en primer plano, pagos, IA en el dispositivo, datos grandes). Antes del diseño porque puede cambiar qué pantallas son posibles. |
| `diseno` | init, (arquitectura) | Diseña sobre el código o el texto; las mejoras dependen de los datos reales. |
| `implementacion` | diseno | Implementa el diseño; sin diseño no hay contra qué medir "100 %". Termina con QA y veredicto. |
| `legal-app` | implementacion | Privacidad y licencias se redactan **desde el código final** (permisos, SDK, red). Va dentro de la app (Acerca de), así que debe estar antes del AAB que se sube. |
| `google-oauth` (opcional) | implementacion | Solo apps que inician sesión con Google (synchronizer / Drive): el cliente OAuth Android necesita el paquete y el SHA-1 de la clave final; sin él, el inicio de sesión da DEVELOPER_ERROR. Se salta en apps sin Google Sign-In. |
| `google-oauth-publicar` (opcional) | google-oauth, web | Google exige página principal, privacidad y términos para publicar el consentimiento; mientras tanto solo los usuarios de prueba pueden iniciar sesión. Va antes de `play-generar` para que los testers de la prueba cerrada puedan usar el respaldo. |
| `capturas` | implementacion | Capturas de la UI final; si se hacen antes, se rehacen. Corre en paralelo con legal-app (el Acerca de no va en las capturas de la ficha). |
| `feature-graphic` | capturas | Usa 3 capturas reales por idioma. Fija la **paleta, fuentes y logo de marca** que usan capturas-texto, video, anuncio y web. |
| `capturas-texto` | capturas, feature-graphic | Mismo estilo que el gráfico; las capturas crudas son su fuente. |
| `video` | implementacion, feature-graphic | Graba la app real (UI final) con la paleta de marca. Opcional y de pago. |
| `anuncio` | video | Reusa gancho, frases y grabaciones del video vertical. Solo si la app usa `custom-ads`. |
| `web` | legal-app, capturas, feature-graphic, (video) | Publica los documentos de la app (no se escriben en la web), usa capturas reales y el `og.png` sale del gráfico. El video se agrega después sin rehacer el sitio (`web.py video`). |
| `play-generar` | legal-app, web, capturas-texto, (video) | La URL de privacidad debe responder; la ficha usa las capturas con texto y el gráfico; el AAB debe llevar el Acerca de. |
| `play-revision` | play-generar | El usuario aprueba textos y declaraciones (hash de los archivos). |
| `play-ejecutar` | play-revision | Inicio de sesión del usuario y contraseña de la clave (PEPK): las únicas acciones físicas. |
| `prueba-cerrada` | play-ejecutar | Google: ≥12 testers inscritos 14 días seguidos (cuentas personales nuevas). Plan de al menos 3 versiones en los 14 días (`prueba-cerrada.md`): ≥3 mejoras reales elegidas por el usuario y los errores sencillos reales que dejó el QA, con `app-release` a la pista cerrada y `app-bugfix`. Nunca errores introducidos a propósito. |
| `acceso-produccion` | prueba-cerrada | El formulario pide hechos de la prueba (testers, comentarios, cambios). |
| `produccion` | acceso-produccion | Promover con lanzamiento escalonado y luego 100 % (`app-release`). |

## Qué se puede hacer a la vez

Con `implementacion` terminada:
- `legal-app` (sin teléfono) ‖ `capturas` (teléfono).
- Después de `capturas`: `feature-graphic` → (`capturas-texto` ‖ `video` ‖ `web`). `video` y `capturas` no a la vez en el
  mismo teléfono.
- `web` (agente) ‖ `capturas-texto` (script con `--jobs`) ‖ render del video (proceso).
- `play-generar` en cuanto `web` y `capturas-texto` terminan; el video puede llegar después (play-launch lo agrega).

## Ciclos (en cualquier momento después de `init`)

| Ciclo | Skill | Registro |
|---|---|---|
| Versión nueva | `app-release` | `progress.py begin/done <carpeta> release --note "26.12.09 (17) alpha"` |
| Error o crash | `app-bugfix` | `progress.py begin/done <carpeta> bugfix --note "<causa raíz>"` |
| Feature complejo | `app-architect` → `app-design` (solo esas pantallas) → `app-build` → `app-release` | `feature` |

Una versión nueva que cambia pantallas deja ♻️ `capturas` (y lo que depende) solo si cambió la UI: `reopen capturas`
a mano cuando lo diga el `changes` del repo.

## Apps que ya existen

`init` en una app vieja = `app-init` en modo "ordenar". Después, marcar con `done` lo que ya existe de verdad
(comprobándolo: hay `design/`, la app está en Play, hay sitio) con una nota "existía antes", y con `skip` lo que no se
hará. Así `status` refleja la realidad desde el primer día.
