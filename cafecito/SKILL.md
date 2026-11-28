---
name: cafecito
description: Evita que Windows se suspenda mientras un programa o Claude trabaja sin nadie frente a la PC, mediante Cafecito (app de bandeja del usuario). Pedidos con vencimiento (hold/unhold), estado (status) y el modo "No suspender nunca" (always on|off). Úsalo cuando una tarea larga o desatendida necesite la PC despierta (deploys esperando la revisión de Google, builds, descargas, vigilancias con /loop o ScheduleWakeup, corridas nocturnas), cuando pidan "que no se suspenda", "mantener despierta la PC", "Cafecito", o desde otro skill que espera mucho tiempo.
---

# Cafecito: que la PC no se suspenda

Cafecito (`D:/Projects/cafecito`, ver su README) decide cada 5 s si Windows puede suspender. Ya mantiene la PC despierta **mientras Claude trabaja** (hooks, sesiones, shells en segundo plano). No alcanza cuando Claude **espera sin trabajar**: entre dos wakeups de `/loop`/`ScheduleWakeup`, o cuando un proceso desatendido corre fuera de Claude. Para eso están los comandos de abajo.

Siempre por el script, que encuentra el exe en uso y espera su respuesta (PowerShell no espera a una app de ventana):

```bash
python ~/.claude/skills/cafecito/scripts/cafecito.py <comando> [...] --json
```

Desde Python: `sys.path.insert(0, <skill>/scripts)` → `import cafecito` → `cafecito.run_json([...])` devuelve `(código, dict)`.

## Comandos

| Comando | Qué hace |
|---|---|
| `status --json` | `running`, `awake`, `mode`, `summary`, `alwaysOn`, `holds[]` |
| `hold <id> --minutes N --reason "…"` | Pedido: despierta N min (1 min a 7 días; por defecto 60). Repetirlo con el mismo id lo **renueva** |
| `hold <id> --until HH:mm` | Hasta esa hora (si ya pasó, la de mañana) |
| `hold <id> … --pid N` | El pedido también termina cuando el proceso N sale (o si su pid se reutiliza) |
| `unhold <id>` | Termina el pedido. Si no existía, igual sale 0 (`removed: false`) |
| `holds --json` | Pedidos activos |
| `always on` / `always off` | «No suspender nunca» / modo normal (horario + testigos) |
| `where` | Qué `cafecito.exe` se usa (variable `CAFECITO_EXE` para forzarlo) |

Códigos de salida: 0 bien · 1 error (no respondió: no se cambió nada) · 2 uso incorrecto · 3 Cafecito no corre (`always` quedó guardado para cuando arranque; un `hold` igual cuenta al arrancar) · 4 no se encontró el exe.

## Cómo usarlo bien

- **Preferir `hold` a `always`.** Un pedido vence solo: si la tarea o la sesión se cae, la PC no queda despierta para siempre. Usar un id propio y estable (`bible-play-deploy-com-timeless-bible`, `nightly-maestro`) y un `--reason` que el usuario entienda en la bandeja.
- **Duración = la espera más larga + margen**, y renovarlo en cada ciclo de una vigilancia (p. ej. vigilancia cada 10 min → `hold … --minutes 30` en cada vuelta). Con un proceso propio desatendido, sumar `--pid` de ese proceso.
- **Siempre `unhold` al terminar**, también si la tarea falla.
- **`always` solo si el usuario lo pide** o un skill lo exige (p. ej. `bible-play-deploy`). Antes, leer `status`: si `alwaysOn` ya era `true`, **es una decisión del usuario**: no apagarlo al terminar sin preguntarle. Si era `false`, dejarlo en `false` al terminar.
- Si `running` es `false`: avisar al usuario (tecla Windows → «Cafecito»). Sin Cafecito corriendo, nada impide la suspensión.
- No editar a mano `config.json`/`state.json` mientras Cafecito corre: la app los reescribe. Para eso están `always` y `hold`.

## Archivos

- `scripts/cafecito.py`. Respaldo central de todos los skills: `D:/Projects/skills/` (con historial git). Después de cambiar el skill, copiarlo ahí.
- Datos de Cafecito: `%LOCALAPPDATA%\Cafecito\` (`holds/`, `commands/`, `status.json`, `logs/`).
