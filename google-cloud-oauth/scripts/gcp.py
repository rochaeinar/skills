"""Google Cloud setup of an Android app that signs in with Google (Drive), driven in the dedicated browser.

    py gcp.py whoami  --profile erasoft                 the CRITICAL account check (3 controls), nothing else
    py gcp.py bind    --profile erasoft                 first time on a PC: record the account (after controls 2-3 pass)
    py gcp.py status  --app D:/Documents/Apps/<App>     what app.json says and what is left
    py gcp.py setup   --app D:/Documents/Apps/<App> [--only project,drive,auth,scopes,client,publish] [--dry-run]
    py gcp.py snapshot --profile erasoft --name x       screenshot + form fields of the current page (to repair a step)

The browser is play-launch's dedicated one (`console.py open --profile <p>`, CDP port from its accounts.json): the
sign-in is always by hand. Every command that changes something runs `whoami` first and stops if any control fails.
Every step is idempotent: it reads the current state and only does what is missing. What was learned about each
screen lives in references/hallazgos.md (update it when a screen changes).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
HOME = Path.home() / ".claude" / "skills"
PLAY_LAUNCH_ACCOUNTS = HOME / "play-launch" / "accounts.json"
PLAY_CONSOLE_SCRIPTS = HOME / "play-console" / "scripts"
LOCAL = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "google-cloud-oauth"
BINDINGS = LOCAL / "accounts.json"          # per PC, never in the skills backup: profile -> account hash, org
EVIDENCE = LOCAL / "evidence"
CONSOLE = "https://console.cloud.google.com"
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
DRIVE_API = "drive.googleapis.com"
DRIVE_FILE_SCOPE = "https://www.googleapis.com/auth/drive.file"
WAIT_USER_MIN = 15


# --- small helpers -------------------------------------------------------------------------------

def fail(msg):
    print(f"FAIL: {msg}")
    sys.exit(1)


def ok(msg):
    print(f"OK: {msg}")


def read_json(path, default=None):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def write_json(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def mask(email):
    name, _, domain = email.partition("@")
    return f"{name[:2]}****{name[-2:]}@{domain}" if len(name) > 4 else f"****@{domain}"


def digest(email):
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


def cdp_port(profile):
    acc = read_json(PLAY_LAUNCH_ACCOUNTS, {})
    port = (acc.get(profile) or {}).get("port")
    if not port:
        fail(f"profile '{profile}' has no dedicated browser: py {HOME / 'play-launch/scripts/console.py'} open --profile {profile}")
    return port


def play_service_project(profile):
    """Project of the Play service account of this profile (Credential Manager), the independent reference."""
    sys.path.insert(0, str(PLAY_CONSOLE_SCRIPTS))
    try:
        import play  # noqa: E402
        key = play.load_key(profile)
    except Exception as e:  # no key stored on this PC
        fail(f"no Play service account for profile '{profile}' on this PC ({e.__class__.__name__}); see play-console/SETUP.md")
    data = json.loads(key) if isinstance(key, str) else key
    domain = data.get("client_email", "").split("@")[-1]
    return data.get("project_id") or domain.split(".")[0]


# --- browser -------------------------------------------------------------------------------------

class Browser:
    """Attaches over CDP to the dedicated browser (never launches one, never headless)."""

    def __init__(self, profile):
        from playwright.sync_api import sync_playwright
        self.profile = profile
        self._pw = sync_playwright().start()
        try:
            self.browser = self._pw.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port(profile)}")
        except Exception:
            self._pw.stop()
            fail(f"the dedicated browser is not running: py {HOME / 'play-launch/scripts/console.py'} open --profile {profile}")
        ctx = self.browser.contexts[0]
        self.page = ctx.pages[0] if ctx.pages else ctx.new_page()

    def go(self, url, settle=6000):
        self.page.goto(url, wait_until="domcontentloaded")
        self.page.wait_for_timeout(settle)
        return self.page

    def text(self):
        return self.page.inner_text("body")

    def evidence(self, name):
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        path = EVIDENCE / f"{dt.datetime.now():%Y%m%d-%H%M%S}-{name}.png"
        try:
            self.page.screenshot(path=str(path), full_page=True, timeout=60000)
        except Exception as error:  # evidence only: a slow console screenshot never stops a step (2026-12-09)
            print(f"  (no evidence screenshot {name}: {type(error).__name__})")
            return None
        return path

    def fields(self):
        return self.page.evaluate("""() => [...document.querySelectorAll('input,textarea,button,[role=combobox],[role=checkbox],[role=radio],mat-checkbox,cfc-select')]
            .filter(e => e.offsetParent !== null)
            .map(e => ({tag: e.tagName, fc: e.getAttribute('formcontrolname') || '', id: e.id || '',
                        label: e.getAttribute('aria-label') || '', text: (e.innerText || e.value || e.placeholder || '').trim().slice(0, 60)}))""")

    def close(self):
        self._pw.stop()


# --- the critical check --------------------------------------------------------------------------

def account_email(b):
    b.go(f"{CONSOLE}/welcome", settle=3000)
    try:  # the avatar is rendered late; wait for it instead of a fixed pause
        b.page.wait_for_selector('[aria-label*="@"]', timeout=20000)
    except Exception:
        pass
    for el in b.page.locator('[aria-label*="@"]').all()[:5]:
        found = EMAIL.findall(el.get_attribute("aria-label") or "")
        if found:
            return found[0]
    fail("no Google account in the page: sign in BY HAND in the dedicated browser")


def can_see_project(b, project_id):
    b.go(f"{CONSOLE}/home/dashboard?project={project_id}", settle=7000)
    body = b.text()
    denied = re.search(r"(permission|permiso|don't have|no tienes|no tiene|not found|no se encontr)", body, re.I)
    return project_id in b.page.url and not denied and project_id in body


def org_of_project(b, project_id):
    b.go(f"{CONSOLE}/welcome?project={project_id}", settle=5000)
    m = re.search(r"(?:Est[aá]s trabajando en|You're working in)\s*\n?\s*([a-z0-9-]+)\s", b.text())
    return m.group(1) if m else None


def whoami(b, profile, for_bind=False):
    """The three controls. Returns the account email; stops on any failure."""
    email = account_email(b)
    sa_project = play_service_project(profile)
    if not can_see_project(b, sa_project):
        b.evidence("whoami-fail")
        fail(f"control 2: this account ({mask(email)}) cannot see the Play service-account project of '{profile}' -> wrong account")
    org = org_of_project(b, sa_project)
    bound = (read_json(BINDINGS, {}) or {}).get(profile)
    if for_bind:
        return email, org
    if not bound:
        fail(f"profile '{profile}' is not bound on this PC: run `gcp.py bind --profile {profile}` after the user confirms {mask(email)}")
    if digest(email) != bound["account_sha256"]:
        b.evidence("whoami-fail")
        fail(f"control 1: signed in as {mask(email)}, expected {bound['account_masked']} -> wrong account, nothing done")
    if bound.get("org") and org != bound["org"]:
        fail(f"control 3: organization '{org}', expected '{bound['org']}' -> stop")
    ok(f"account {mask(email)} · Play service project visible · organization {org}")
    return email


# --- app ------------------------------------------------------------------------------------------

def app_cfg(folder):
    cfg = read_json(Path(folder) / "app.json") or fail(f"no app.json in {folder}")
    sha1 = (cfg.get("signing") or {}).get("sha1") or fail("app.json has no signing.sha1 (app-init)")
    return cfg, sha1


def save_gc(folder, **values):
    path = Path(folder) / "app.json"
    cfg = read_json(path)
    gc = cfg.setdefault("google_cloud", {})
    gc.update({k: v for k, v in values.items() if v is not None})
    gc["updated"] = dt.date.today().isoformat()
    write_json(path, cfg)


# --- steps (idempotent) ---------------------------------------------------------------------------

def step_project(b, folder, cfg, dry):
    gc = cfg.get("google_cloud", {})
    if gc.get("project_id") and can_see_project(b, gc["project_id"]):
        return ok(f"project {gc['project_id']} exists")
    bound = read_json(BINDINGS, {}).get(cfg["profiles"]["play"], {})
    wanted = f"{cfg['slug']}-android"
    print(f"create project '{cfg['name']}' ({wanted}) in organization {bound.get('org_id', '?')}")
    if dry:
        return
    b.go(f"{CONSOLE}/projectcreate?organizationId={bound.get('org_id', '')}", settle=6000)
    name = b.page.locator("#p6ntest-name-input")
    name.fill(cfg["name"])
    b.page.locator("#p6ntest-show-edit-proj-id").click()
    b.page.wait_for_timeout(1000)
    pid_input = b.page.locator('#p6ntest-id-input').first
    pid_input.fill(wanted)
    b.page.wait_for_timeout(2500)
    if re.search(r"(already|ya est[aá]|en uso|in use|taken)", b.text(), re.I):
        wanted = f"{wanted}-{int(time.time()) % 100000}"
        pid_input.fill(wanted)
        b.page.wait_for_timeout(2500)
    b.evidence("project-form")
    b.page.get_by_role("button", name=re.compile(r"^(Crear|Create)$")).click()
    for _ in range(40):
        b.page.wait_for_timeout(3000)
        if can_see_project(b, wanted):
            save_gc(folder, project_id=wanted, project_name=cfg["name"])
            return ok(f"project {wanted} created")
    fail(f"project {wanted} did not appear: check the notifications in the browser")


def api_enabled(b, project, api):
    b.go(f"{CONSOLE}/apis/api/{api}/metrics?project={project}", settle=7000)
    return "/apis/api/" in b.page.url and not re.search(r"(Habilitar|Enable)\s*$", b.text(), re.M)


def step_drive(b, folder, cfg, dry):
    project = cfg["google_cloud"]["project_id"]
    if api_enabled(b, project, DRIVE_API):
        save_gc(folder, drive_api=True)
        return ok("Google Drive API enabled")
    print("enable Google Drive API")
    if dry:
        return
    b.go(f"{CONSOLE}/apis/library/{DRIVE_API}?project={project}", settle=7000)
    b.page.locator('button[aria-label="habilitar esta API" i]:visible, button[aria-label="enable this API" i]:visible').first.click()
    for _ in range(30):
        b.page.wait_for_timeout(3000)
        if "/apis/api/" in b.page.url:
            save_gc(folder, drive_api=True)
            return ok("Google Drive API enabled")
    fail("Drive API did not enable: snapshot and check")


def clients(b, project):
    b.go(f"{CONSOLE}/auth/clients?project={project}", settle=7000)
    return b.text()


def step_client(b, folder, cfg, sha1, dry):
    project = cfg["google_cloud"]["project_id"]
    package = cfg["package"]
    existing = cfg.get("google_cloud", {}).get("android_clients", {})
    if sha1 in existing:
        return ok(f"Android client for {package} + SHA-1 already recorded")
    name = f"{cfg['name']} Android ({sha1[:5]})"
    print(f"create Android OAuth client '{name}' for {package}, SHA-1 {sha1[:8]}…")
    if dry:
        return
    b.go(f"{CONSOLE}/auth/clients/create?project={project}", settle=6000)
    b.page.locator('[formcontrolname="typeControl"]').first.click(timeout=60000)
    b.page.wait_for_timeout(1200)
    b.page.locator("[role=option]", has_text="Android").first.click()
    b.page.wait_for_timeout(1500)
    b.page.locator('input[formcontrolname="displayName"]').fill(name)
    b.page.locator('input[formcontrolname="androidPackageName"]').fill(package)
    b.page.locator('input[formcontrolname="fingerprint"]').fill(sha1)
    b.evidence("client-form")
    b.page.locator('button[type="submit"]').first.click()
    b.page.wait_for_timeout(6000)
    client_id = None
    for _ in range(10):
        found = re.findall(r"[0-9]+-[a-z0-9]+\.apps\.googleusercontent\.com", b.page.content())
        if found:
            client_id = found[0]
            break
        b.page.wait_for_timeout(2000)
    b.evidence("client-created")
    if not client_id:
        fail("created? no client id on the page: snapshot and check the Clients list")
    existing[sha1] = {"client_id": client_id, "package": package, "name": name}
    save_gc(folder, android_clients=existing)
    ok(f"Android client created: {client_id[:12]}…")


# --- commands -------------------------------------------------------------------------------------

def cmd_whoami(a):
    b = Browser(a.profile)
    try:
        whoami(b, a.profile)
    finally:
        b.close()


def cmd_bind(a):
    b = Browser(a.profile)
    try:
        email, org = whoami(b, a.profile, for_bind=True)
        org_id = None
        b.go(f"{CONSOLE}/cloud-resource-manager", settle=6000)
        m = re.search(re.escape(org or "~") + r"\s+(\d{6,})", b.text()) if org else None
        org_id = m.group(1) if m else None
    finally:
        b.close()
    if not a.yes:
        print(f"The browser is signed in as {mask(email)} (organization {org}).")
        print("Controls 2-3 passed. If the user confirms this is the right account, run again with --yes.")
        return
    data = read_json(BINDINGS, {}) or {}
    data[a.profile] = {"account_sha256": digest(email), "account_masked": mask(email), "org": org, "org_id": org_id,
                       "bound": dt.date.today().isoformat()}
    write_json(BINDINGS, data)
    ok(f"profile '{a.profile}' bound to {mask(email)} · organization {org} ({org_id})")


def cmd_status(a):
    cfg, sha1 = app_cfg(a.app)
    gc = cfg.get("google_cloud", {})
    print(json.dumps({"package": cfg["package"], "sha1": sha1[:8] + "…", "profile": cfg["profiles"]["play"], **gc}, indent=2, ensure_ascii=False))
    left = [s for s, done in [("project", gc.get("project_id")), ("drive", gc.get("drive_api")), ("auth", gc.get("auth_platform")),
                               ("scopes", gc.get("scopes")), ("client", sha1 in gc.get("android_clients", {})),
                               ("publish (after the web stage)", gc.get("auth_platform") == "production")] if not done]
    print("left:", ", ".join(left) or "nothing")


def cmd_setup(a):
    cfg, sha1 = app_cfg(a.app)
    profile = cfg["profiles"]["play"]
    only = set(a.only.split(",")) if a.only else {"project", "drive", "auth", "scopes", "client", "publish"}
    b = Browser(profile)
    try:
        whoami(b, profile)
        if "project" in only:
            step_project(b, a.app, cfg, a.dry_run)
            cfg, sha1 = app_cfg(a.app)
        if not cfg.get("google_cloud", {}).get("project_id"):
            return print("(dry run) next steps need the project")
        if "drive" in only:
            step_drive(b, a.app, cfg, a.dry_run)
        if only & {"auth", "scopes", "publish"}:
            import gcp_auth  # noqa: E402  (Google Auth Platform: branding, audience, data access)
            gcp_auth.run(b, a.app, cfg, only, a.dry_run)
            cfg, sha1 = app_cfg(a.app)
        if "client" in only:
            step_client(b, a.app, cfg, sha1, a.dry_run)
    finally:
        b.close()


def cmd_snapshot(a):
    b = Browser(a.profile)
    try:
        path = b.evidence(a.name)
        print(b.page.url)
        for f in b.fields():
            print(f)
        print("screenshot:", path)
    finally:
        b.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("whoami"); p.add_argument("--profile", required=True); p.set_defaults(fn=cmd_whoami)
    p = sub.add_parser("bind"); p.add_argument("--profile", required=True); p.add_argument("--yes", action="store_true"); p.set_defaults(fn=cmd_bind)
    p = sub.add_parser("status"); p.add_argument("--app", required=True); p.set_defaults(fn=cmd_status)
    p = sub.add_parser("setup"); p.add_argument("--app", required=True); p.add_argument("--only"); p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_setup)
    p = sub.add_parser("snapshot"); p.add_argument("--profile", required=True); p.add_argument("--name", default="snapshot"); p.set_defaults(fn=cmd_snapshot)
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    a.fn(a)


if __name__ == "__main__":
    main()
