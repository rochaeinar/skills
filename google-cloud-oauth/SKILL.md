---
name: google-cloud-oauth
description: Configura en Google Cloud todo lo que necesita una app Android que inicia sesión con Google (respaldo en Google Drive con la librería synchronizer) - verifica primero, como paso crítico, que el navegador dedicado está en la cuenta correcta (3 controles), crea el proyecto de la app en la organización del perfil, habilita la Google Drive API, configura Google Auth Platform (marca, público externo, publicación en producción, permiso drive.file) y crea el cliente OAuth de Android con el paquete y el SHA-1 de app.json, guardando el resultado en app.json. Todo por scripts de Playwright en el navegador dedicado del usuario (el de play-launch), idempotente y con los pasos aprendidos versionados. Úsalo cuando pidan "crear el cliente OAuth", "activar la Drive API", "configurar Google Cloud para la app", "OAuth de Android", "credenciales de Google Sign-In", "google-cloud-oauth", o cuando un pendiente de la app diga que falta el cliente OAuth / la Drive API.
---

# Google Cloud para una app Android con Google Sign-In (google-cloud-oauth)

Un paso frecuente: cada app que respalda en Drive necesita su proyecto de Google Cloud, la Drive API, la pantalla de
consentimiento (Google Auth Platform) y un cliente OAuth de tipo Android con su paquete y el SHA-1 de su clave. Este
skill lo hace solo, por scripts, sin reanalizar las pantallas: lo aprendido está en `references/hallazgos.md`.

Chat en español, corto. Todo pasa por `scripts/gcp.py` (con `py`, Playwright del sitio de usuario):

```bash
G="py ~/.claude/skills/google-cloud-oauth/scripts/gcp.py"
$G whoami  --profile <perfil>                 # PASO CRÍTICO: solo verifica la cuenta
$G bind    --profile <perfil> [--yes]         # primera vez en una PC (después de que el usuario confirme)
$G status  --app D:/Documents/Apps/<App>      # qué hay en app.json y qué falta
$G setup   --app D:/Documents/Apps/<App> [--only project,drive,auth,scopes,client] [--dry-run]
$G snapshot --profile <perfil> --name x       # captura + campos de la página (para reparar un paso)
```

## Paso crítico: la cuenta correcta (siempre, antes de cualquier cambio)

`setup` corre `whoami` primero y **se detiene** si falla cualquiera de los 3 controles:
1. El correo del avatar es el registrado para el perfil (hash en `%LOCALAPPDATA%\google-cloud-oauth\accounts.json`,
   por PC, nunca en el respaldo; en el chat solo enmascarado).
2. La cuenta ve el proyecto de la **cuenta de servicio de Play** del perfil (Administrador de credenciales
   `PlayConsole@<perfil>`): prueba independiente de que es la cuenta dueña de ese Play Console.
3. La organización es la registrada.

Primera vez en una PC: `bind --profile <p>` muestra la cuenta enmascarada y los controles 2-3; solo con la
confirmación del usuario (o si el usuario ya dijo que esa sesión es la del perfil y el control 2 pasa) → `--yes`,
y se anota la decisión. Si la cuenta no coincide: no tocar nada, decir cuál hay y cuál se espera.

## Flujo (`setup`, idempotente: cada paso mira el estado y solo hace lo que falta)

1. **Navegador**: el dedicado de `play-launch` (`py ~/.claude/skills/play-launch/scripts/console.py open --profile <p>`,
   Edge con perfil propio, CDP). El inicio de sesión es siempre a mano.
2. **project**: un proyecto por app, `<slug>-android`, dentro de la organización del perfil. → `app.json`
   `google_cloud.project_id`.
3. **drive**: habilita `drive.googleapis.com`.
4. **auth**: Google Auth Platform → asistente "Comenzar" (nombre de la app, correo de soporte y de contacto = la cuenta
   verificada, público externo). **El acuerdo "Política de Datos del Usuario de las APIs de Google" lo marca el
   usuario** (los acuerdos nunca los acepta el script): el script llena todo, lo dice y espera hasta 15 min. Después
   publica la app (producción; `drive.file` no es sensible, no requiere verificación).
5. **scopes**: declara `drive.file` en Acceso a los datos.
6. **client**: cliente OAuth Android con `package` y `signing.sha1` de `app.json` → `google_cloud.android_clients`
   (por SHA-1). Una sola clave por app (debug = release = Play con PEPK) = un cliente. Si Play firmara con su propia
   clave, otro cliente con el SHA-1 de Play Console → Integridad de la app.
7. Evidencia (capturas de cada formulario) en `%LOCALAPPDATA%\google-cloud-oauth\evidence\`.

Al terminar: probar en el teléfono de prueba con un build **release** firmado (Ajustes → Respaldo → Conectar Google
Drive) y anotar el resultado. Un `DEVELOPER_ERROR` (código 10) al iniciar sesión = paquete o SHA-1 que no coinciden.

## Si una pantalla cambió

El paso falla con un selector que no aparece → `snapshot` → arreglar el paso en `gcp.py`/`gcp_auth.py` → `--dry-run`
→ correr → anotar en `references/hallazgos.md` qué cambió y la fecha. Nunca "adivinar" clics en otra pantalla.

## Reglas

- Nunca automatizar: inicio de sesión, contraseñas, aceptar acuerdos o términos, facturación, verificación de marca.
- Una app a la vez, una pestaña, el navegador visible del usuario.
- Nada de secretos en el chat ni en archivos (el cliente Android no tiene secreto; su id va a `app.json`).
- Progreso: cumple `~/.claude/skills/app-orchestrate/references/contrato.md`; es un pendiente de la app (no una etapa
  del flujo): `progress.py note`/`resolve` en `PROGRESO.md`.

## Archivos

- `scripts/gcp.py` (cuenta, proyecto, Drive API, cliente), `scripts/gcp_auth.py` (Google Auth Platform).
- `references/hallazgos.md`: cada pantalla, sus selectores y lo aprendido, con fecha.
