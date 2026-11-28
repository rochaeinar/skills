"""Deploy an Android app to Google Play production, with a maintenance flag and an unattended watch of Google's review.

    python deploy.py preflight                     blockers, warnings and the questions to ask BEFORE starting (JSON)
    python deploy.py ship --version-code N [--rollout 1] [--keep-always-on yes|no] [--resume]
                                                   bump, build (tests), commit + push, dry run, publish, Cafecito
                                                   "Siempre", maintenance on, start the watcher. Resumable.
    python deploy.py wait                          blocks until the watch ends or needs attention (exit 0 live, 1 stopped
                                                   or failed, 2 attention, 3 watcher not running)
    python deploy.py status                        state, last checks, watcher alive, maintenance (local and live)
    python deploy.py check                         one verification now, changes nothing
    python deploy.py resume                        restart a watcher that died (reboot, crash)
    python deploy.py stop                          stop watching; maintenance is left as it is
    python deploy.py maintenance on|off|status     by hand (refused while a watcher runs, unless --force)
    python deploy.py watch                         the watcher itself (ship/resume start it detached)

Run from the Android project's folder (or --project). The app's Play data folder is found like play-console does, or
--app. Settings: "deploy" in that folder's play.json (see SKILL.md). State and log: <data folder>/deploy/.
Run without -I: play-console signs its token with the "cryptography" package.
"""
import argparse
import ctypes
import datetime
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[1]
RELEASE_PY = SKILLS / "android-release" / "scripts" / "release.py"
for folder in (HERE, RELEASE_PY.parent, SKILLS / "play-console" / "scripts", SKILLS / "cafecito" / "scripts"):
    sys.path.insert(0, str(folder))
try:
    import checks
    import cafecito  # the cafecito skill
    import release   # the android-release skill (it imports play-console's play.py)
    import play
except ImportError as e:
    sys.exit(f"ERROR: a skill this one needs is missing: {e} (android-release, play-console and cafecito)")

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
TERMINAL = {"done", "rejected", "anomaly", "error", "stopped"}
STORE_PAGES = [("en", "US"), ("es", "BO")]
CONFIRM_SECONDS = 60
MAX_WATCH = datetime.timedelta(days=7)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


class Stop(Exception):
    """A step failed: the message says what and what to do."""


def now():
    return datetime.datetime.now().astimezone()


def iso(t=None):
    return (t or now()).isoformat(timespec="seconds")


# --- context, state, log ---------------------------------------------------------------------------------

class Ctx:
    def __init__(self, project=None, app=None):
        self.p = release.Project(argparse.Namespace(project=project, app=app))  # chdir to the project
        self.root = self.p.root
        self.cfg = self.p.cfg
        self.package = self.cfg["package"]
        self.data = Path(self.cfg["_dir"])
        self.deploy = self.cfg.get("deploy") or {}
        self.folder = self.data / "deploy"
        self.folder.mkdir(exist_ok=True)
        self.state_file = self.folder / "state.json"
        self.log_file = self.folder / "deploy.log"
        self.interval = int(self.deploy.get("interval_minutes", 10)) * 60
        self.hold_id = "bible-play-deploy-" + self.package.replace(".", "-")

    def maintenance_cfg(self):
        m = self.deploy.get("maintenance")
        if not m or not all(m.get(k) for k in ("file", "key", "publish", "url")):
            raise Stop(f'No "deploy": {{"maintenance": {{file, key, publish, url}}}} in {self.data / "play.json"} (see SKILL.md)')
        return m

    def log(self, message):
        line = f"{iso()} {message}"
        print(line, flush=True)
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def load(self):
        try:
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def save(self, state):
        state["updated"] = iso()
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.state_file)

    def update(self, **changes):
        state = self.load() or {}
        state.update(changes)
        self.save(state)
        return state


# --- processes -------------------------------------------------------------------------------------------

def process_start(pid):
    """Creation time of a process (FILETIME) or None if it is not running."""
    if os.name != "nt" or not pid:
        return None
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        creation, exit_, kernel, user = (ctypes.c_ulonglong() for _ in range(4))
        ok = k32.GetProcessTimes(h, ctypes.byref(creation), ctypes.byref(exit_), ctypes.byref(kernel), ctypes.byref(user))
        code = ctypes.c_ulong()
        if k32.GetExitCodeProcess(h, ctypes.byref(code)) and code.value != 259:  # STILL_ACTIVE
            return None
        return creation.value if ok else None
    finally:
        k32.CloseHandle(h)


def watcher_alive(state):
    w = (state or {}).get("watcher") or {}
    start = process_start(w.get("pid"))
    return start is not None and start == w.get("start")


def run(ctx, cmd, cwd=None):
    """Runs a command, copying its output to the log as it comes. Returns (exit code, last lines)."""
    ctx.log("> " + subprocess.list2cmdline([str(c) for c in cmd]))
    proc = subprocess.Popen([str(c) for c in cmd], cwd=cwd or ctx.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
    tail = []
    for raw in proc.stdout:
        line = raw.decode("utf-8", "replace").rstrip()
        tail = (tail + [line])[-60:]
        with open(ctx.log_file, "a", encoding="utf-8") as f:
            f.write("    " + line + "\n")
        print("    " + line, flush=True)
    return proc.wait(), "\n".join(tail)


def release_py(ctx, *args):
    code, tail = run(ctx, [sys.executable, RELEASE_PY, *args, "--project", ctx.root, "--app", ctx.data])
    return code, tail


def git(ctx, *args, check=True):
    r = subprocess.run(["git", *args], cwd=ctx.root, capture_output=True, text=True, encoding="utf-8",
                       creationflags=CREATE_NO_WINDOW)
    if check and r.returncode != 0:
        raise Stop(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()}")
    return r.stdout.rstrip()  # not strip(): porcelain lines start with a space (" M app/build.gradle")


def spawn_detached(ctx, *args):
    """Starts `deploy.py <args>` outside Claude's process tree (WMI), without a window, so it outlives the session."""
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    cmdline = subprocess.list2cmdline([str(pythonw if pythonw.exists() else exe), str(HERE / "deploy.py"), *args,
                                       "--project", str(ctx.root), "--app", str(ctx.data)])
    q = lambda s: "'" + s.replace("'", "''") + "'"
    ps = (f"$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments "
          f"@{{CommandLine={q(cmdline)}; CurrentDirectory={q(str(ctx.root))}}}; Write-Output \"$($r.ReturnValue) $($r.ProcessId)\"")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                         creationflags=CREATE_NO_WINDOW).stdout.split()
    if len(out) != 2 or out[0] != "0":
        raise Stop(f"Could not start the detached process (WMI answered {out})")
    return int(out[1])


# --- cafecito ---------------------------------------------------------------------------------------------

def cafecito_status():
    code, s = cafecito.run_json(["status"])
    return s if code == 0 else {"running": False, "error": s.get("error"), "code": code}


def cafecito_always(ctx, on):
    code, r = cafecito.run_json(["always", "on" if on else "off"])
    ctx.log(f"Cafecito: no suspender nunca -> {'sí' if on else 'no'} ({'ok' if code == 0 else r.get('error')})")
    return code == 0


def cafecito_hold(ctx, minutes, reason):
    code, r = cafecito.run_json(["hold", ctx.hold_id, "--minutes", str(minutes), "--reason", reason, "--pid", str(os.getpid())])
    if code != 0:
        ctx.log(f"Cafecito: no se pudo renovar el pedido ({r.get('error')})")


def cafecito_release(ctx, state):
    """Back to what the user wants at the end (checks.cafecito_end), and our hold removed."""
    c = state.get("cafecito") or {}
    cafecito.run_json(["unhold", ctx.hold_id])
    if not c.get("set_by_us") and not c.get("always_on_at_start"):
        return
    try:
        want = checks.cafecito_end(c.get("always_on_at_start", False), c.get("keep_always_on"))
    except ValueError:
        return
    current = cafecito_status().get("alwaysOn")
    if current != want:
        cafecito_always(ctx, want)


# --- maintenance ------------------------------------------------------------------------------------------

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache", "Pragma": "no-cache",
                                               "Accept-Language": "en-US,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def maintenance_local(ctx):
    m = ctx.maintenance_cfg()
    path = ctx.root / m["file"]
    with open(path, encoding="utf-8", newline="") as f:
        return checks.get_flag(f.read(), m["key"])


def maintenance_live(ctx):
    m = ctx.maintenance_cfg()
    try:
        return checks.get_flag(fetch(m["url"]), m["key"])
    except (OSError, urllib.error.URLError):
        return None


def set_maintenance(ctx, value):
    """Sets the flag in the file (no commit), publishes it with the app's own script, and only returns once the public
    URL serves the new value. Raises Stop otherwise."""
    m = ctx.maintenance_cfg()
    path = ctx.root / m["file"]
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    if checks.get_flag(text, m["key"]) != value:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(checks.set_flag(text, m["key"], value))
        ctx.log(f"{m['file']}: {m['key']} = {str(value).lower()} (sin commit)")
    if maintenance_live(ctx) == value:
        ctx.log(f"mantenimiento {'ACTIVO' if value else 'desactivado'}: ya publicado en {m['url']}")
        return
    code, tail = run(ctx, m["publish"])
    for attempt in range(10):
        live = maintenance_live(ctx)
        if live == value:
            ctx.log(f"mantenimiento {'ACTIVO' if value else 'desactivado'}: verificado en {m['url']}")
            return
        time.sleep(20)
    raise Stop(f"{m['url']} no sirve {m['key']}={str(value).lower()} (publicación: exit {code})\n{tail[-1500:]}")


# --- the check ----------------------------------------------------------------------------------------------

def check_once(ctx, code, name):
    """One verification: Google's review state of `code` + the public store pages. Never raises."""
    api_ok, rows = True, []
    try:
        rows = play.release_states(ctx.cfg, "production")
    except BaseException as e:  # play.fail() exits; a network error raises: both mean "unknown"
        if isinstance(e, KeyboardInterrupt):
            raise
        api_ok = False
    stores = []
    for hl, gl in STORE_PAGES:
        try:
            html = fetch(f"https://play.google.com/store/apps/details?id={ctx.package}&hl={hl}&gl={gl}&nocache={uuid.uuid4().hex[:8]}")
            stores.append(checks.store_version(html))
        except (OSError, urllib.error.URLError):
            stores.append(None)
    state, highest = checks.review_state(rows, code)
    kind, why = checks.verdict(api_ok, state, highest, code, stores, name)
    return {"at": iso(), "verdict": kind, "why": why, "review": state if api_ok else None, "store": stores}


# --- commands -------------------------------------------------------------------------------------------------

def cmd_preflight(args):
    ctx = Ctx(args.project, args.app)
    blockers, warnings, questions = [], [], []
    code, name, known, new_code, new_name = release.proposal(ctx.p)
    out = {"package": ctx.package, "project": str(ctx.root), "data": str(ctx.data),
           "local": {"versionCode": code, "versionName": name}, "proposed": {"versionCode": new_code, "versionName": new_name}}

    state = ctx.load()
    if state and state.get("phase") not in TERMINAL:
        blockers.append(f"hay un deploy sin terminar ({state.get('version_name')} ({state.get('version_code')}), fase {state.get('phase')}): "
                        "`deploy.py status`, y `ship --resume`, `resume` o `stop`")

    git(ctx, "fetch", "--quiet", check=False)
    dirty = git(ctx, "status", "--porcelain")
    if dirty:
        blockers.append("cambios sin commit (irían al build):\n" + dirty)
    upstream = git(ctx, "rev-parse", "--abbrev-ref", "@{u}", check=False)
    if not upstream:
        blockers.append("la rama no tiene upstream: el commit de versión no se podría subir")
    else:
        behind = int(git(ctx, "rev-list", "--count", "HEAD..@{u}") or 0)
        ahead = int(git(ctx, "rev-list", "--count", "@{u}..HEAD") or 0)
        if behind:
            blockers.append(f"la rama está {behind} commit(s) detrás de {upstream}: hacer pull primero")
        if ahead:
            warnings.append(f"{ahead} commit(s) locales sin subir: se suben con el de versión")
    out["git"] = {"branch": git(ctx, "rev-parse", "--abbrev-ref", "HEAD"), "upstream": upstream}

    rows = play.release_states(ctx.cfg, "production")
    out["production"] = rows
    pending = [r for r in rows if r["state"] in (checks.IN_REVIEW, checks.APPROVED_NOT_PUBLISHED, checks.NOT_SENT, checks.DRAFT)]
    if pending:
        blockers.append(f"producción ya tiene una versión sin terminar: {pending}")

    out["notes_missing"] = release.missing_notes(ctx.p, new_code)
    out["notes_folder"] = str(ctx.data / "changelogs")
    last = ctx.p.git("log", "-1", "--format=%h", "-G", r"versionCode", "--", str(ctx.p.gradle.relative_to(ctx.root)))
    out["commits_since_last_version"] = ctx.p.git("log", "--format=%h %s", f"{last}..HEAD").splitlines() if last else []

    try:
        ctx.maintenance_cfg()
        local, live = maintenance_local(ctx), maintenance_live(ctx)
        out["maintenance"] = {"local": local, "live": live}
        if local is None:
            blockers.append("no se encontró el flag de mantenimiento en el archivo local")
        if live is None:
            blockers.append("no se pudo leer el flag de mantenimiento publicado")
        if local or live:
            questions.append("el modo mantenimiento YA está activo (local o publicado): ¿seguir igual? Al final quedará en false")
    except Stop as e:
        blockers.append(str(e))

    probe = run_probe(ctx, known)
    out["watcher_probe"] = probe
    if not probe.get("ok"):
        blockers.append(f"la vigilancia no podría funcionar desde un proceso independiente: {probe}")

    cs = cafecito_status()
    out["cafecito"] = {k: cs.get(k) for k in ("running", "alwaysOn", "summary", "error")}
    if not cs.get("running"):
        blockers.append("Cafecito no está corriendo: la PC podría suspenderse durante la vigilancia (tecla Windows → «Cafecito»)")
    elif cs.get("alwaysOn"):
        questions.append("Cafecito ya está en «No suspender nunca»: al terminar, ¿lo dejo así (--keep-always-on yes) "
                         "o lo vuelvo al modo normal (--keep-always-on no)?")

    out.update(ok=not blockers, blockers=blockers, warnings=warnings, questions=questions)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if not blockers else 1


def run_probe(ctx, known):
    """Starts `deploy.py probe` exactly like the watcher (detached, no window) and waits for its report: proves that
    process can read Play's API (token from the Credential Manager), the store page and Cafecito."""
    out = ctx.folder / "probe.json"
    out.unlink(missing_ok=True)
    try:
        spawn_detached(ctx, "probe", "--version-code", str(max(c for r in known["releases"] for c in r["versionCodes"])))
    except Stop as e:
        return {"ok": False, "error": str(e)}
    for _ in range(120):
        time.sleep(1)
        if out.exists():
            try:
                return json.loads(out.read_text(encoding="utf-8"))
            except ValueError:
                continue
    return {"ok": False, "error": "el proceso de prueba no respondió en 2 min"}


def cmd_probe(args):
    ctx = Ctx(args.project, args.app)
    report = {"pid": os.getpid()}
    try:
        rows = play.release_states(ctx.cfg, "production")
        report["api"] = bool(rows) or "empty"
    except BaseException as e:
        report["api"] = f"error {type(e).__name__}"
    try:
        report["store"] = checks.store_version(fetch(f"https://play.google.com/store/apps/details?id={ctx.package}&hl=en&gl=US"))
    except (OSError, urllib.error.URLError) as e:
        report["store"] = f"error {e}"
    report["cafecito"] = cafecito_status().get("running")
    report["ok"] = report["api"] is True and bool(report["store"]) and not str(report["store"]).startswith("error") \
        and report["cafecito"] is True
    tmp = ctx.folder / "probe.tmp"
    tmp.write_text(json.dumps(report), encoding="utf-8")
    os.replace(tmp, ctx.folder / "probe.json")
    return 0


def cmd_ship(args):
    ctx = Ctx(args.project, args.app)
    state = ctx.load()
    if state and state.get("phase") not in TERMINAL:
        if not args.resume:
            raise Stop(f"hay un deploy sin terminar (fase {state.get('phase')}): `ship --resume` o `stop`")
        if state.get("version_code") != args.version_code:
            raise Stop(f"el deploy sin terminar es del versionCode {state.get('version_code')}, no {args.version_code}")
        if state.get("phase") == "watching":
            raise Stop("ya está en vigilancia: `deploy.py status` / `resume`")
    else:
        if args.resume:
            raise Stop("no hay un deploy para reanudar")
        state = {"package": ctx.package, "project": str(ctx.root), "app": str(ctx.data), "version_code": args.version_code,
                 "rollout": args.rollout, "phase": "shipping", "steps": {}, "started": iso(), "checks": []}
        ctx.save(state)
    steps = state.setdefault("steps", {})
    code_n = args.version_code

    def done(step, **extra):
        steps[step] = iso()
        state.update(extra)
        ctx.save(state)
        ctx.log(f"== {step}: ok")

    ctx.log(f"== deploy {ctx.package} versionCode {code_n} (rollout {state['rollout']:g})")

    if "checks" not in steps:
        _, _, known, new_code, _ = release.proposal(ctx.p)
        if new_code != code_n:
            raise Stop(f"el próximo versionCode es {new_code}, no {code_n}: las notas deben ser para {new_code}")
        missing = release.missing_notes(ctx.p, code_n)
        if missing:
            raise Stop(f"faltan notas de versión {code_n} en: {', '.join(missing)}")
        if git(ctx, "status", "--porcelain"):
            raise Stop("hay cambios sin commit")
        if maintenance_local(ctx) is None:
            raise Stop("no se encontró el flag de mantenimiento en el archivo local")
        cs = cafecito_status()
        if not cs.get("running"):
            raise Stop("Cafecito no está corriendo")
        keep = {"yes": True, "no": False}.get(args.keep_always_on)
        try:
            checks.cafecito_end(bool(cs.get("alwaysOn")), keep)
        except ValueError as e:
            raise Stop(f"{e}: --keep-always-on yes|no")
        exe = cafecito.find_exe()
        done("checks", cafecito={"always_on_at_start": bool(cs.get("alwaysOn")), "keep_always_on": keep,
                                 "set_by_us": False, "exe": str(exe) if exe else None})

    if "bump" not in steps:
        rc, tail = release_py(ctx, "bump")
        if rc != 0:
            raise Stop("release.py bump falló:\n" + tail[-1500:])
        code, name = ctx.p.version()
        if code != code_n:
            raise Stop(f"build.gradle quedó con versionCode {code}, se esperaba {code_n}")
        done("bump", version_name=name)
    name = state["version_name"]

    if "build" not in steps:
        rc, tail = release_py(ctx, "build")
        if rc != 0:
            raise Stop("release.py build falló (tests o firma):\n" + tail[-2500:])
        done("build")

    if "commit" not in steps:
        gradle = str(ctx.p.gradle.relative_to(ctx.root))
        changed = [l[3:] for l in git(ctx, "status", "--porcelain").splitlines()]
        if [c.replace("\\", "/") for c in changed] != [gradle.replace("\\", "/")]:
            raise Stop(f"para el commit de versión solo debe cambiar {gradle}; cambió: {changed}")
        git(ctx, "add", "--", gradle)
        git(ctx, "commit", "-q", "-m", f"Bump version to {name} ({code_n})")
        done("commit", commit=git(ctx, "rev-parse", "--short", "HEAD"))

    if "push" not in steps:
        git(ctx, "push", "--quiet")
        git(ctx, "fetch", "--quiet")
        if git(ctx, "rev-parse", "HEAD") != git(ctx, "rev-parse", "@{u}"):
            raise Stop("después del push, HEAD no coincide con el remoto")
        done("push")

    if "publish" not in steps:
        known = play.known_versions(ctx.cfg)
        in_prod = any(r["track"] == "production" and code_n in r["versionCodes"] for r in known["releases"])
        if in_prod:
            ctx.log(f"versionCode {code_n} ya está en producción (subido en un intento anterior)")
        else:
            if known["maxVersionCode"] >= code_n:
                raise Stop(f"Play ya vio el versionCode {code_n} pero no está en producción: hay que revisar a mano")
            if "dryrun" not in steps:
                rc, tail = release_py(ctx, "publish", "--track", "production", "--rollout", f"{state['rollout']:g}")
                if rc != 0:
                    raise Stop("el ensayo de Play falló (nada publicado):\n" + tail[-2500:])
                done("dryrun")
            rc, tail = release_py(ctx, "publish", "--track", "production", "--rollout", f"{state['rollout']:g}", "--yes")
            if rc != 0:
                raise Stop("la publicación falló:\n" + tail[-2500:])
            for _ in range(6):
                known = play.known_versions(ctx.cfg)
                if any(r["track"] == "production" and code_n in r["versionCodes"] for r in known["releases"]):
                    break
                time.sleep(10)
            else:
                raise Stop(f"Play no muestra el versionCode {code_n} en producción después de publicar")
        done("publish", published=iso())

    if "cafecito" not in steps:
        c = state["cafecito"]
        if c.get("exe"):
            os.environ["CAFECITO_EXE"] = c["exe"]
        if not c["always_on_at_start"]:
            if cafecito_always(ctx, True):
                c["set_by_us"] = True
            else:
                ctx.log("AVISO: no se pudo poner Cafecito en «Siempre»; la vigilancia igual pide no suspender (hold)")
        cafecito_hold(ctx, ctx.interval // 60 * 3, f"Play: esperando que Google publique {name} ({code_n})")
        done("cafecito", cafecito=c)

    if "maintenance" not in steps:
        set_maintenance(ctx, True)
        done("maintenance", maintenance_on=iso())

    state.update(phase="watching", tracker={}, attention=None)
    ctx.save(state)
    pid = spawn_detached(ctx, "watch")
    for _ in range(30):
        time.sleep(1)
        if watcher_alive(ctx.load()):
            break
    else:
        raise Stop(f"la vigilancia (pid {pid}) no arrancó: ver {ctx.log_file}; `deploy.py resume`")
    done("watcher")
    ctx.log(f"== vigilando cada {ctx.interval // 60} min (pid {pid}). Estado: deploy.py status · esperar: deploy.py wait")
    return 0


def finish_live(ctx, state):
    for attempt in range(3):
        try:
            set_maintenance(ctx, False)
            break
        except Stop as e:
            ctx.log(f"no se pudo quitar el mantenimiento (intento {attempt + 1}/3): {e}")
            if attempt == 2:
                ctx.update(phase="error", attention="La versión está publicada pero NO se pudo quitar el mantenimiento: "
                                                     "`deploy.py maintenance off --force`", result=str(e))
                return 1
            time.sleep(120)
    cafecito_release(ctx, state)
    ctx.update(phase="done", finished=iso(), attention=None,
               result=f"{state['version_name']} ({state['version_code']}) en producción; mantenimiento desactivado")
    ctx.log("== LISTO: versión publicada, mantenimiento desactivado, Cafecito restaurado")
    return 0


def cmd_watch(args):
    ctx = Ctx(args.project, args.app)
    state = ctx.load()
    if not state or state.get("phase") != "watching":
        ctx.log(f"watch: nada que vigilar (fase {state and state.get('phase')})")
        return 1
    if watcher_alive(state) and state["watcher"]["pid"] != os.getpid():
        ctx.log(f"watch: ya hay una vigilancia (pid {state['watcher']['pid']})")
        return 1
    c = state.get("cafecito") or {}
    if c.get("exe"):
        os.environ["CAFECITO_EXE"] = c["exe"]
    state["watcher"] = {"pid": os.getpid(), "start": process_start(os.getpid()), "since": iso()}
    ctx.save(state)
    code, name = state["version_code"], state["version_name"]
    started = datetime.datetime.fromisoformat(state.get("maintenance_on") or iso())
    ctx.log(f"watch: vigilando {name} ({code}) cada {ctx.interval // 60} min (pid {os.getpid()})")
    tracker = checks.Tracker(state.get("tracker"))
    while True:
        state = ctx.load() or {}
        if state.get("phase") != "watching":
            ctx.log(f"watch: fase {state.get('phase')}: termino")
            return 0
        cafecito_hold(ctx, ctx.interval // 60 * 3, f"Play: esperando que Google publique {name} ({code})")
        result = check_once(ctx, code, name)
        decision = tracker.feed(result["verdict"])
        ctx.log(f"check: {result['verdict']} -> {decision} · {result['why']} · revisión {result['review']} · ficha {result['store']}")
        state["checks"] = (state.get("checks") or [])[-99:] + [result]
        state["tracker"] = tracker.to_dict()
        state["last_check"] = result
        if decision == "attention":
            if state.get("attention") != result["why"]:
                state["attention"], state["attention_at"] = result["why"], iso()
        elif state.get("attention") and decision == "wait":
            state["attention"] = None
        ctx.save(state)
        if decision == "live":
            return finish_live(ctx, state)
        if decision in ("stop-rejected", "stop-anomaly"):
            phase = "rejected" if decision == "stop-rejected" else "anomaly"
            ctx.update(phase=phase, finished=iso(), attention=result["why"] + " — el mantenimiento SIGUE ACTIVO",
                       result=result["why"])
            cafecito_release(ctx, ctx.load())
            ctx.log(f"== DETENIDO ({phase}): {result['why']}. Mantenimiento sigue activo.")
            return 1
        if now() - started > MAX_WATCH:
            ctx.update(phase="error", attention="7 días sin publicarse: vigilancia detenida, mantenimiento sigue activo")
            cafecito_release(ctx, ctx.load())
            return 1
        wait_for = CONFIRM_SECONDS if decision == "confirm" else ctx.interval
        deadline = time.monotonic() + wait_for
        while time.monotonic() < deadline:
            time.sleep(min(15, max(1, deadline - time.monotonic())))
            if (ctx.load() or {}).get("phase") != "watching":
                break


def summary(ctx, state, live_maintenance=True):
    s = {k: state.get(k) for k in ("package", "version_code", "version_name", "phase", "attention", "result", "started",
                                   "published", "maintenance_on", "finished", "last_check")}
    s["steps"] = list((state.get("steps") or {}).keys())
    s["watcher_alive"] = watcher_alive(state)
    if live_maintenance:
        try:
            s["maintenance"] = {"local": maintenance_local(ctx), "live": maintenance_live(ctx)}
        except Stop as e:
            s["maintenance"] = str(e)
    return s


def cmd_status(args):
    ctx = Ctx(args.project, args.app)
    state = ctx.load()
    if not state:
        print(json.dumps({"phase": None, "message": "no hay deploys"}, ensure_ascii=False))
        return 0
    print(json.dumps(summary(ctx, state), ensure_ascii=False, indent=1))
    return 0


def cmd_wait(args):
    ctx = Ctx(args.project, args.app)
    since = iso()
    while True:
        state = ctx.load() or {}
        phase = state.get("phase")
        if phase in TERMINAL:
            print(json.dumps(summary(ctx, state), ensure_ascii=False, indent=1))
            return 0 if phase == "done" else 1
        if phase == "watching" and state.get("attention") and (state.get("attention_at") or "") >= since:
            print(json.dumps(summary(ctx, state), ensure_ascii=False, indent=1))
            return 2
        if phase == "watching" and not watcher_alive(state):
            time.sleep(20)  # it may be starting
            if not watcher_alive(ctx.load() or {}):
                print(json.dumps(summary(ctx, ctx.load() or {}), ensure_ascii=False, indent=1))
                return 3
        if phase not in ("watching", "shipping"):
            print(json.dumps({"phase": phase, "message": "nada que esperar"}, ensure_ascii=False))
            return 1
        time.sleep(30)


def cmd_check(args):
    ctx = Ctx(args.project, args.app)
    state = ctx.load() or {}
    code = args.version_code or state.get("version_code")
    name = args.version_name or state.get("version_name")
    if not code or not name:
        raise Stop("--version-code y --version-name (no hay un deploy en curso)")
    print(json.dumps(check_once(ctx, int(code), name), ensure_ascii=False, indent=1))
    return 0


def cmd_resume(args):
    ctx = Ctx(args.project, args.app)
    state = ctx.load() or {}
    if state.get("phase") != "watching":
        raise Stop(f"fase {state.get('phase')}: solo se reanuda una vigilancia (para el envío: ship --resume)")
    if watcher_alive(state):
        print(f"la vigilancia ya corre (pid {state['watcher']['pid']})")
        return 0
    pid = spawn_detached(ctx, "watch")
    for _ in range(30):
        time.sleep(1)
        if watcher_alive(ctx.load()):
            ctx.log(f"vigilancia reanudada (pid {pid})")
            return 0
    raise Stop(f"la vigilancia no arrancó: ver {ctx.log_file}")


def cmd_stop(args):
    ctx = Ctx(args.project, args.app)
    state = ctx.load() or {}
    if state.get("phase") in TERMINAL or not state:
        print("no hay un deploy en curso")
        return 0
    ctx.update(phase="stopped", finished=iso(), result="detenido a mano")
    cafecito_release(ctx, ctx.load())
    ctx.log("== detenido a mano; el mantenimiento queda como está")
    print(json.dumps(summary(ctx, ctx.load()), ensure_ascii=False, indent=1))
    return 0


def cmd_maintenance(args):
    ctx = Ctx(args.project, args.app)
    if args.value == "status":
        print(json.dumps({"local": maintenance_local(ctx), "live": maintenance_live(ctx)}))
        return 0
    state = ctx.load() or {}
    if state.get("phase") == "watching" and watcher_alive(state) and not args.force:
        raise Stop("hay una vigilancia en curso: ella quita el mantenimiento al confirmar (o --force)")
    set_maintenance(ctx, args.value == "on")
    return 0


def main():
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    commands = {}
    for name, fn in (("preflight", cmd_preflight), ("ship", cmd_ship), ("watch", cmd_watch), ("wait", cmd_wait),
                     ("status", cmd_status), ("check", cmd_check), ("resume", cmd_resume), ("stop", cmd_stop),
                     ("maintenance", cmd_maintenance), ("probe", cmd_probe)):
        s = sub.add_parser(name)
        s.add_argument("--project")
        s.add_argument("--app")
        commands[name] = (fn, s)
    commands["ship"][1].add_argument("--version-code", type=int, required=True)
    commands["ship"][1].add_argument("--rollout", type=float, default=1.0)
    commands["ship"][1].add_argument("--keep-always-on", choices=["yes", "no"])
    commands["ship"][1].add_argument("--resume", action="store_true")
    commands["probe"][1].add_argument("--version-code", type=int)
    commands["check"][1].add_argument("--version-code", type=int)
    commands["check"][1].add_argument("--version-name")
    commands["maintenance"][1].add_argument("value", choices=["on", "off", "status"])
    commands["maintenance"][1].add_argument("--force", action="store_true")
    args = ap.parse_args()
    try:
        return commands[args.cmd][0](args)
    except Stop as e:
        print(f"ERROR: {e}", file=sys.stderr if sys.stderr else None)
        try:
            ctx = Ctx(args.project, args.app)
            ctx.log(f"ERROR: {e}")
        except BaseException:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
