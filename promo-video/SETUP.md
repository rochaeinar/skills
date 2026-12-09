# Configuración desde cero (otra PC u otra cuenta)

> Los comandos son para **PowerShell** (`$env:USERPROFILE`). En `cmd` se escribe `%USERPROFILE%`.

Todo lo que hay que tener antes de usar el skill. Hacerlo una vez por PC y por cuenta. Las claves nunca van en archivos ni en el chat: viven en el **Administrador de credenciales de Windows** (o en variables de entorno en otros sistemas).

Orden recomendado: 1 → 2 → 3 (lo mínimo para un video sin IA ni voz), luego 4 y 5 (voz, música y gancho con IA), y 6 solo para subir a YouTube por API.

---

## 1. Herramientas de la PC

| Herramienta | Para qué | Instalar | Comprobar |
|---|---|---|---|
| Python 3.10+ con Pillow | Todos los scripts | python.org; `pip install pillow` | `python -c "import PIL"` |
| Node.js 20+ | Remotion (render) | nodejs.org | `node --version` |
| ffmpeg y ffprobe | Recortar, medir, normalizar volumen | Windows: `winget install Gyan.FFmpeg` | `ffmpeg -version` (en una terminal nueva) |
| Android SDK platform-tools (adb) | Grabar el teléfono | Android Studio | `$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe devices` |
| JDK | Maestro | El de Android Studio (`C:\Program Files\Android\Android Studio\jbr`) | — |
| Maestro CLI | Manejar la app mientras graba | github.com/mobile-dev-inc/maestro/releases → `maestro.zip` → `$env:USERPROFILE\.maestro\bin` | `$env:USERPROFILE\.maestro\bin\maestro.bat --version` |
| Módulo PowerShell CredentialManager | Guardar claves | `Install-Module CredentialManager -Scope CurrentUser` | `Get-Module -ListAvailable CredentialManager` |

Las dependencias de Remotion se instalan solas la primera vez que se renderiza (`npm install` en `remotion/`, ~260 paquetes).

## 2. El teléfono

- **Depuración USB** activada (Ajustes → Acerca del teléfono → tocar 7 veces "Número de compilación" → Opciones de desarrollador → Depuración USB).
- Conectado por USB, **desbloqueado**, con la app instalada y con datos realistas (marcadores, historial, planes).
- El **idioma del teléfono** debe ser el del video que se graba (la app lo sigue).
- Si la app es la de Play Store y hace falta la versión debug: no se puede instalar encima (otra firma). El usuario sincroniza sus datos y desinstala él; antes, respaldar el APK de Play (`adb shell pm path <app>` + `adb pull`).

## 3. Guardar una clave (se usa en los pasos 4, 5 y 6)

En una ventana de PowerShell **aparte** (nunca en el chat), una sola línea; pide el target y la clave sin mostrarla ni guardarla en el historial:

```powershell
Import-Module CredentialManager; $t = Read-Host 'Target'; $s = Read-Host 'Clave' -AsSecureString; $k = [System.Net.NetworkCredential]::new('', $s).Password; New-StoredCredential -Target $t -UserName api -Password $k -Persist LocalMachine | Out-Null; Remove-Variable k, s; "Guardada ${t}: " + [bool](Get-StoredCredential -Target $t)
```

Si una clave se pegó por error en un comando, limpiar el historial:

```powershell
$h = (Get-PSReadLineOption).HistorySavePath; (Get-Content $h) | Where-Object { $_ -notmatch 'sk_[A-Za-z0-9]{20,}' -and $_ -notmatch '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}:[0-9a-f]{20,}' } | Set-Content $h -Encoding utf8; Clear-History; [Microsoft.PowerShell.PSConsoleReadLine]::ClearHistory()
```

y cerrar esa ventana. Si la clave salió de la PC (chat, documento), revocarla y crear otra.

En macOS o Linux: variables de entorno `ELEVENLABS_API_KEY`, `FAL_KEY`.

## 4. ElevenLabs: voz, música y efectos

1. Cuenta en **elevenlabs.io**.
2. Plan **Starter** (≈ $6/mes, 40.000 créditos). Es el mínimo con **uso comercial sin atribución**; el plan gratuito no sirve para anuncios. Un video completo usa ~400-1.000 créditos.
   - Hay **pago por uso** sin suscripción (saldo válido 12 meses), pero en octubre de 2026 la licencia comercial de ese modo no estaba clara: confirmarla con soporte antes de usarlo.
3. **Developers → API Keys → Create API Key**, nombre `promo-video`:
   - Acceso: **Texto a voz**, **Generación de música**, **Efectos de sonido**; **Voces: Leído**; **Modelos** y **Usuario: Acceso**. Todo lo demás: sin acceso.
   - **Límite de créditos** por período (p. ej. 25.000) y **desactivación automática si se filtra**: activada. Sin restricción por IP.
4. Guardar con el paso 3 como **`PromoVideo-ElevenLabs`**.
5. Comprobar (sin mostrar la clave):
   ```powershell
   Import-Module CredentialManager; $k=(Get-StoredCredential -Target PromoVideo-ElevenLabs).GetNetworkCredential().Password; (Invoke-RestMethod -Uri https://api.elevenlabs.io/v1/user/subscription -Headers @{'xi-api-key'=$k}).tier; Remove-Variable k
   ```
   Debe decir `starter` (o el plan contratado).

Licencia de la música: elevenlabs.io/music-terms (verificada el 2026-10-18: desde Starter, uso comercial online sin atribución, salvo cine, TV, radio y videojuegos de estudio; los planes Free a Pro son "para uso individual").

## 5. fal.ai: escenas de IA del gancho

1. Cuenta en **fal.ai**.
2. **Billing → recargar saldo** (prepago, sin suscripción). Unos $13 alcanzan para un video con 3 ganchos; un idioma más cuesta $0 (las escenas se reutilizan).
3. **Keys → Add key**, nombre `promo-video`, alcance **API**.
4. Guardar con el paso 3 como **`PromoVideo-Fal`**.

Precios de referencia (sin audio, que es como se usan): Veo 3.1 final ≈ $0,80 por escena de 4 s; Veo 3.1 Lite borrador ≈ $0,12; imagen temporal ≈ $0,025.

## 6. YouTube (solo para subir por API)

Sin esto el skill igual prepara todo para subir a mano (`publish.py prepare`).

### 6.1 El canal (una vez por cuenta)

1. Entrar a **youtube.com** con la cuenta de Google que será dueña del canal.
2. Crear el canal. El menú de la foto no siempre muestra la opción (y cambia con el idioma de la interfaz); lo más seguro es el enlace directo **youtube.com/create_channel**. Alternativas: foto → **Configuración / Settings** → **Crear un canal / Create a channel** (o **Agregar o administrar tus canales / Add or manage your channel(s)**), o entrar a **studio.youtube.com**, que lo pide si no hay canal.
   - **Nombre / Name:** el de la app. **Identificador / Handle:** p. ej. `@<app>app`. **Foto / Picture:** el ícono de la app.
   - Si el menú ya muestra **Tu canal / Your channel**, la cuenta ya tiene uno (con el nombre del perfil): cambiarle el nombre en YouTube Studio → **Personalización / Customization → Información básica / Basic info**.
3. **Verificar el canal por teléfono** en **youtube.com/verify** (SMS; en inglés, "Verify"). Sin esto no hay miniaturas personalizadas; puede tardar hasta 24 h. Una vez verificado: `publish.py verified --profile <perfil>` lo registra en `channels.json` (versionado: no se vuelve a preguntar en ningún proyecto). Canales verificados: erasoft («Era Soft», 2026-12-09).

### 6.2 Proyecto de Google Cloud (una vez por cuenta)

Con la **misma cuenta** del canal:

(Nombres de la interfaz en español / inglés.)

1. **console.cloud.google.com** → aceptar términos → selector de proyecto → **Proyecto nuevo / New project** (p. ej. "<App> Promo") y dejarlo seleccionado.
2. ☰ → **APIs y servicios / APIs & Services → Biblioteca / Library** → **YouTube Data API v3** → **Habilitar / Enable**.
3. ☰ → **APIs y servicios → Pantalla de consentimiento de OAuth / OAuth consent screen** (o **Google Auth Platform**): nombre de la app, correo de asistencia (**User support email**), público **Externo / External**, contacto; en **Público / Audience → Usuarios de prueba / Test users** agregar la cuenta del canal.
4. **Desarrollo de la marca / Branding** (`console.cloud.google.com/auth/branding`): llenar los tres enlaces con la web de la app. Se piden para publicar la app (paso 6) y deben responder en público (comprobarlo en el navegador o con `curl -I`).

   | Campo | Qué poner | Ejemplo (Bible Versions) |
   |---|---|---|
   | **Application home page** | la web de la app | `https://bibleversions.timelesslabs.app` |
   | **Application privacy policy link** | su política de privacidad | `https://bibleversions.timelesslabs.app/privacy` |
   | **Application terms of service link** | sus términos | `https://bibleversions.timelesslabs.app/terms` |

   No usar un dominio que no responda (p. ej. `timelesslabs.app` a secas, que no tiene sitio). Si Google pide el dominio en **Dominios autorizados / Authorized domains**, agregar el dominio raíz (`timelesslabs.app`).

   **Mejor: enlaces de la marca, no de una app.** El proyecto sube videos de **todas** las apps de la cuenta, así que el Branding apunta al sitio de la marca en el dominio principal (skill `app-website`, sitio de marca), con su privacidad y términos, que nombran las herramientas internas ("Erasoft Publisher": YouTube Data API y Play Developer API, solo contenido propio) y la frase de *Limited Use* de Google. Ejemplo (cuenta erasoft, 2026-11-15): `https://era-soft.app/`, `/privacy/`, `/terms/`, dominio autorizado `era-soft.app`. **Sin logotipo**: subir un logo obliga a verificar la app antes de publicarla. No declarar los permisos de YouTube en **Acceso a los datos / Data access**: se piden al autorizar y la app queda "sin verificar", que basta para el canal propio.
5. ☰ → **Credenciales / Credentials** (o **Clientes / Clients**, `console.cloud.google.com/auth/clients`) → **Crear credenciales / Create credentials → ID de cliente de OAuth / OAuth client ID** → **App de escritorio / Desktop app** → **Descargar JSON / Download JSON**. Guardarlo fuera de cualquier repo. Se usa una sola vez (6.3): después el cliente queda en el Administrador de credenciales y el JSON ya no hace falta.
6. **Publicar la app para que la autorización no caduque** (`console.cloud.google.com/auth/audience`): **Estado de publicación / Publishing status: Testing** → **Publicar app / Publish app** → confirmar, hasta que diga **En producción / In production**. En modo Prueba el token **caduca a los 7 días**.
   - Si aparece **"Your app requires verification... please submit your app for review"**: **no enviarla a revisión**. El aviso sale por los permisos sensibles de YouTube. La app queda "sin verificar", que basta para el canal propio (límite de 100 usuarios, sin importancia aquí). La verificación solo hace falta si otras personas fueran a autorizar la app, y tarda semanas.
   - Si ya se autorizó en modo Prueba, repetir 6.3 una vez después de publicar: el token viejo sigue caducando a los 7 días.

### 6.3 Autorizar (una vez por PC)

```
python -I "$env:USERPROFILE\.claude\skills\promo-video\scripts\publish.py" auth "<ruta>\client_secret.json"
```

**Volver a autorizar** (token vencido o revocado, en una PC que ya tiene el cliente guardado): sin el JSON, el script usa el cliente del Administrador de credenciales.

```
python -I "$env:USERPROFILE\.claude\skills\promo-video\scripts\publish.py" auth --no-browser
```

**Comprobar** que se puede subir (renueva el token y lee el canal, no sube nada):

```
python -I "$env:USERPROFILE\.claude\skills\promo-video\scripts\publish.py" check
```

Debe decir `OK: channel '<canal>' (...)`. Si responde `HTTP 400 invalid_grant: Token has been expired or revoked`, la autorización venció (app en Prueba, 7 días) o se quitó el acceso en la cuenta de Google: revisar que la app esté **En producción** (6.2.6) y volver a autorizar.

Se abre el navegador: elegir la cuenta del canal → aviso **"Google no verificó esta app" / "Google hasn't verified this app"** (normal, la app es propia) → **Avanzado / Advanced → Ir a ... (no seguro) / Go to ... (unsafe)** → aceptar los permisos (**Continuar / Continue**). Debe terminar con `OK: authorized for the channel '<canal>'`. Guarda `PromoVideo-YouTube-Client` (id y secreto del cliente) y `PromoVideo-YouTube` (token de actualización).

- **Contenedores de Firefox u otro perfil (el caso de Bible Versions):** usar siempre `--no-browser`. Sin esa opción, el script abre el navegador predeterminado fuera del contenedor, con otra cuenta. Con `--no-browser` solo imprime el enlace; pegarlo en la pestaña donde está iniciada la cuenta del canal (la respuesta vuelve a `127.0.0.1`, sirve cualquier navegador de la PC). El enlace sirve una sola vez y el script espera 15 minutos.
- **Error 403: access_denied** ("...can only be accessed by developer-approved testers"): la cuenta elegida no está en **Usuarios de prueba / Test users** (paso 6.2.3). Agregarla, esperar 1-2 minutos y volver a abrir el enlace.
- Con la app en modo **Prueba / Testing**, la autorización **caduca a los 7 días** (los videos ya subidos no se ven afectados). Solución: publicar la app (6.2.6) y volver a autorizar. El aviso de "app no verificada" sigue apareciendo al autorizar y se acepta, porque la app es propia.
- **Automatizable con el navegador dedicado** (`play-launch/scripts/console.py`, perfil de la cuenta): los campos Material de Google Cloud necesitan `focus()` + `keyboard.type` (no `click`/`fill`); el combo "Tipo de aplicación" se abre con `focus()` + Enter; el JSON del cliente se baja con `expect_download` al scratchpad y se borra después de `auth`. El consentimiento de `auth` lo acepta **el usuario** en ese navegador (pantalla "app no verificada" → Configuración avanzada → Ir a … → Continuar); el enlace caduca a los 15 minutos (repetir `auth`).
- **Historial (Erasoft, cuenta era.soft.app@gmail.com):** 2026-11-15, proyecto "Erasoft Play Publisher" (el mismo de la cuenta de servicio de Play), app OAuth "Erasoft Publisher Video", Branding con era-soft.app, publicada En producción sin verificar, cliente de escritorio "Erasoft Publisher Video (desktop)", perfil `erasoft`.
- **Historial (Bible Versions, canal Timeless Labs):** se autorizó el 2026-10-19 en modo Prueba. El 2026-11-03 el token había vencido (`invalid_grant`). Se llenó el Branding, se publicó la app (En producción, sin verificar) y se volvió a autorizar con `auth --no-browser` en el contenedor de Firefox. `check`: canal `Timeless Labs` (`UCThpY2K24VdLlzFTWshGqDw`), videos largos permitidos.

### 6.4 Varias cuentas de Google (un perfil por cuenta)

La generación (ElevenLabs, fal.ai) es compartida por todas las apps. Lo que cambia por cuenta es **YouTube**: cada cuenta de Google tiene **su propio proyecto de Google Cloud** y su propio canal, y en el skill un **perfil** (un nombre corto, p. ej. `otrodev`).

1. Con la **otra cuenta de Google**, repetir 6.1 (canal) y 6.2 completo (proyecto, API, pantalla de consentimiento con esa cuenta en **Test users**, Branding, cliente de escritorio y publicar la app) y descargar **su** JSON.
2. Autorizar con el nombre del perfil:
   ```
   python -I "$env:USERPROFILE\.claude\skills\promo-video\scripts\publish.py" auth "<ruta>\client_secret.json" --no-browser --profile otrodev
   ```
   Abrir el enlace en el navegador (o contenedor) donde está iniciada **esa** cuenta. Guarda `PromoVideo-YouTube-Client@otrodev` y `PromoVideo-YouTube@otrodev`.
3. En el `video.json` de cada app que sube a ese canal: `"youtube_profile": "otrodev"`. Sin esa línea se usa la cuenta sin perfil (la primera que se configuró).
4. `publish.py upload` muestra al empezar el perfil y el canal que va a usar, y guarda el canal en `publish.<locale>.uploaded`. Para una subida puntual a otro canal: `--profile <nombre>`.

Cada perfil es un proyecto distinto: hay que publicar cada uno (si no, su token vence a los 7 días) y cada uno tiene su propia auditoría. Comprobar uno: `publish.py check --profile otrodev`. Volver a autorizarlo: `publish.py auth --no-browser --profile otrodev`.

### 6.5 Auditoría de la API (para que no quede en privado)

Los proyectos creados después del 28-07-2020 y **sin auditoría** tienen sus subidas por API **forzadas a privado** (documentación de `videos.insert`). En la práctica (prueba del 2026-10-19 con un proyecto nuevo sin auditoría) YouTube dejó los dos videos en **oculto**, como se pidió: comprobarlo en Studio después del procesamiento. `publish.py upload` lee la privacidad real y avisa. Para quitar el bloqueo: formulario **"YouTube API Services – Audit and Quota Extension"** (gratis, tarda días o semanas). Mientras tanto: cambiar la visibilidad en YouTube Studio si lo permite, o subir a mano con `upload/<nombre>/CHECKLIST.md`.

**No automatizar YouTube Studio** con Playwright, Selenium ni extensiones: va contra los términos de YouTube y arriesga el canal.

### 6.6 Google Play (para pegar el enlace)

En Play Console → **Presencia en Play Store → Ficha principal → <idioma> → Video de YouTube**: el enlace `https://youtu.be/<id>` sin parámetros. El video debe ser **oculto o público** (no privado), **sin monetización** y con la **inserción permitida**.

---

## Comprobación final

| Qué | Comando o señal |
|---|---|
| Herramientas | `ffmpeg -version`, `node --version`, `adb devices` (el teléfono como `device`) |
| ElevenLabs | el comando del paso 4.5 devuelve el plan |
| fal.ai | `broll.py ... --stage placeholder` genera una imagen (≈ $0,025) |
| YouTube | `publish.py auth` termina con `OK: authorized for the channel`; después, `publish.py check` dice `OK: channel` |
| Todo | `capture.py`, `process_clips.py`, `audio.py`, `render.py --still 2` sin errores |
