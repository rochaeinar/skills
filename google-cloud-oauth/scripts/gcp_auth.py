"""Google Auth Platform of the app's project: branding + audience (Get started wizard), publish, data access.

Screens (Spanish UI, stable form-control names; see references/hallazgos.md):
- /auth/overview: a "Comenzar/Get started" link while nothing is configured.
- /auth/overview/create: step 1 displayName + userSupportEmail (cfc-select: click with force, the label covers it);
  step 2 radio value=external; step 3 chip input `emails` (type + Enter); step 4 termsAgreement checkbox = Google API
  Services User Data Policy -> THE USER ticks it (agreements are never accepted by the script), then Continuar + Crear.
- /auth/audience: "Publicar app/Publish app" -> confirm (production; drive.file is non-sensitive: no verification).
- /auth/scopes: "Agregar o quitar permisos" -> manual scope textarea -> drive.file -> Actualizar -> Guardar.
"""
import re
import time

from gcp import BINDINGS, CONSOLE, DRIVE_FILE_SCOPE, EMAIL, WAIT_USER_MIN, digest, fail, ok, read_json, save_gc

NEXT = r"^\s*(Siguiente|Next)\s*$"


def _btn(page, pattern):
    return page.locator("button:visible", has_text=re.compile(pattern)).first


def configured(b, project):
    b.go(f"{CONSOLE}/auth/overview?project={project}", settle=6000)
    return not b.page.locator("a:visible", has_text=re.compile(r"^\s*(Comenzar|Get started)\s*$")).count()


def _wait_user_agreement(page):
    print(f"WAITING FOR THE USER (up to {WAIT_USER_MIN} min): tick 'I agree to the Google API Services: User Data Policy',"
          " then Continuar/Continue and Crear/Create in the browser.")
    deadline = time.time() + WAIT_USER_MIN * 60
    while time.time() < deadline:
        page.wait_for_timeout(5000)
        if "/auth/overview/create" not in page.url:
            return
    fail("the agreement was not accepted in time: run setup --only auth again when it is")


def wizard(b, cfg, project, dry):
    if configured(b, project):
        return ok("Auth Platform branding and audience configured")
    print(f"configure branding '{cfg['name']}', external audience, contact = the bound account")
    if dry:
        return
    page = b.page
    page.locator("a:visible", has_text=re.compile(r"^\s*(Comenzar|Get started)\s*$")).first.click()
    page.wait_for_timeout(5000)
    page.locator('input[formcontrolname="displayName"]').fill(cfg["name"])
    page.locator('[formcontrolname="userSupportEmail"]').click(force=True)
    page.wait_for_timeout(1500)
    bound = read_json(BINDINGS, {})[cfg["profiles"]["play"]]["account_sha256"]
    option = next((o for o in page.locator("[role=option]:visible").all()
                   if any(digest(e) == bound for e in EMAIL.findall(o.inner_text()))), None)
    if option is None:
        fail("the bound account is not in the support e-mail list: wrong account?")
    email = EMAIL.findall(option.inner_text())[0]
    option.click()
    page.wait_for_timeout(800)
    _btn(page, NEXT).click()
    page.wait_for_timeout(2500)
    page.locator("input[type=radio][value=external]").check(force=True)
    _btn(page, NEXT).click()
    page.wait_for_timeout(2500)
    chip = page.locator('mat-chip-grid[formcontrolname="emails"] input')
    chip.fill(email)
    chip.press("Enter")
    page.wait_for_timeout(800)
    _btn(page, NEXT).click()
    page.wait_for_timeout(2500)
    b.evidence("auth-wizard-agreement")
    _wait_user_agreement(page)
    page.wait_for_timeout(4000)
    if not configured(b, project):
        fail("Auth Platform still not configured")
    ok("Auth Platform branding and audience configured")


def site_urls(cfg):
    """Home, privacy and terms of the app's site (stage `web`, app-website). None until the site is live."""
    domain = (cfg.get("web") or {}).get("domain")
    if not domain:
        return None
    base = f"https://{domain}"
    urls = {"home": f"{base}/", "privacy": f"{base}/privacy/", "terms": f"{base}/terms/"}
    return urls if all(url_answers(u) for u in urls.values()) else None


# Cloudflare answers 403 to Python's default User-Agent (learned 2026-12-09 with interviewprep.era-soft.app,
# which answered 200 to a browser): the check sends a browser-like one.
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) google-cloud-oauth-check"


def url_answers(url, opener=None):
    import urllib.request
    request = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
    try:
        with (opener or urllib.request.urlopen)(request, timeout=15) as r:
            return r.status == 200
    except Exception:
        return False




def needs_authorized_domain(input_values, zone):
    """True unless one input already holds exactly the zone. Looking for the zone in the page text was
    wrong (2026-12-09): the home, privacy and terms URLs contain it, and so does Google's own warning
    "Falta el dominio era-soft.app", so the domain was never added and Save stayed disabled."""
    return not any((v or "").strip().lower() == zone.lower() for v in input_values)


def branding_links(b, project, cfg, urls, dry):
    """Branding: home page, privacy, terms and the authorized domain (all required to publish)."""
    b.go(f"{CONSOLE}/auth/branding?project={project}", settle=7000)
    page = b.page
    fields = {r"(P[aá]gina principal de la aplicaci[oó]n|Application home page)": urls["home"],
              r"(Pol[ií]tica de Privacidad|privacy policy)": urls["privacy"],
              r"(Condiciones del Servicio|terms of service)": urls["terms"]}
    zone = (cfg.get("web") or {}).get("zone") or ".".join(cfg["web"]["domain"].split(".")[-2:])
    print(f"branding links on {urls['home']} + authorized domain {zone}")
    if dry:
        return
    for label, value in fields.items():
        page.get_by_label(re.compile(label, re.I)).first.fill(value)
    values = [i.input_value() for i in page.locator("input:visible").all()]
    if needs_authorized_domain(values, zone):
        _btn(page, r"(Agregar un dominio|Add domain)").click()
        page.wait_for_timeout(1000)
        # The new row is formcontrolname="domain" (placeholder example.com); "the last visible input" was the
        # console's search box (2026-12-09).
        page.locator('input[formcontrolname="domain"]:visible').last.fill(zone)
    save = _btn(page, r"^\s*(Guardar|Save)\s*$")
    page.wait_for_timeout(1000)
    if save.get_attribute("aria-disabled") == "true":
        # Nothing changed (already saved) or a field is still missing: Google's warning tells which.
        if re.search(r"(Falta el dominio|Missing domain)", b.text()):
            raise SystemExit("Branding: Google still says the authorized domain is missing; see references/hallazgos.md")
        return ok("branding links already saved")
    save.click()
    page.wait_for_timeout(5000)
    b.evidence("auth-branding-links")


def publish(b, project, cfg, dry):
    b.go(f"{CONSOLE}/auth/audience?project={project}", settle=6000)
    if re.search(r"(En producci[oó]n|In production)", b.text()):
        return ok("publishing status: in production")
    urls = site_urls(cfg)
    if not urls:
        print("SKIP publish: Google requires home, privacy and terms URLs of the app's site (stage `web`). The app stays in"
              " 'Testing' (only test users can sign in): run `setup --only publish` after app-website publishes the site.")
        return
    branding_links(b, project, cfg, urls, dry)
    print("publish the app (production; drive.file is a non-sensitive scope)")
    if dry:
        return
    b.go(f"{CONSOLE}/auth/audience?project={project}", settle=6000)
    _btn(b.page, r"^\s*(Publicar app|Publicar aplicaci[oó]n|Publish app)\s*$").click()
    b.page.wait_for_timeout(2000)
    b.evidence("auth-publish-confirm")
    _btn(b.page, r"^\s*(Confirmar|Confirm)\s*$").click()
    b.page.wait_for_timeout(5000)
    b.go(f"{CONSOLE}/auth/audience?project={project}", settle=6000)
    if not re.search(r"(En producci[oó]n|In production)", b.text()):
        fail("the app is not in production after publishing: snapshot and check")
    ok("publishing status: in production")


def scopes(b, project, dry):
    b.go(f"{CONSOLE}/auth/scopes?project={project}", settle=6000)
    if "drive.file" in b.text():
        return ok("data access: drive.file declared")
    print("declare the drive.file scope in Data access")
    if dry:
        return
    page = b.page
    _btn(page, r"(Agregar o quitar permisos|Add or remove scopes)").click()
    page.wait_for_timeout(3000)
    b.evidence("auth-scopes-panel")
    page.locator("textarea:visible").last.fill(DRIVE_FILE_SCOPE)
    _btn(page, r"^\s*(Agregar a la tabla|Add to table)\s*$").click()
    page.wait_for_timeout(2000)
    _btn(page, r"^\s*(Actualizar|Update)\s*$").click()
    page.wait_for_timeout(2500)
    _btn(page, r"^\s*(Guardar|Save)\s*$").click()
    page.wait_for_timeout(4000)
    b.go(f"{CONSOLE}/auth/scopes?project={project}", settle=6000)
    if "drive.file" not in b.text():
        fail("drive.file not in Data access after saving: snapshot and check")
    ok("data access: drive.file declared")


def run(b, folder, cfg, only, dry):
    project = cfg["google_cloud"]["project_id"]
    if "auth" in only:
        wizard(b, cfg, project, dry)
        if not dry:
            save_gc(folder, auth_platform="testing")
    if "publish" in only:
        publish(b, project, cfg, dry)
        b.go(f"{CONSOLE}/auth/audience?project={project}", settle=5000)
        if not dry and re.search(r"(En producci[oó]n|In production)", b.text()):
            save_gc(folder, auth_platform="production")
    if "scopes" in only and not dry:
        scopes(b, project, dry)
        save_gc(folder, scopes=[DRIVE_FILE_SCOPE])
