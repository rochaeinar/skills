---
name: repo-create
description: Crea (o reutiliza) un repositorio privado en Bitbucket para cualquier carpeta local - apps Android, webs, scripts, herramientas, respaldos - por la API, de forma idempotente y con plan previo. Hace git init, agrega origin, propone un .gitignore según lo que detecta (Python, Node, Gradle, SQLite y siempre los secretos), elige workspace y proyecto (o crea uno nuevo) y, solo si el usuario lo pide, hace el primer commit y el push con revisión de secretos, usando el token guardado en el Administrador de credenciales (el mismo Bitbucket-API de app-init). Úsalo cuando pidan "crear un repo", "subir esto a Bitbucket", "repo para este proyecto", "poner origin", "primer push", "repo-create" o desde otro skill que necesite un repositorio.
---

# repo-create: repositorios en Bitbucket

Un solo script hace todo: `scripts/repocreate.py`. En Windows se corre con `py`:

```bash
py ~/.claude/skills/repo-create/scripts/repocreate.py <comando> ...
```

Cada comando **muestra su plan y no cambia nada hasta que se repite con `--yes`**, y cada paso comprueba antes si ya está hecho. Repetirlo no duplica nada.

## Comandos

| Comando | Qué hace |
|---|---|
| `check` | Comprueba el token y lista los workspaces, los proyectos y los valores por defecto |
| `projects [--json]` | Lista numerada de los proyectos del workspace, con cuántos repos tiene cada uno y sus nombres, para elegir |
| `status <carpeta>` | Muestra git, `origin`, si el repo remoto existe, la rama y lo que falta subir |
| `create <carpeta> [opciones] [--yes]` | Crea el repo **privado** (o reutiliza el que existe), hace `git init` si falta, agrega `origin` y completa el `.gitignore`. **No hace commit ni push** |
| `push <carpeta> [-m "mensaje"] [--allow ruta ...] [--yes]` | Si no hay commits, hace el primero con todo lo que no está ignorado. Después hace `git push -u origin <rama>`. Antes revisa los secretos |
| `auth` | Abre una ventana aparte para guardar el token (solo si `check` falla) |

Opciones de `create`:
- `--slug` (por defecto, el nombre de la carpeta en kebab-case);
- `--workspace` (por defecto, el de `config.json`);
- `--project KEY`, `--project none` (proyecto por defecto del workspace) o `--new-project KEY --project-name "Nombre"` para crear uno nuevo. **Si el repo es nuevo y no se indica proyecto**, `create` muestra la lista de proyectos: en una terminal pregunta el número; si lo corre Claude, se detiene con código 3 para que el usuario elija;
- `--description`;
- `--branch` (por defecto `master`, como el resto de los repos);
- `--ignore PATRÓN ...` para los patrones propios del proyecto;
- `--no-gitignore`;
- `--public`, **solo si el usuario lo pide explícitamente**.

## El `.gitignore` por defecto

`create` solo agrega las reglas que faltan. Compara sin la `/` inicial ni la final, así que `/.gradle/` y `.gradle` cuentan como la misma regla. Nunca borra ni reordena lo que ya hay.

| Bloque | Cuándo | Qué agrega |
|---|---|---|
| Secretos | siempre | `.env*`, `*.jks`, `*.keystore`, `keystore.properties`, `*.p12`, `*.pfx`, `*.pem`, `*.key`, `credentials*.json`, `service-account*.json`, `local.properties`, `.claude/settings.local.json` |
| Logs y temporales | siempre | `*.log`, `logs/`, `*.tmp`, `*.swp` |
| Claude Code | siempre | `.claude/worktrees/` |
| Editores y sistema | siempre | `.vscode/`, `.DS_Store`, `Thumbs.db`, `desktop.ini`; `.idea/` entero, salvo en Android |
| Android | hay `gradlew`, `build.gradle(.kts)`, `settings.gradle(.kts)` o `*/src/main/AndroidManifest.xml` | Lo mismo que la plantilla de `app-init` (`*.iml`, `.gradle`, `build/`, `/captures`, `.externalNativeBuild`, `.cxx`, `.kotlin/`, las partes personales de `.idea/`) y además `*.apk`, `*.aab`, `/app/release/` y `*.hprof` |
| Python | hay `*.py`, `pyproject.toml` o `requirements.txt` | `__pycache__/`, `*.pyc`, `.venv/`, `venv/`, `*.egg-info/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.coverage`, `htmlcov/` |
| Node | hay `package.json` o `*.mjs` | `node_modules/`, `dist/`, `npm-debug.log*`, `.npm/`, `.astro/`, `.wrangler/`. `package.json` y `package-lock.json` sí se versionan |
| SQLite | hay un `*.db` o `*.sqlite` en la raíz | `*.db*`, `*.sqlite*` |

En Android, `google-services.json` **no se bloquea** al hacer push. Su clave de API la restringe Firebase por paquete y firma, y la plantilla de `app-init` también lo versiona.

## Flujo

1. Corre `check`. Si falla, ve a la sección Token.
2. **El usuario elige el proyecto de una lista; nunca lo elige Claude.**
   - Corre `projects --json`. Muéstrale al usuario **todos** los proyectos como una lista numerada, con su clave, nombre y algunos de sus repos, y agrega al final "Sin proyecto" y "Crear uno nuevo".
   - Muestra la lista **en el chat** (no con `AskUserQuestion`: el usuario prefiere ver la lista completa y responder con el número o la clave) y espera su respuesta.
   - No recomiendes ni elijas por tu cuenta. No crees un proyecto si el usuario no lo pidió.
   - El slug por defecto es el nombre de la carpeta: confírmalo en la misma pregunta solo si no es obvio.
3. Corre `create <carpeta> ...` sin `--yes` y muestra el plan. Revisa que el `.gitignore` cubra lo que no debe subir: bases de datos, salidas generadas, datos personales. Lo que falte, agrégalo con `--ignore`.
4. Corre `create ... --yes`.
5. **Solo si el usuario pidió commit o push:**
   - Corre `push <carpeta> -m "mensaje"` sin `--yes` y revisa la lista de archivos con el usuario. Si Claude hace el commit, el mensaje lleva las líneas de atribución que pida la sesión.
   - Después corre `push ... --yes`.
   - Si el script bloquea un archivo (nombre de secreto, contenido parecido a una clave, más de 50 MB), se ignora o se saca. `--allow` solo vale si el usuario confirma que ese archivo es seguro.
6. Dile al usuario la URL del repo y cómo seguir: `git push` normal, o `push` de este skill.

### Si el repo ya tiene `origin`

- Si `origin` apunta a otro lado, el script se detiene. Nunca lo cambies sin preguntar.
- Si el repo remoto ya existe, se reutiliza: no se crea otro ni se pisa nada.

## Token

El skill usa la credencial **`Bitbucket-API`** del Administrador de credenciales de Windows. Es la misma de `app-init` (ver su `SETUP.md`): si `app-init` ya funciona, este skill también.

- Usuario de la credencial: el correo de Atlassian. Contraseña: el API token.
- Permisos del token:
  - `read:user`, `read:workspace` y `read:project` para `check`;
  - `read:repository` y `write:repository` para el push;
  - `admin:repository` para crear repos;
  - `admin:project:bitbucket` para crear proyectos con `--new-project`. El token actual no lo tiene: sin él, crea el proyecto a mano en la web y luego elígelo de la lista.
- **El token nunca pasa por el chat, la línea de comandos ni un archivo.** Las llamadas a la API lo leen de la credencial. `git push` lo recibe por variables de entorno del proceso, con el usuario `x-bitbucket-api-token-auth` (verificado el 2026-12-11), así que no queda en `.git/config`.
- Los tokens vencen (como máximo, 1 año). Si un día responde 401, crea uno nuevo, guárdalo con `auth` y actualiza el respaldo en Bitwarden.

## Archivos

- `scripts/repocreate.py`: el script; usa solo la biblioteca estándar de Python.
- `config.json` (de cada PC, no se respalda): `default_workspace`, `default_project`, `default_branch`. Se crea copiando `config.example.json`.
- Respaldo e historial: `D:/Projects/skills/repo-create/`. Después de cambiar el skill, corre `py D:/Projects/skills/sync_skills.py --pull` y haz commit allí.
