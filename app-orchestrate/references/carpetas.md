# Dónde vive cada cosa (una sola ubicación por tipo de dato)

```
D:\Documents\Apps\<App>\
  app.json                 configuración de la app (app-init); fuente de paquete, perfiles, rutas, web.domain
  PROGRESO.md              progreso único (app-orchestrate/scripts/progress.py)
  KeyStore\                upload.jks, keystore-info.json, pepk\
  Images\
    icon\                  FUENTE ÚNICA del ícono y logo: icon.svg, icon-512.png, logo.svg
    screens\               FUENTE ÚNICA de capturas crudas (sin texto, sin editar):
      <lang>\phone\<light|dark>\NN-<pantalla>.png
      <lang>\tablet\<light|dark>\NN-<pantalla>.png
      raw\                 capturas sueltas sin clasificar (adb, app-website capture), para revisar e importar
    feature-graphic\       feature-graphic.json (FUENTE ÚNICA de paleta, fuentes y logo recortado) + PNG por idioma
    play-image-text\       config de play-screenshots y su salida por idioma (nombre de carpeta histórico)
    promo-video\           video.json, grabaciones, audio, salida (promo-video)
  play\                    play.json, listing\, changelogs\, images\ (SALIDA lista para subir), launch\ (play-launch)
  ad\                      ad.json y QA del anuncio (promo-ad)
  Docs\                    evidencias, documentos que no son código
```

Fuera de la carpeta de la app:
- Repo de la app (`app.json` `repo.path`): código, `design/` (app-design), `impl/` (app-build), `.maestro/`
  (`screens/` para las capturas, `promo/` para el video), `app/src/main/assets/legal/` (fuente única de privacidad,
  términos y licencias).
- Monorepo de webs (`app-website/config.json`): `sites/<slug>/`.

## Quién lee y quién escribe

| Dato | Escribe | Leen |
|---|---|---|
| Capturas crudas `Images/screens/` | `app-orchestrate` (etapa capturas, Maestro), `app-website capture` (a `raw/`) | play-feature-graphic, play-screenshots, app-website, play-launch (tablet), promo-ad (no: usa grabaciones) |
| Paleta/fuentes/logo de marca `feature-graphic.json` | play-feature-graphic | play-screenshots, promo-video, promo-ad, app-website (si no tiene tokens propios) |
| Capturas de la ficha `play/images/<lang>/phoneScreenshots/` | play-screenshots (con texto) o una copia de crudas (sin texto) | play-console, play-launch |
| Textos legales `assets/legal/*.md` (repo) | app-website (1b) | la app, `web.py legal`, play-launch (URL) |
| Video `Images/promo-video/video.json` | promo-video | promo-ad, app-website (`web.py video`), play-console (`video.from`) |

## Carpetas viejas a ordenar (aparecen en apps existentes)

| Encontrada | Va a |
|---|---|
| `Screenshots\`, `Images\screens\play-en\`, `Images\tablet\` | `Images\screens\<lang>\phone|tablet\<tema>\` |
| `Images\web-captures\<lang>-<tema>\` | `Images\screens\<lang>\phone\<tema>\` (o `raw\`) |
| `Images\play-image-text\source\<lang>\` | se regenera desde `Images\screens\` (dejar de usarla como fuente) |
| `D:\Documents\<App>\` (fuera de `Apps\`) | `D:\Documents\Apps\<App>\` con `app-init` (paso 3, con permiso) |

Mover siempre con permiso del usuario y con `appinit.py refs` para actualizar las referencias.
