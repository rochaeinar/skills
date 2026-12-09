# Etapa `capturas` (la hace app-orchestrate)

Una sola pasada de Maestro deja **todas** las capturas crudas que usan los demás skills, en
`Images/screens/<lang>/<phone|tablet>/<light|dark>/NN-<pantalla>.png`. Así no hay capturas distintas para la web, el
gráfico, la ficha y el anuncio.

## Qué capturar

La lista sale de la ficha de Play (2-8 por idioma) y de la web (una por función): normalmente 6-8 pantallas, las del
flujo principal primero. Anotar la lista en `progress.py note <carpeta> capturas "..."`. Con datos de demo creíbles
(respaldo de demo de la app por idioma, ver `CLAUDE.md` de la app), **nunca datos personales** (correos enmascarados).

## Cómo

1. Flujos en el repo de la app: `.maestro/screens/NN-<pantalla>.yaml`, cada uno independiente (prepara su estado con
   enlaces de debug o los dobles reales de `app-build`), termina en `takeScreenshot: NN-<pantalla>`. Si `app-build` ya
   tiene flujos que llegan a la pantalla, reusarlos con `runFlow`.
2. Idioma y tema por variables (`-e LANG=es -e THEME=dark`): la app debe aceptarlos por un enlace de debug o con
   `cmd locale` / `cmd uimode night yes` donde el teléfono lo permita.
3. En paralelo en todos los dispositivos: `python ~/.claude/skills/app-build/scripts/maestro_paralelo.py .maestro/screens`
   (una corrida por idioma × tema, repartidas entre dispositivos). Tablet solo si hay un dispositivo o emulador tablet
   ya configurado (nunca crear uno).
4. Quitar barra de estado y de navegación (mismo recorte para todas las de un dispositivo) y guardar en la ruta
   canónica. Revisar con Read la hoja de cada idioma: idioma correcto en todo, sin textos rotos, sin notificaciones.
5. `progress.py done <carpeta> capturas --note "8 pantallas × en,es × light,dark" --artifact Images/screens`.

## Idempotencia

`progress.py changes <carpeta> capturas`: si los commits no tocan UI (`res/`, `ui/`, pantallas, strings), no se
rehace nada. Si tocan una pantalla, se rehace solo esa en todos los idiomas y temas. Un idioma nuevo: solo ese idioma.
Después, las etapas que dependen (feature-graphic, capturas-texto, web) quedan ♻️ y regeneran solo lo afectado.
