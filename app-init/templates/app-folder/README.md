# {{APP_NAME}} (`{{PACKAGE}}`)

Datos de la app que no son código. El repo apunta aquí con `appDataDir` en su `gradle.properties`; `app.json` describe la app para todos los skills.

| Carpeta | Qué va | Quién la usa |
|---|---|---|
| `app.json` | Paquete, repo, firma (sin secretos), librerías, perfiles de Play, Cloudflare y YouTube, web | `app-init` y los demás skills |
| `KeyStore/` | `upload.jks`, `keystore-info.json`, `upload_certificate.pem`. **Respaldada en Bitwarden y en una copia sin conexión** | `gradle/signing.gradle`, `app-release` |
| `PROGRESO.md` | Progreso único de la app: etapas, decisiones, pendientes | `app-orchestrate` y todos los skills |
| `Images/icon/` | Ícono y logo (SVG, 512 px de Play): fuente única | `play-feature-graphic`, `app-website`, `promo-*` |
| `Images/screens/<idioma>/<phone\|tablet>/<light\|dark>/` | Capturas crudas reales: fuente única (`raw/` para sueltas) | `play-feature-graphic`, `play-screenshots`, `app-website`, `play-launch` |
| `Images/feature-graphic/`, `Images/promo-video/` | Imagen destacada y videos | `play-feature-graphic`, `promo-video` |
| `play/` | Ficha de Play, notas de versión, `play.json` | `play-console`, `app-release` |
| `Docs/` | Evidencias, licencias, documentos de la app | personas |

Nunca contraseñas ni tokens en esta carpeta: están en el Administrador de credenciales de Windows y en Bitwarden.
