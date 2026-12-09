---
name: play-screenshots
description: Genera las capturas de pantalla de Google Play con texto (titular, línea de apoyo, marca) y la captura real dentro de un marco de teléfono, con el mismo estilo de la imagen destacada (play-feature-graphic), en todos los idiomas de la ficha. Primero el inglés para validar y después el resto (en modo autónomo sigue sin esperar). Úsalo cuando pidan "capturas con texto", "screenshots de marketing", "capturas para Play con titulares", "agregar texto a las capturas" o "play-screenshots".
---

# Capturas de Play con texto

Requisitos de la PC: los del skill `play-feature-graphic` (Python 3 con Pillow, Edge o Chrome, internet para Google Fonts).

Cada captura sale con: arriba la marca (logo y nombre), un **titular** grande con la palabra clave en el color de acento y una **línea de apoyo**; abajo la **captura real** dentro de un marco de teléfono que se sale un poco por el borde inferior, sobre el fondo oscuro de la marca con un brillo suave. Mismo fondo, paleta, tipografía y logo que la imagen destacada, así la ficha se ve como un solo diseño.

Todo lo hace `scripts/build_screenshots.py` a partir de un `config.json`: recorta la captura, rellena `templates/screenshot.html`, achica solo el texto que no entra, lo renderiza con Edge o Chrome sin ventana a 2x, comprueba que no queden bloques sin pintar y guarda PNG de 24 bits sin alfa.

## Requisitos de Google Play

- De 2 a 8 capturas de teléfono por idioma; PNG o JPEG de 24 bits sin alfa, hasta 8 MB.
- Lados entre 320 y 3840 px, el largo como máximo el doble del corto. Por defecto **1080 x 1920** (9:16).
- El texto no puede prometer lo que la app no hace ni la ficha dice; prohibido "gratis", precios, rankings, premios, "descarga ya" e insignias de tiendas.
- Las capturas deben mostrar la app real: la captura del teléfono no se edita (solo se recorta la barra de estado o de navegación si hace falta).

## Flujo de trabajo

### 1. Reunir

- **Capturas reales** por idioma: la fuente única son las crudas de `Images/screens/<idioma>/phone/<tema>/NN-<pantalla>.png` (etapa `capturas` de `app-orchestrate`). Las `screens[].file` del config apuntan ahí. Nunca se usa como origen `play/images/` (es la salida, ya con texto). Apps viejas con `Images/play-image-text/source/`: siguen funcionando, pero al rehacerlas se apunta a `Images/screens/`.
- **Estilo**: tomar paleta, fuentes y logo del `feature-graphic.json` de `play-feature-graphic` (mismos valores).
- **Textos**: de la ficha de cada idioma (`play/listing/<idioma>/full.txt`) y de las `rules` de `play.json`. Un titular por captura sobre lo que esa pantalla muestra.

### 2. Escribir los textos (lo más importante)

- **Titular**: 2 a 5 palabras, una idea, voz directa al usuario ("Know when the engine starts", no "Engine start detection feature"). Una palabra clave en `<b>` (sale en el color de acento). Natural en cada idioma, nunca traducción literal.
- **Línea de apoyo** (`sub`): una frase corta que concreta el titular (6 a 12 palabras). Opcional.
- **Orden**: las 2 o 3 primeras capturas son las que más se ven en la tienda: ahí van el diferencial y el beneficio principal.
- **Coherencia**: cada titular corresponde a lo que se ve en esa captura y a algo que la ficha de ese idioma dice.
- Sin emojis, sin signos de exclamación en serie, sin mayúsculas sostenidas.

### 3. Config

```json
{
  "app_name": "Mi App",
  "output_dir": ".",
  "size": [1080, 1920],
  "logo": { "path": "../feature-graphic/logo.png" },
  "palette": { "bg": "#0A110D", "accent": "#8BE38A", "accent_soft": "#A9D8A5", "deep": "#1F6B2A",
               "text": "#EEF3EE", "muted": "#9DB0A0" },
  "fonts": { "title": "Plus Jakarta Sans", "title_weight": 800, "body": "Inter" },
  "headline_size": 86, "sub_size": 38, "logo_size": 64,
  "screen_crop": { "top": 0, "bottom": 0 },
  "locales": {
    "en-US": {
      "screens": [
        { "file": "source/en-US/01.png", "headline": "All your <b>devices</b> in one place",
          "sub": "Your car, spare phones and tablets in one list." }
      ]
    }
  }
}
```

- Por idioma también: `fonts` (escrituras que la fuente general no tiene: `Noto Sans Devanagari`, `Noto Sans Tamil`, `Noto Sans Myanmar`, `Noto Sans Ethiopic`, `Noto Sans Arabic`, `Noto Sans SC/TC/JP/KR`…), `headline_size`, `sub_size`, `brand`, `screen_crop`.
- `show_brand: false` quita la fila de marca (más lugar para el titular).
- Árabe y persa: el texto toma su propia dirección y queda centrado como los demás; no hace falta nada más.

### 4. Generar

```bash
python -I ~/.claude/skills/play-screenshots/scripts/build_screenshots.py <config.json> --locale en-US
python -I ~/.claude/skills/play-screenshots/scripts/build_screenshots.py <config.json>            # todos
python -I ~/.claude/skills/play-screenshots/scripts/build_screenshots.py <config.json> --locale fr-FR --only 3
python -I ~/.claude/skills/play-screenshots/scripts/build_screenshots.py <config.json> --locale de-DE,ja-JP,zu
```

Renderiza **8 capturas en paralelo por defecto** (`--jobs N` para cambiarlo): cada una con sus propios procesos del navegador, su perfil temporal y su carpeta de trabajo. Con 8 trabajos, 30 idiomas (240 capturas) tardan varias veces menos que de a una. `--locale` acepta varios idiomas separados por coma (útil para retomar los que faltan: los que no tienen `contact-sheet.jpg`).

Salida: `<output_dir>/<idioma>/01.png …` y `contact-sheet.jpg` por idioma; `work/` guarda el HTML de cada una para ajustes finos. Si un texto no entra ni con la letra más chica, el script falla y dice cuál acortar.

### 5. Validar: primero el inglés

1. Generar solo `en-US` y revisar con Read **cada imagen** y la hoja de contacto (checklist abajo).
2. Mostrarle al usuario la hoja de contacto y las rutas, y **esperar su aprobación** antes de seguir. Ajustar textos o config según lo que diga y regenerar.
3. Con la aprobación, generar el resto de los idiomas y revisar la hoja de contacto de cada uno.
4. **Modo autónomo** (el usuario pidió trabajar sin preguntas, p. ej. toda la noche o `/loop`): no esperar; revisar el inglés con el mismo rigor, corregir lo que falle y seguir con todos.

Checklist por imagen:
- [ ] Tamaño correcto (el script falla si no) y sin bloques sin pintar.
- [ ] Titular en 1 a 3 líneas, sin una palabra sola en la última; la palabra clave resaltada.
- [ ] El texto no toca el teléfono ni los bordes; la captura se ve nítida.
- [ ] Caracteres bien (cuadros = la fuente no tiene esa escritura: poner la `fonts` del idioma).
- [ ] El titular corresponde a esa captura y a la ficha de ese idioma.
- [ ] La serie se ve pareja: mismo tamaño de titular aproximado en todas las del idioma.

### 6. Entregar

Copiar `<output_dir>/<idioma>/0N.png` a `play/images/<idioma>/phoneScreenshots/0N.png` (y a las fichas que copian de otra, p. ej. es-US de es-419). Subirlas con el skill `play-console` (`push-listing`).

## Progreso e idempotencia

Cumple `~/.claude/skills/app-orchestrate/references/contrato.md`: registra su avance en `D:\Documents\Apps\<App>\PROGRESO.md` con `progress.py` (`begin`/`note`/`decide`/`todo`/`done`), etapa `capturas-texto`. Si `begin` dice que falta una etapa anterior, avisar cuál y no seguir salvo que el usuario lo decida. Lee el modo (estándar/fast/ultra, automático) de `PROGRESO.md` y aplica `app-orchestrate/references/modos.md`. Idempotente: las capturas de origen salen de `Images/screens/<lang>/phone/<tema>/` (fuente única, nunca de `play/images`, que es salida); `--locale` solo con los idiomas cuyo origen, textos o config cambiaron; con `--jobs` = núcleos − 2.

## Archivos

- `scripts/build_screenshots.py`: el generador.
- `templates/screenshot.html`: la composición (placeholders `$nombre` de `string.Template`; no usar `$` literal en el CSS).
- Respaldo central de todos los skills: `D:/Projects/skills/` (con historial git). Después de cambiar el skill, copiarlo ahí; no hacer copias en otros lugares.
