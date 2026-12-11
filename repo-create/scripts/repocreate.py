#!/usr/bin/env python3
"""repo-create: create (or reuse) a private Bitbucket repository for any local folder, idempotently.

    repocreate.py check                        token, user, workspaces, projects, defaults
    repocreate.py auth                         separate window to store the API token (Bitbucket-API, shared with app-init)
    repocreate.py projects [--workspace W] [--json]   projects with their repos, to choose one
    repocreate.py status <path>                git, origin, remote repo, branch, ahead/behind
    repocreate.py create <path> [--slug S] [--workspace W] [--project KEY|none | --new-project KEY --project-name N]
                         (no project given for a new repo: lists the projects and asks; exit 3 if not a terminal)
                         [--public] [--description D] [--branch B] [--no-gitignore] [--ignore PAT ...] [--yes]
    repocreate.py push <path> [--message M] [--allow PATH ...] [--yes]
                         first commit if there is none + push -u origin <branch>; secret scan first.
                         ONLY when the user asks for a commit/push.

Every command is a dry run that prints its plan until --yes is given, and every step checks first whether it
is already done, so running it again changes nothing. The token never passes through the chat, the command
line or a file: it lives in the Windows Credential Manager and reaches git through environment variables.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
CONFIG = SKILL / "config.json"
CRED = "Bitbucket-API"
API = "https://api.bitbucket.org/2.0"
GIT_USER = "x-bitbucket-api-token-auth"   # git over HTTPS with an API token (verified 2026-12-11)
DEFAULTS = {"default_workspace": None, "default_project": None, "default_branch": "master"}

ALWAYS_IGNORE = {  # in every repo, by block
    "secrets and per-machine files": [
        ".env", ".env.*", "*.jks", "*.keystore", "keystore.properties", "*.p12", "*.pfx", "*.pem", "*.key",
        "credentials*.json", "service-account*.json", "local.properties", ".claude/settings.local.json",
    ],
    "logs and temporary files": ["*.log", "logs/", "*.tmp", "*.swp"],
    "Claude Code": [".claude/worktrees/"],
    "editors and OS": [".vscode/", ".DS_Store", "Thumbs.db", "desktop.ini"],
}
JETBRAINS_ALL = [".idea/"]   # whole .idea/ except in Android repos (they share code style)
STACK_IGNORE = {
    "python": ["__pycache__/", "*.pyc", ".venv/", "venv/", "*.egg-info/", ".pytest_cache/",
               ".mypy_cache/", ".ruff_cache/", ".coverage", "htmlcov/"],
    "node": ["node_modules/", "dist/", "npm-debug.log*", ".npm/", ".astro/", ".wrangler/"],
    # Same as app-init's Kotlin template (templates/project-kotlin/.gitignore) + build outputs
    "android": ["*.iml", ".gradle", "build/", "/captures", ".externalNativeBuild", ".cxx", ".kotlin/",
                "/.idea/caches", "/.idea/libraries", "/.idea/modules.xml", "/.idea/workspace.xml",
                "/.idea/navEditor.xml", "/.idea/assetWizardSettings.xml",
                "*.apk", "*.aab", "/app/release/", "*.hprof"],
    "sqlite": ["*.db", "*.db-wal", "*.db-shm", "*.db-journal", "*.sqlite", "*.sqlite3"],
}
# Files whose content matches SECRET_TEXT but are meant to be committed (only a note, never a block)
KNOWN_PUBLIC = {"google-services.json"}   # Firebase config: its API key is restricted by package/SHA
SECRET_NAME = re.compile(r"(^|/)(\.env(\..*)?|.*\.(jks|keystore|p12|pfx|pem|key)|credentials.*\.json|"
                         r"service-account.*\.json|id_rsa|id_ed25519)$", re.I)
SECRET_TEXT = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_\-]{35}|"
                         r"ghp_[0-9A-Za-z]{36}|xox[baprs]-[0-9A-Za-z-]{10,}|sk-[A-Za-z0-9_\-]{32,}|"
                         r"ATATT[0-9A-Za-z_\-=]{20,}")
BIG_FILE_MB = 50


# ------------------------------------------------------------------------------------------- basics

def fail(msg, code=1):
    print(f"ERROR: {msg}")
    sys.exit(code)


def plan(changes, yes):
    if not changes:
        print("Nothing to change: everything is already done.")
        return False
    print("Plan:")
    for c in changes:
        print(f"  - {c}")
    if not yes:
        print("\n(dry run: repeat with --yes to apply)")
    return yes


def config():
    cfg = dict(DEFAULTS)
    if CONFIG.exists():
        cfg.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    return cfg


def git(repo, *args, env=None, check=False):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, errors="replace", env=env)
    if check and r.returncode != 0:
        fail(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()[:400]}")
    return r.stdout.strip() if r.returncode == 0 else None


def slugify(name):
    s = re.sub(r"[^a-z0-9._-]+", "-", name.lower()).strip("-.")
    return s or fail(f"cannot make a slug from {name!r}: pass --slug")


# ------------------------------------------------------------------------- Credential Manager

class Cred:
    """Generic credentials of the Windows Credential Manager (same format as app-init)."""

    @staticmethod
    def _struct(blob_type):
        import ctypes
        import ctypes.wintypes as w

        class CREDENTIAL(ctypes.Structure):
            _fields_ = [("Flags", w.DWORD), ("Type", w.DWORD), ("TargetName", w.LPWSTR), ("Comment", w.LPWSTR),
                        ("LastWritten", w.FILETIME), ("CredentialBlobSize", w.DWORD),
                        ("CredentialBlob", blob_type), ("Persist", w.DWORD),
                        ("AttributeCount", w.DWORD), ("Attributes", ctypes.c_void_p),
                        ("TargetAlias", w.LPWSTR), ("UserName", w.LPWSTR)]
        return ctypes, CREDENTIAL

    @classmethod
    def get(cls, target):
        if sys.platform != "win32":
            return None
        import ctypes
        ctypes, CREDENTIAL = cls._struct(ctypes.POINTER(ctypes.c_ubyte))
        pointer = ctypes.POINTER(CREDENTIAL)()
        if not ctypes.windll.advapi32.CredReadW(target, 1, 0, ctypes.byref(pointer)):
            return None
        try:
            c = pointer.contents
            return c.UserName, bytes(c.CredentialBlob[:c.CredentialBlobSize]).decode("utf-16-le")
        finally:
            ctypes.windll.advapi32.CredFree(pointer)

    @classmethod
    def put(cls, target, user, secret):
        import ctypes
        ctypes, CREDENTIAL = cls._struct(ctypes.c_void_p)
        blob = secret.encode("utf-16-le")
        buf = ctypes.create_string_buffer(blob, len(blob))
        cred = CREDENTIAL(Type=1, TargetName=target, CredentialBlobSize=len(blob),
                          CredentialBlob=ctypes.cast(buf, ctypes.c_void_p), Persist=2, UserName=user)
        if not ctypes.windll.advapi32.CredWriteW(ctypes.byref(cred), 0):
            fail(f"could not store the credential {target}")


def token():
    cred = Cred.get(CRED)
    if not cred:
        fail(f"no Bitbucket token in the Credential Manager ({CRED}): run `repocreate.py auth` (SKILL.md, Token).")
    return cred


def api(method, path, body=None):
    email, tok = token()
    url = path if path.startswith("http") else API + path
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None)
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{email}:{tok}".encode()).decode())
    req.add_header("Accept", "application/json")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read() or b"{}")
        except ValueError:
            detail = {}
        return e.code, detail
    except urllib.error.URLError as e:
        fail(f"no connection to Bitbucket: {e.reason}")


def git_auth_env():
    """git env that authenticates to bitbucket.org with the stored token, without writing it anywhere."""
    _, tok = token()
    header = "Authorization: Basic " + base64.b64encode(f"{GIT_USER}:{tok}".encode()).decode()
    return {**os.environ, "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "http.https://bitbucket.org/.extraHeader", "GIT_CONFIG_VALUE_0": header,
            "GIT_CONFIG_KEY_1": "credential.helper", "GIT_CONFIG_VALUE_1": "", "GIT_TERMINAL_PROMPT": "0"}


def workspace_of(a, cfg):
    if a.workspace:
        return a.workspace
    if cfg.get("default_workspace"):
        return cfg["default_workspace"]
    st, ws = api("GET", "/user/workspaces?pagelen=50")
    slugs = [v["workspace"]["slug"] for v in ws.get("values", [])] if st == 200 else []
    if len(slugs) == 1:
        return slugs[0]
    fail(f"choose a workspace with --workspace (or default_workspace in config.json): {slugs}")


def parse_remote(url):
    m = re.match(r"(?:https://(?:[^@/]+@)?bitbucket\.org/|git@bitbucket\.org:)([^/]+)/([^/]+?)(?:\.git)?$", url or "")
    return (m.group(1), m.group(2)) if m else None


# ------------------------------------------------------------------------------------- commands

def cmd_auth(a):
    if not a.here:
        subprocess.Popen([sys.executable, str(Path(__file__)), "auth", "--here"],
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        print("Opened a separate window: type the Atlassian e-mail and the API token there (hidden).")
        return
    import getpass
    email = input("Atlassian account e-mail: ").strip()
    tok = getpass.getpass("Bitbucket API token (hidden): ").strip()
    Cred.put(CRED, email, tok)
    st, me = api("GET", "/user")
    print(f"Stored {CRED}. Check: HTTP {st} {me.get('username', me.get('error', ''))}")
    input("Enter to close")


def cmd_check(a):
    cfg = config()
    st, me = api("GET", "/user")
    if st != 200:
        fail(f"HTTP {st}: {me}. Token expired or without read:user:bitbucket (SKILL.md, Token).")
    print(f"OK: {me.get('username')} ({me.get('display_name')})")
    print(f"defaults (config.json): workspace={cfg['default_workspace']} project={cfg['default_project']} "
          f"branch={cfg['default_branch']}")
    st, ws = api("GET", "/user/workspaces?pagelen=50")
    if st != 200:
        print(f"  workspaces: HTTP {st} (needs read:workspace:bitbucket)")
        return
    for v in ws.get("values", []):
        slug = v["workspace"]["slug"]
        print(f"  workspace {slug} ({'admin' if v.get('administrator') else 'member'})")
        st, pr = api("GET", f"/workspaces/{slug}/projects?pagelen=100&fields=values.key,values.name")
        for p in pr.get("values", []) if st == 200 else []:
            print(f"    project {p['key']:<8} {p['name']}")
        if st != 200:
            print(f"    projects: HTTP {st} (needs read:project:bitbucket)")


def list_projects(ws):
    """[(key, name, [repo slugs])] of a workspace, in Bitbucket's order."""
    st, pr = api("GET", f"/workspaces/{ws}/projects?pagelen=100&fields=values.key,values.name")
    if st != 200:
        fail(f"HTTP {st} listing projects of {ws} (needs read:project:bitbucket): {pr}")
    repos, url = {}, f"{API}/repositories/{ws}?pagelen=100&fields=next,values.slug,values.project.key"
    while url:
        st, page = api("GET", url)
        if st != 200:
            break
        for r in page.get("values", []):
            repos.setdefault((r.get("project") or {}).get("key"), []).append(r["slug"])
        url = page.get("next")
    return [(p["key"], p["name"], sorted(repos.get(p["key"], []))) for p in pr.get("values", [])]


def print_projects(ws, projects):
    print(f"Projects in {ws}:")
    for i, (key, name, repos) in enumerate(projects, 1):
        sample = ", ".join(repos[:5]) + (f" … (+{len(repos) - 5})" if len(repos) > 5 else "")
        print(f"  {i:>2}. {key:<8} {name:<16} {len(repos):>3} repos  {sample}")


def choose_project(ws):
    """Project for a new repo when none was given: interactive in a terminal, otherwise list and stop."""
    projects = list_projects(ws)
    print_projects(ws, projects)
    ans = None
    if sys.stdin.isatty():
        try:
            ans = input("Project number or key (Enter = none, 'new' = create one): ").strip()
        except EOFError:
            ans = None   # no real terminal (e.g. run by Claude): list and stop
    if ans is not None:
        if not ans:
            return None
        if ans.lower() == "new":
            fail("repeat with --new-project KEY --project-name \"Name\"")
        if ans.isdigit() and 1 <= int(ans) <= len(projects):
            return projects[int(ans) - 1][0]
        keys = {k.upper(): k for k, _, _ in projects}
        return keys.get(ans.upper()) or fail(f"unknown project {ans!r}")
    print("\nChoose one and repeat: --project KEY | --project none | --new-project KEY --project-name \"Name\"")
    sys.exit(3)


def cmd_projects(a):
    cfg = config()
    ws = workspace_of(a, cfg)
    projects = list_projects(ws)
    if a.json:
        print(json.dumps([{"key": k, "name": n, "repos": r} for k, n, r in projects], ensure_ascii=False))
    else:
        print_projects(ws, projects)


def cmd_status(a):
    repo = Path(a.path).resolve()
    if not (repo / ".git").exists():
        print(f"{repo}: not a git repository (create would run git init)")
        return
    branch = git(repo, "branch", "--show-current")
    origin = git(repo, "remote", "get-url", "origin")
    print(f"{repo}\n  branch: {branch}\n  origin: {origin or 'none'}")
    print(f"  commits: {git(repo, 'rev-list', '--count', 'HEAD') or 0}")
    pr = parse_remote(origin)
    if pr:
        st, r = api("GET", f"/repositories/{pr[0]}/{pr[1]}?fields=full_name,is_private,mainbranch.name,project.key")
        print(f"  remote: HTTP {st} {r if st == 200 else ''}")
        if st == 200 and branch:
            git(repo, "fetch", "origin", env=git_auth_env())
            counts = git(repo, "rev-list", "--left-right", "--count", f"HEAD...origin/{branch}")
            print(f"  ahead/behind origin/{branch}: {counts or 'branch not pushed yet'}")


def detect_stacks(repo):
    names = {p.name for p in repo.iterdir()} if repo.exists() else set()
    found = set()

    def any_file(pattern):
        return next((True for _ in repo.rglob(pattern)), False)

    if names & {"pyproject.toml", "requirements.txt", "setup.py"} or any_file("*.py"):
        found.add("python")
    if "package.json" in names or any_file("*.mjs"):
        found.add("node")
    if names & {"build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts", "gradlew"} \
            or next(repo.glob("*/src/main/AndroidManifest.xml"), None):
        found.add("android")
    if any(p.suffix in (".db", ".sqlite") for p in repo.iterdir() if p.is_file()):
        found.add("sqlite")
    return sorted(found)


def norm(pattern):
    """'/.gradle/' and '.gradle' are the same rule for the duplicate check."""
    return pattern.strip().strip("/")


def gitignore_changes(repo, extra=()):
    path = repo / ".gitignore"
    text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
    have = {norm(l) for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")}
    stacks = detect_stacks(repo)
    wanted = list(ALWAYS_IGNORE.items())
    if "android" not in stacks:
        wanted.append(("JetBrains IDEs", JETBRAINS_ALL))
    wanted += [(st, STACK_IGNORE[st]) for st in stacks]
    if extra:
        wanted.append(("this project", list(extra)))
    blocks = []
    for title, pats in wanted:
        m = [p for p in pats if norm(p) not in have]
        have |= {norm(p) for p in m}
        if m:
            blocks.append((title, m))
    return path, blocks


def cmd_create(a):
    cfg = config()
    repo = Path(a.path).resolve()
    if not repo.is_dir():
        fail(f"{repo} does not exist")
    ws = workspace_of(a, cfg)
    slug = a.slug or slugify(repo.name)
    project = a.new_project or a.project or cfg.get("default_project")
    if project and project.lower() == "none":
        project = None
    branch = a.branch or cfg.get("default_branch") or "master"
    remote = f"https://bitbucket.org/{ws}/{slug}.git"

    changes = []
    st, existing = api("GET", f"/repositories/{ws}/{slug}")
    if st == 200:
        changes.append(f"repository {ws}/{slug} already exists "
                       f"({'private' if existing.get('is_private') else 'PUBLIC'}): reuse it")
    elif st == 404:
        if not (a.new_project or a.project or cfg.get("default_project")):
            project = choose_project(ws)
        if a.new_project:
            pst, _ = api("GET", f"/workspaces/{ws}/projects/{a.new_project}")
            if pst != 200:
                if not a.project_name:
                    fail("--new-project needs --project-name")
                changes.append(f"create private project {a.new_project} ({a.project_name}) in {ws}")
        elif project:
            pst, _ = api("GET", f"/workspaces/{ws}/projects/{project}")
            if pst != 200:
                fail(f"project {project} not found in {ws} (HTTP {pst}): see `check`, or use --new-project")
        changes.append(f"create {'PUBLIC' if a.public else 'private'} repository {ws}/{slug}"
                       + (f" in project {project}" if project else " (workspace default project)"))
    else:
        fail(f"HTTP {st} reading {ws}/{slug}: {existing}")

    has_git = (repo / ".git").exists()
    if not has_git:
        changes.append(f"git init -b {branch}")
    current = git(repo, "remote", "get-url", "origin") if has_git else None
    if current and parse_remote(current) != (ws, slug):
        fail(f"origin is already {current}: decide with the user before changing it")
    if not current:
        changes.append(f"git remote add origin {remote}")
    gi_path, gi_blocks = (None, []) if a.no_gitignore else gitignore_changes(repo, a.ignore or [])
    for title, pats in gi_blocks:
        changes.append(f".gitignore += [{title}] {' '.join(pats)}")
    actionable = [c for c in changes if not c.startswith("repository ")]
    if actionable:
        changes.append("no commit and no push (only `push`, and only when the user asks)")
    if not plan(changes if actionable else [], a.yes):
        if st == 200 and current:
            print(f"OK: origin = {current}")
        return

    if st == 404:
        if a.new_project:
            pst, _ = api("GET", f"/workspaces/{ws}/projects/{a.new_project}")
            if pst != 200:
                pst, pr = api("POST", f"/workspaces/{ws}/projects",
                              {"key": a.new_project, "name": a.project_name, "is_private": True})
                if pst not in (200, 201):
                    fail(f"HTTP {pst} creating project: {pr}. A 403 means the token lacks admin:project:bitbucket: "
                         "(SKILL.md, Token).")
                print(f"Created project {a.new_project}")
        body = {"scm": "git", "is_private": not a.public, "fork_policy": "no_public_forks"}
        if project:
            body["project"] = {"key": project}
        if a.description:
            body["description"] = a.description
        cst, created = api("POST", f"/repositories/{ws}/{slug}", body)
        if cst not in (200, 201):
            fail(f"HTTP {cst}: {created}. A 403 means the token lacks admin:repository:bitbucket "
                 "(SKILL.md, Token).")
        print(f"Created {created.get('links', {}).get('html', {}).get('href', remote)}")
    if not has_git:
        git(repo, "init", "-b", branch, check=True)
    if not current:
        git(repo, "remote", "add", "origin", remote, check=True)
    if gi_blocks:
        text = gi_path.read_text(encoding="utf-8") if gi_path.exists() else ""
        if text and not text.endswith("\n"):
            text += "\n"
        for title, pats in gi_blocks:
            text += f"\n# {title} (repo-create)\n" + "\n".join(pats) + "\n"
        gi_path.write_text(text.lstrip("\n"), encoding="utf-8", newline="\n")
    print(f"OK: origin = {remote}  (branch {git(repo, 'branch', '--show-current') or branch})")


def scan(repo, paths, allow):
    """Files that must not be pushed: secret-looking names, secret-looking content, very large files."""
    bad = []
    for rel in paths:
        if rel in allow:
            continue
        p = repo / rel
        if not p.is_file():
            continue
        if SECRET_NAME.search(rel.replace("\\", "/")):
            bad.append(f"{rel}: secret-looking file name")
            continue
        size = p.stat().st_size
        if size > BIG_FILE_MB * 1024 * 1024:
            bad.append(f"{rel}: {size // (1024 * 1024)} MB (> {BIG_FILE_MB} MB)")
            continue
        if size < 1024 * 1024 and Path(rel).name not in KNOWN_PUBLIC:
            try:
                if SECRET_TEXT.search(p.read_text(encoding="utf-8", errors="ignore")):
                    bad.append(f"{rel}: content looks like a key or token")
            except OSError:
                pass
    return bad


def cmd_push(a):
    repo = Path(a.path).resolve()
    if not (repo / ".git").exists():
        fail("not a git repository: run `create` first")
    origin = git(repo, "remote", "get-url", "origin")
    if not parse_remote(origin):
        fail(f"origin is {origin or 'missing'}: this command only pushes to bitbucket.org (run `create`)")
    if not (git(repo, "config", "user.name") and git(repo, "config", "user.email")):
        fail("git user.name / user.email are not set: ask the user and set them")
    branch = git(repo, "branch", "--show-current") or fail("detached HEAD: check out a branch first")
    has_commits = git(repo, "rev-parse", "--verify", "HEAD") is not None
    changes = []
    if not has_commits:
        listed = git(repo, "ls-files", "--others", "--cached", "--exclude-standard") or ""
        files = [f for f in listed.splitlines() if f]
        if not files:
            fail("nothing to commit (everything ignored or empty folder)")
        bad = scan(repo, files, set(a.allow or []))
        if bad:
            print("Blocked, these would be committed:")
            for b in bad:
                print(f"  - {b}")
            fail("add them to .gitignore, or, if the user confirms they are safe, repeat with --allow <path>", 2)
        if not a.message:
            fail("the first commit needs --message")
        changes.append(f"first commit of {len(files)} files: {', '.join(files[:12])}{' …' if len(files) > 12 else ''}")
    else:
        dirty = git(repo, "status", "--porcelain")
        if dirty:
            print(f"Note: uncommitted changes stay local (not pushed):\n{dirty}")
        out = git(repo, "diff", "--name-only", f"origin/{branch}..HEAD") if git(
            repo, "rev-parse", "--verify", f"origin/{branch}") else git(repo, "ls-files")
        bad = scan(repo, [f for f in (out or "").splitlines() if f], set(a.allow or []))
        if bad:
            print("Blocked, these would be pushed:")
            for b in bad:
                print(f"  - {b}")
            fail("remove them from the history, or repeat with --allow <path> if the user confirms", 2)
    changes.append(f"git push -u origin {branch} → {origin}")
    if not plan(changes, a.yes):
        return
    if not has_commits:
        git(repo, "add", "-A", check=True)
        git(repo, "commit", "-m", a.message, check=True)
    r = subprocess.run(["git", "-C", str(repo), "push", "-u", "origin", branch], capture_output=True, text=True,
                       errors="replace", env=git_auth_env())
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip()
        hint = " (token without write:repository:bitbucket, or expired)" if re.search(r"40[13]|denied|auth", msg, re.I) else ""
        fail(f"push failed{hint}: {msg[-600:]}")
    print(f"OK: pushed {branch} to {origin}")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Create or reuse a private Bitbucket repository for a local folder")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("auth"); s.add_argument("--here", action="store_true", help=argparse.SUPPRESS)
    sub.add_parser("check")
    s = sub.add_parser("projects"); s.add_argument("--workspace"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("status"); s.add_argument("path")
    s = sub.add_parser("create"); s.add_argument("path")
    s.add_argument("--slug"); s.add_argument("--workspace"); s.add_argument("--project")
    s.add_argument("--new-project"); s.add_argument("--project-name"); s.add_argument("--public", action="store_true")
    s.add_argument("--description"); s.add_argument("--branch"); s.add_argument("--no-gitignore", action="store_true")
    s.add_argument("--ignore", nargs="*", help="extra .gitignore patterns of this project")
    s.add_argument("--yes", action="store_true")
    s = sub.add_parser("push"); s.add_argument("path"); s.add_argument("--message", "-m")
    s.add_argument("--allow", nargs="*"); s.add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    {"auth": cmd_auth, "check": cmd_check, "projects": cmd_projects, "status": cmd_status, "create": cmd_create, "push": cmd_push}[a.cmd](a)


if __name__ == "__main__":
    main()
