# Contrato de los skills de apps (idempotencia y registro)

Todo skill del ciclo de una app (`app-*`, `play-*`, `promo-*`) cumple esto, lo llame `app-orchestrate` o el usuario
directamente. Cada `SKILL.md` lo cita con un bloque corto "Progreso e idempotencia".

## 1. Registrar en `PROGRESO.md`

```bash
P="python ~/.claude/skills/app-orchestrate/scripts/progress.py"
$P begin <carpeta de la app> <etapa>     # al empezar (si no existe PROGRESO.md: $P init <carpeta> primero)
$P note  <carpeta> <etapa> "qué hice / dónde está"   # en hitos (cada pantalla, cada idioma, cada deploy)
$P decide <carpeta> "<decisión>" --stage <etapa> --by user|auto
$P todo  <carpeta> "<lo que falta>" --owner user|claude --stage <etapa>
$P done  <carpeta> <etapa> --note "<resumen de una línea>" --artifact <ruta principal>
```

- `<carpeta de la app>` = `D:\Documents\Apps\<App>` (de `app.json` o `gradle.properties` `appDataDir`).
- `<etapa>` = la de `flujo.json` que hace el skill (un skill puede tener varias: `app-website` → `legal-app` y `web`;
  `play-launch` → `play-generar`…`produccion`). Ciclos: `release`, `bugfix`, `feature`.
- Si `begin` se niega por dependencias: decirlo al usuario ("falta `capturas`: corre primero …") y no seguir, salvo
  que el usuario lo decida (`--force`, queda en la bitácora).
- Los archivos de trabajo propios (`design/progreso.md`, `impl/progreso.md`, `play/launch/state.json`…) siguen: son el
  detalle. `PROGRESO.md` es el índice: estado, decisiones, pendientes y enlaces a esos archivos.

## 1b. Una etapa, un dueño

- Cada etapa tiene un solo skill dueño (`flujo.json`). Ningún skill escribe los artefactos de otra etapa: si los
  necesita, deja `progress.py todo <carpeta> "<qué falta>" --owner claude --stage <etapa dueña>` y sigue.
  Ejemplo: `app-build` no redacta privacidad, términos ni licencias (son de `app-website`, etapa `legal-app`).
- Si al empezar una etapa ya hay artefactos escritos por otro skill o a mano, son **un borrador**: se leen, se conserva
  lo que siga siendo verdad y se rehacen con el método del skill dueño. Nunca se dan por buenos sin su control.
- Los pendientes del usuario de una etapa los crea su dueño (p. ej. revisar los textos legales: `app-website`).

## 2. Idempotente: volver a llamarlo es seguro y útil

Al empezar, **antes de hacer nada**:
1. Leer su estado propio (su carpeta de trabajo) y `progress.py changes <carpeta> <etapa>`: commits desde el cierre,
   etapas de arriba rehechas, archivos sin commit.
2. Decidir el delta:
   - **Nada cambió** → decirlo en una línea ("✅ capturas al día; nada nuevo desde el 2026-12-08") y terminar sin
     tocar nada (ni regenerar, ni subir, ni gastar).
   - **Cambió algo** → hacer **solo lo afectado**: las pantallas tocadas por los commits, los idiomas nuevos, las
     imágenes cuyo origen cambió (comparar por hash o fecha), los textos cuyo código cambió.
   - **Primera vez** → completo.
3. Los pasos que publican (Play, web, YouTube) ya comparan con lo publicado (`play.py diff`, `web.py deploy --changed`,
   `uploaded` en `video.json`): nunca subir dos veces lo mismo.
4. Lo que gasta dinero nunca se repite si el resultado ya existe (cachés de `promo-video`, `broll-library`).

## 3. Las mismas rutas para todos

Las de `references/carpetas.md`. Un skill **lee** de la carpeta canónica (p. ej. capturas crudas en `Images/screens/`)
y **escribe** su salida en la suya; nunca copia crudas a otro lugar "por si acaso".

## 4. Modo y automático

Si el pedido dice el modo (estándar/fast/ultra) o automático, aplicar lo que `modos.md` dice para ese skill. Si no lo
dice, leerlo de `PROGRESO.md` (`progress.py status --json` → `mode`, `auto`).
