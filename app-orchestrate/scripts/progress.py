"""PROGRESO.md: the single progress file of an app (D:/Documents/Apps/<App>/PROGRESO.md).

Every skill writes here (its stage, notes, decisions, pending items); app-orchestrate reads it to know
where the app is and what comes next. The state lives in a JSON block at the end of the file and
the human part is re-rendered from it on every write, so parallel agents never break the table.

    python progress.py init <app_dir> [--mode standard|fast|ultra] [--auto] [--skip video,anuncio]
    python progress.py status <app_dir> [--json]          where the app is, what is ready, what is stale
    python progress.py begin <app_dir> <stage> [--force]  mark running (refuses if deps are not done)
    python progress.py done <app_dir> <stage> [--note ".."] [--artifact <path>]...
    python progress.py skip <app_dir> <stage> --reason ".."
    python progress.py block <app_dir> <stage> --reason ".."
    python progress.py reopen <app_dir> <stage> [--reason ".."]   back to pending (and marks dependants stale)
    python progress.py note <app_dir> <stage> "<text>"
    python progress.py decide <app_dir> "<text>" [--stage s] [--by user|auto]
    python progress.py todo <app_dir> "<text>" [--owner user|claude] [--stage s]
    python progress.py resolve <app_dir> P-003 [--note ".."]
    python progress.py changes <app_dir> <stage>          what changed since the stage was done (idempotent re-runs)
    python progress.py set <app_dir> mode|auto <value>
    python progress.py render <app_dir>

<stage> is an id of flujo.json, or a cycle (release, bugfix, feature) for begin/done/note.
Exit codes: 0 ok, 1 error, 2 refused (deps not done / lock busy).
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW = json.loads((HERE.parent / "flujo.json").read_text(encoding="utf-8"))
STAGES = {s["id"]: s for s in FLOW["stages"]}
ORDER = [s["id"] for s in FLOW["stages"]]
CYCLES = {c["id"]: c for c in FLOW["cycles"]}
FILE = "PROGRESO.md"
MARK = "<!-- estado-json: no editar a mano; lo escribe app-orchestrate/scripts/progress.py -->"
ICON = {"pending": "⬜", "running": "🔄", "done": "✅", "skipped": "➖", "blocked": "⛔", "stale": "♻️"}
MODES = ("standard", "fast", "ultra")


def now():
    return dt.datetime.now().replace(microsecond=0).isoformat(sep=" ")


def fail(msg, code=1):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


# --- lock + io -------------------------------------------------------------------------------------

class Lock:
    def __init__(self, path):
        self.path = Path(str(path) + ".lock")

    def __enter__(self):
        for _ in range(100):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > 60:
                        self.path.unlink()
                        continue
                except FileNotFoundError:
                    continue
                time.sleep(0.2)
        fail(f"{self.path} is busy (another skill is writing)", 2)

    def __exit__(self, *a):
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass


def app_dir(p):
    d = Path(p).expanduser().resolve()
    if not d.is_dir():
        fail(f"no such app folder: {d}")
    return d


def load(d):
    f = d / FILE
    if not f.exists():
        fail(f"{f} does not exist: run 'progress.py init {d}' (app-orchestrate does it)")
    text = f.read_text(encoding="utf-8")
    if MARK not in text:
        fail(f"{f} has no state block (was it edited by hand?)")
    block = text.split(MARK, 1)[1]
    raw = block.split("```json", 1)[1].split("```", 1)[0]
    st = json.loads(raw)
    # Stages added to flujo.json after this file was created start as pending (never a KeyError).
    for sid in ORDER:
        st["stages"].setdefault(sid, {"status": "pending"})
    return st


def save(d, st):
    st["updated"] = now()
    f = d / FILE
    tmp = f.with_suffix(".tmp")
    tmp.write_text(render(st), encoding="utf-8")
    os.replace(tmp, f)


def app_json(d):
    f = d / "app.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def git(repo, *args):
    if not repo or not Path(repo).is_dir():
        return ""
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip() if r.returncode == 0 else ""


# --- logic -----------------------------------------------------------------------------------------

def dep_ok(st, dep):
    return st["stages"].get(dep, {}).get("status", "pending") in ("done", "skipped")


def blockers(st, sid):
    spec = STAGES[sid]
    out = [d for d in spec.get("deps", []) if not dep_ok(st, d)]
    # soft deps are used when present (and make this stage stale when redone later); they only block while running
    out += [d for d in spec.get("soft", []) if st["stages"].get(d, {}).get("status") == "running"]
    return out


def stale_marks(st):
    """A done stage is stale when one of its deps finished after it."""
    for sid in ORDER:
        s = st["stages"][sid]
        if s["status"] != "done" or not s.get("finished"):
            continue
        for dep in STAGES[sid].get("deps", []) + STAGES[sid].get("soft", []):
            ds = st["stages"].get(dep, {})
            if ds.get("status") == "done" and ds.get("finished", "") > s["finished"]:
                s["status"] = "stale"
                s["stale_by"] = dep
                break


def ready(st):
    return [sid for sid in ORDER if st["stages"][sid]["status"] in ("pending", "stale") and not blockers(st, sid)
            and not (STAGES[sid].get("on_demand") and st["stages"][sid]["status"] == "pending")]


def device_busy(st):
    return [sid for sid in ORDER if st["stages"][sid]["status"] == "running" and STAGES[sid].get("device")]


def log(st, stage, text):
    st["log"].append({"ts": now(), "stage": stage, "text": text})
    st["log"] = st["log"][-300:]


# --- render ----------------------------------------------------------------------------------------

def render(st):
    L = []
    L.append(f"# {st['app']} — Progreso")
    L.append("")
    L.append(f"Un solo lugar para retomar el trabajo. Lo escriben `app-orchestrate` y cada skill con "
             f"`progress.py`; **no editar el bloque de estado a mano** (las notas libres van en la sección "
             f"«Notas del usuario», que se conserva).")
    L.append("")
    mode = {"standard": "estándar", "fast": "fast", "ultra": "ultra fast"}[st["mode"]]
    L.append(f"- **Modo:** {mode} · **Automático:** {'sí' if st['auto'] else 'no'} · "
             f"**Paquete:** `{st.get('package', '?')}` · **Repo:** `{st.get('repo', '?')}`")
    L.append(f"- **Actualizado:** {st.get('updated', '')}")
    rd = ready(st)
    running = [s for s in ORDER if st["stages"][s]["status"] == "running"]
    L.append(f"- **En curso:** {', '.join(running) or '—'}")
    L.append(f"- **Siguiente:** {', '.join(f'`{s}` ({STAGES[s]['skill']})' for s in rd) or '—'}")
    blocked = [s for s in ORDER if st["stages"][s]["status"] == "blocked"]
    if blocked:
        L.append(f"- **Bloqueado:** " + "; ".join(f"`{s}`: {st['stages'][s].get('reason', '')}" for s in blocked))
    pend_user = [t for t in st["todos"] if not t.get("done") and t.get("owner") == "user"]
    if pend_user:
        L.append(f"- **Te toca a ti:** " + "; ".join(f"{t['id']} {t['text']}" for t in pend_user))
    L.append("")
    L.append("## Etapas")
    L.append("")
    L.append("| # | Etapa | Skill | Estado | Depende de | Hecho | Nota |")
    L.append("|---|---|---|---|---|---|---|")
    for i, sid in enumerate(ORDER, 1):
        s, spec = st["stages"][sid], STAGES[sid]
        deps = ", ".join(spec.get("deps", []) + [f"({x})" for x in spec.get("soft", [])]) or "—"
        note = s.get("note") or s.get("reason") or (f"cambió `{s['stale_by']}`" if s.get("stale_by") else "")
        L.append(f"| {i} | {spec['title']} | `{spec['skill']}` | {ICON[s['status']]} {s['status']} | {deps} | "
                 f"{(s.get('finished') or '')[:16]} | {note.replace('|', '/')} |")
    L.append("")
    L.append("## Pendientes")
    L.append("")
    todo = [t for t in st["todos"] if not t.get("done")]
    if not todo:
        L.append("Nada pendiente.")
    for t in todo:
        who = "👤 tú" if t.get("owner") == "user" else "🤖 Claude"
        L.append(f"- [ ] **{t['id']}** {who} · `{t.get('stage') or '-'}` · {t['text']}")
    done_t = [t for t in st["todos"] if t.get("done")][-10:]
    for t in done_t:
        L.append(f"- [x] ~~{t['id']} {t['text']}~~ {t.get('resolution', '')}")
    L.append("")
    L.append("## Decisiones")
    L.append("")
    if not st["decisions"]:
        L.append("Ninguna todavía.")
    for x in st["decisions"]:
        by = "usuario" if x.get("by") == "user" else "automática, revisar"
        L.append(f"- **{x['id']}** ({x['date'][:10]}, {by}, `{x.get('stage') or '-'}`): {x['text']}")
    L.append("")
    L.append("## Notas por skill")
    L.append("")
    for sid in list(ORDER) + list(CYCLES):
        notes = st["notes"].get(sid)
        if notes:
            L.append(f"### {sid}")
            L.extend(f"- {n}" for n in notes[-15:])
            L.append("")
    L.append("## Bitácora (últimas 40)")
    L.append("")
    for e in st["log"][-40:][::-1]:
        L.append(f"- {e['ts'][:16]} `{e['stage']}` {e['text']}")
    L.append("")
    L.append("## Notas del usuario")
    L.append("")
    L.append(st.get("user_notes", "").strip() or "(escribe aquí lo que quieras; se conserva)")
    L.append("")
    L.append(MARK)
    L.append("```json")
    L.append(json.dumps(st, ensure_ascii=False, indent=1))
    L.append("```")
    L.append("")
    return "\n".join(L)


def keep_user_notes(d, st):
    """The 'Notas del usuario' section is free text: keep what the user wrote there."""
    f = d / FILE
    if not f.exists():
        return
    text = f.read_text(encoding="utf-8")
    if "## Notas del usuario" in text:
        part = text.split("## Notas del usuario", 1)[1].split(MARK, 1)[0].strip()
        if part and not part.startswith("(escribe aquí"):
            st["user_notes"] = part


# --- commands --------------------------------------------------------------------------------------

def cmd_init(a):
    d = app_dir(a.app_dir)
    f = d / FILE
    aj = app_json(d)
    with Lock(f):
        if f.exists():
            st = load(d)
            for sid in ORDER:  # new stages added to flujo.json later
                st["stages"].setdefault(sid, {"status": "pending"})
            print(f"{f} already exists: kept (mode {st['mode']}).")
        else:
            st = {"schema": 1, "app": aj.get("name") or d.name, "slug": aj.get("slug", d.name.lower()),
                  "package": aj.get("package"), "repo": (aj.get("repo") or {}).get("path"), "app_dir": str(d),
                  "mode": a.mode, "auto": a.auto, "created": now(),
                  "stages": {sid: {"status": "pending"} for sid in ORDER},
                  "decisions": [], "todos": [], "log": [], "notes": {}}
            for sid in ORDER:
                if a.mode not in STAGES[sid].get("modes", MODES):
                    st["stages"][sid] = {"status": "skipped", "reason": f"no corre en modo {a.mode}"}
            log(st, "app-orchestrate", f"PROGRESO.md creado (modo {a.mode}, automático {a.auto})")
            print(f"Created {f}")
        for sid in filter(None, (a.skip or "").split(",")):
            if sid not in STAGES:
                fail(f"unknown stage {sid}")
            st["stages"][sid] = {"status": "skipped", "reason": "decidido al inicio"}
        keep_user_notes(d, st)
        save(d, st)


def cmd_status(a):
    d = app_dir(a.app_dir)
    st = load(d)
    stale_marks(st)
    rd = ready(st)
    busy = device_busy(st)
    if a.json:
        print(json.dumps({"mode": st["mode"], "auto": st["auto"],
                          "stages": {k: v["status"] for k, v in st["stages"].items()},
                          "ready": rd, "device_busy": busy,
                          "parallel_now": [s for s in rd if not (busy and STAGES[s].get("device"))],
                          "pending_user": [t for t in st["todos"] if not t.get("done") and t.get("owner") == "user"]},
                         ensure_ascii=False, indent=1))
        return
    print(f"{st['app']} · modo {st['mode']} · automático {st['auto']}")
    for sid in ORDER:
        s = st["stages"][sid]
        extra = f"  ← espera: {', '.join(blockers(st, sid))}" if s["status"] in ("pending", "stale") and blockers(st, sid) else ""
        print(f"  {ICON[s['status']]} {sid:18} {STAGES[sid]['skill']:26} {s['status']}{extra}")
    print(f"Listas para empezar: {', '.join(rd) or '—'}")
    if busy:
        print(f"Teléfono ocupado por: {', '.join(busy)} (no lanzar otra etapa con teléfono)")


def need_stage(sid, cycles=False):
    if sid in STAGES or (cycles and sid in CYCLES):
        return
    fail(f"unknown stage '{sid}'. Stages: {', '.join(ORDER)}" + (f"; cycles: {', '.join(CYCLES)}" if cycles else ""))


def cmd_begin(a):
    need_stage(a.stage, cycles=True)
    d = app_dir(a.app_dir)
    with Lock(d / FILE):
        st = load(d)
        if a.stage in CYCLES:
            log(st, a.stage, f"inicio ({a.note or CYCLES[a.stage]['skill']})")
            save(d, st)
            print("OK")
            return
        stale_marks(st)
        b = blockers(st, a.stage)
        if b and not a.force:
            fail(f"'{a.stage}' waits for: {', '.join(b)} (use --force only if the user decided it)", 2)
        busy = [x for x in device_busy(st) if x != a.stage]
        if STAGES[a.stage].get("device") and busy and not a.force:
            fail(f"the phone is in use by: {', '.join(busy)}", 2)
        s = st["stages"][a.stage]
        prev = s.get("commit")
        s.update({"status": "running", "started": now(), "commit": git(st.get("repo"), "rev-parse", "HEAD") or prev})
        s.pop("reason", None)
        s.pop("stale_by", None)
        log(st, a.stage, "inicio" + (f" (forzado: {', '.join(b)})" if b else ""))
        save(d, st)
    print(f"OK: {a.stage} running")
    if prev:
        changes(st, a.stage, prev)


def cmd_done(a):
    need_stage(a.stage, cycles=True)
    d = app_dir(a.app_dir)
    with Lock(d / FILE):
        st = load(d)
        if a.stage in STAGES:
            s = st["stages"][a.stage]
            s.update({"status": "done", "finished": now(),
                      "commit": git(st.get("repo"), "rev-parse", "HEAD") or s.get("commit")})
            if a.note:
                s["note"] = a.note
            if a.artifact:
                s["artifacts"] = sorted(set(s.get("artifacts", []) + a.artifact))
        log(st, a.stage, "terminado" + (f": {a.note}" if a.note else ""))
        stale_marks(st)
        save(d, st)
        print(f"OK: {a.stage} done. Ready now: {', '.join(ready(st)) or '—'}")


def set_status(a, status):
    need_stage(a.stage)
    d = app_dir(a.app_dir)
    with Lock(d / FILE):
        st = load(d)
        s = st["stages"][a.stage]
        s["status"] = status
        if a.reason:
            s["reason"] = a.reason
        if status == "pending":
            for sid in ORDER:  # everything downstream that was done becomes stale
                if a.stage in STAGES[sid].get("deps", []) + STAGES[sid].get("soft", []) and st["stages"][sid]["status"] == "done":
                    st["stages"][sid]["status"] = "stale"
                    st["stages"][sid]["stale_by"] = a.stage
        log(st, a.stage, f"{status}" + (f": {a.reason}" if a.reason else ""))
        save(d, st)
    print(f"OK: {a.stage} {status}")


def cmd_note(a):
    need_stage(a.stage, cycles=True) if a.stage != "app-orchestrate" else None
    d = app_dir(a.app_dir)
    with Lock(d / FILE):
        st = load(d)
        st["notes"].setdefault(a.stage, []).append(f"{now()[:16]} {a.text}")
        st["notes"][a.stage] = st["notes"][a.stage][-50:]
        save(d, st)
    print("OK")


def next_id(items, prefix):
    return f"{prefix}-{len(items) + 1:03d}"


def cmd_decide(a):
    d = app_dir(a.app_dir)
    with Lock(d / FILE):
        st = load(d)
        x = {"id": next_id(st["decisions"], "D"), "date": now(), "by": a.by, "stage": a.stage, "text": a.text}
        st["decisions"].append(x)
        log(st, a.stage or "app-orchestrate", f"decisión {x['id']}")
        save(d, st)
    print(x["id"])


def cmd_todo(a):
    d = app_dir(a.app_dir)
    with Lock(d / FILE):
        st = load(d)
        same = [t for t in st["todos"] if not t.get("done") and t["text"] == a.text]
        if same:  # idempotent
            print(same[0]["id"])
            return
        t = {"id": next_id(st["todos"], "P"), "date": now(), "owner": a.owner, "stage": a.stage, "text": a.text}
        st["todos"].append(t)
        save(d, st)
    print(t["id"])


def cmd_resolve(a):
    d = app_dir(a.app_dir)
    with Lock(d / FILE):
        st = load(d)
        for t in st["todos"]:
            if t["id"] == a.id:
                t["done"], t["resolution"], t["closed"] = True, a.note or "", now()
                log(st, t.get("stage") or "app-orchestrate", f"{a.id} resuelto")
                save(d, st)
                print("OK")
                return
    fail(f"no pending item {a.id}")


def changes(st, sid, since=None):
    s = st["stages"].get(sid, {})
    since = since or s.get("commit")
    repo = st.get("repo")
    print(f"Changes for '{sid}' (last done {s.get('finished') or 'never'}):")
    if since and repo:
        lines = git(repo, "log", "--oneline", f"{since}..HEAD")
        print(f"  commits in the app since then: {len(lines.splitlines()) if lines else 0}")
        for l in lines.splitlines()[:20]:
            print(f"    {l}")
        stat = git(repo, "diff", "--stat", since, "HEAD")
        if stat:
            print("  " + stat.splitlines()[-1].strip())
        dirty = git(repo, "status", "--porcelain")
        if dirty:
            print(f"  uncommitted files: {len(dirty.splitlines())}")
    else:
        print("  no commit recorded: run the stage in full")
    newer = [dep for dep in STAGES.get(sid, {}).get("deps", []) + STAGES.get(sid, {}).get("soft", [])
             if st["stages"].get(dep, {}).get("finished", "") > (s.get("finished") or "")]
    if newer and s.get("finished"):
        print(f"  upstream stages redone since then: {', '.join(newer)}")


def cmd_changes(a):
    need_stage(a.stage)
    st = load(app_dir(a.app_dir))
    changes(st, a.stage)


def cmd_set(a):
    d = app_dir(a.app_dir)
    with Lock(d / FILE):
        st = load(d)
        if a.key == "mode":
            if a.value not in MODES:
                fail(f"mode is one of {MODES}")
            st["mode"] = a.value
        elif a.key == "auto":
            st["auto"] = a.value.lower() in ("1", "true", "yes", "si", "sí", "on")
        else:
            fail("set mode|auto")
        log(st, "app-orchestrate", f"{a.key} = {a.value}")
        save(d, st)
    print("OK")


def cmd_render(a):
    d = app_dir(a.app_dir)
    with Lock(d / FILE):
        st = load(d)
        keep_user_notes(d, st)
        stale_marks(st)
        save(d, st)
    print("OK")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    x = sp.add_parser("init"); x.add_argument("app_dir"); x.add_argument("--mode", choices=MODES, default="standard")
    x.add_argument("--auto", action="store_true"); x.add_argument("--skip"); x.set_defaults(f=cmd_init)
    x = sp.add_parser("status"); x.add_argument("app_dir"); x.add_argument("--json", action="store_true"); x.set_defaults(f=cmd_status)
    x = sp.add_parser("begin"); x.add_argument("app_dir"); x.add_argument("stage"); x.add_argument("--force", action="store_true")
    x.add_argument("--note"); x.set_defaults(f=cmd_begin)
    x = sp.add_parser("done"); x.add_argument("app_dir"); x.add_argument("stage"); x.add_argument("--note")
    x.add_argument("--artifact", action="append"); x.set_defaults(f=cmd_done)
    for name, status in (("skip", "skipped"), ("block", "blocked"), ("reopen", "pending")):
        x = sp.add_parser(name); x.add_argument("app_dir"); x.add_argument("stage")
        x.add_argument("--reason", required=name != "reopen"); x.set_defaults(f=lambda a, s=status: set_status(a, s))
    x = sp.add_parser("note"); x.add_argument("app_dir"); x.add_argument("stage"); x.add_argument("text"); x.set_defaults(f=cmd_note)
    x = sp.add_parser("decide"); x.add_argument("app_dir"); x.add_argument("text"); x.add_argument("--stage")
    x.add_argument("--by", choices=("user", "auto"), default="user"); x.set_defaults(f=cmd_decide)
    x = sp.add_parser("todo"); x.add_argument("app_dir"); x.add_argument("text"); x.add_argument("--stage")
    x.add_argument("--owner", choices=("user", "claude"), default="claude"); x.set_defaults(f=cmd_todo)
    x = sp.add_parser("resolve"); x.add_argument("app_dir"); x.add_argument("id"); x.add_argument("--note"); x.set_defaults(f=cmd_resolve)
    x = sp.add_parser("changes"); x.add_argument("app_dir"); x.add_argument("stage"); x.set_defaults(f=cmd_changes)
    x = sp.add_parser("set"); x.add_argument("app_dir"); x.add_argument("key"); x.add_argument("value"); x.set_defaults(f=cmd_set)
    x = sp.add_parser("render"); x.add_argument("app_dir"); x.set_defaults(f=cmd_render)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
