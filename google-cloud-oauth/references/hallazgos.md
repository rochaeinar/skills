# Hallazgos de las pantallas de Google Cloud (versionado)

Lo aprendido al automatizar cada pantalla, para no volver a analizarla. Si una pantalla cambia: `gcp.py snapshot`,
arreglar el paso en el script, `--dry-run`, y anotar aquí qué cambió y la fecha.

La consola sale en el idioma de la cuenta (hoy español). Los selectores se basan en `formcontrolname`, ids `p6ntest-*`
/ `cfctest-*`, `aria-label` o textos en es **y** en (regex `^(Español|English)$`).

## Cuenta (control crítico) · 2026-12-09
- Avatar arriba a la derecha: el `aria-label` lleva el correo ("Cuenta: Era Soft (correo)"). Se compara su hash con el
  registrado (`%LOCALAPPDATA%\google-cloud-oauth\accounts.json`, por PC, nunca en el respaldo).
- Referencia independiente: el proyecto de la cuenta de servicio de Play del perfil (Administrador de credenciales
  `PlayConsole@<perfil>`; el `project_id` sale del dominio de `client_email`). Si la cuenta del navegador no lo ve,
  es la cuenta equivocada.
- Organización: texto "Estás trabajando en <org> › <proyecto>" de `/welcome?project=…`. Perfil erasoft:
  `era-soft-app-org` (id 144946053276), con un proyecto por app (Car Tracker, Interview Prep) y "Erasoft Play
  Publisher" (la cuenta de servicio de Play).

## Crear proyecto · 2026-12-09
- `/projectcreate?organizationId=<id>` deja la organización fija (`#cfctest-locked-org-picker`).
- Nombre `#p6ntest-name-input`; el ID se edita con `#p6ntest-show-edit-proj-id` y se escribe en `#p6ntest-id-input`
  (convención: `<slug>-android`). Si el ID está en uso aparece un error: se agrega un sufijo.
- Botón "Crear" (`get_by_role("button", name="Crear|Create")`). Tarda ~20-60 s: se espera a que el dashboard del
  proyecto abra sin "permiso".
- Sin cuenta de facturación: no hace falta para Drive ni OAuth.

## Habilitar Google Drive API · 2026-12-09
- `/apis/library/drive.googleapis.com?project=<id>`. El botón visible tiene `aria-label="habilitar esta API"`; hay
  otro oculto con el mismo texto: usar `button[aria-label="habilitar esta API" i]:visible`.
- Al terminar redirige a `/apis/api/drive.googleapis.com/…`.

## Google Auth Platform (asistente "Comenzar") · 2026-12-09
- `/auth/overview?project=<id>` muestra un enlace "Comenzar/Get started" mientras no está configurado.
- Paso 1: `input[formcontrolname=displayName]` (nombre de la app) y `cfc-select[formcontrolname=userSupportEmail]`:
  la etiqueta flotante tapa el control → `click(force=True)`; las opciones `[role=option]` incluyen el correo de la
  cuenta (se elige el que coincide con el hash registrado) y un grupo.
- Paso 2: `input[type=radio][value=external]` → `check(force=True)` (Usuarios externos).
- Paso 3: `mat-chip-grid[formcontrolname=emails] input` → escribir el correo + Enter.
- Paso 4: `mat-checkbox[formcontrolname=termsAgreement]` = "Acepto la Política de Datos del Usuario de los Servicios
  de las APIs de Google" → **lo marca el usuario** (acuerdo legal; el script espera hasta 15 min), luego Continuar y
  Crear.
- Botones "Siguiente" con `button:visible` + texto (hay botones "Crear" de tipo submit en cada paso).

## Cliente OAuth Android · 2026-12-09
- `/auth/clients/create?project=<id>`: `cfc-select[formcontrolname=typeControl]` → opción "Android".
- Campos: `displayName`, `androidPackageName`, `fingerprint` (SHA-1 de `app.json` → `signing.sha1`).
- Botón `button[type=submit]` ("Crear"). El id del cliente (`NNN-xxx.apps.googleusercontent.com`) aparece en el
  diálogo de confirmación.
- Una sola clave por app (debug = release = firma de Play con PEPK) → un solo cliente. Si Play firmara con una clave
  propia de Google, haría falta otro cliente con el SHA-1 de "Integridad de la app" de Play Console.
- Google Sign-In con `drive.file` (librería synchronizer) solo necesita el cliente Android, no uno web.

## Publicar el consentimiento · 2026-12-09
- `/auth/audience`: el botón "Publicar app" está **deshabilitado** hasta completar en `/auth/branding` la página
  principal, el vínculo a la política de privacidad y el de las condiciones del servicio (campos sin
  `formcontrolname`: se buscan por su etiqueta, es/en) y el dominio autorizado ("Agregar un dominio").
- Esas URLs salen del sitio de la app (etapa `web`, `app-website`): `https://<dominio>/`, `/privacy/`, `/terms/`; el
  paso `publish` comprueba que respondan 200 antes de escribirlas. Sin sitio, la app queda en "Prueba" (solo usuarios
  de prueba, hasta 100) y el paso se salta con el motivo.
- Sin logotipo: subir uno dispara la verificación de marca.
- Correo de soporte y de contacto: la cuenta verificada (aparece en la lista; se elige por hash, nunca por texto fijo).

## 2026-12-09 · Marca: dominio autorizado (Interview Prep)
- "Agregar un dominio" crea una fila `input[formcontrolname="domain"]` (placeholder `example.com`). El último input visible es el buscador de la consola: no usarlo.
- Para saber si ya está el dominio, mirar los valores de esos inputs, no el texto de la página: las URL lo contienen y el aviso "Falta el dominio era-soft.app" también.
- Cloudflare responde 403 al User-Agent de Python: la comprobación de las URL del sitio usa uno de navegador.
