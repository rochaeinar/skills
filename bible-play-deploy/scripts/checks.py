"""Pure decisions of bible-play-deploy (no network, no files): unit-tested in ../tests.

The question "is the new version in production?" must never be answered from the track's status: a track says
"completed" the moment the release is sent, while Google is still reviewing it (the mistake of 26.11.19). The only
evidence accepted is Google's review state of that exact versionCode AND the public store page offering that exact
versionName, both seen twice in a row.
"""
import re

# Review states, as play-console's release_states() names them (applications.tracks.releases.list).
PUBLISHED = "published"
IN_REVIEW = "in-review"
APPROVED_NOT_PUBLISHED = "approved-not-published"
NOT_APPROVED = "not-approved"
DRAFT = "draft"
NOT_SENT = "not-sent-for-review"

# Verdicts of one check.
CANDIDATE = "candidate"        # every signal says live: confirm once more before acting
WAITING = "waiting"            # normal: still in review, or approved and the store not updated yet
ATTENTION = "attention"        # cannot progress without the user (managed publishing, changes not sent for review)
REJECTED = "rejected"          # Google did not approve it, or the release is no longer in production
ANOMALY = "anomaly"            # something else is in production (a newer versionCode): a human must look
UNKNOWN = "unknown"            # a signal could not be read (network, API, page format): never conclusive

# The store page carries the version as data: ..."141":[[["26.11.19"]],[[[36]],[[[24,"7.0"]]]]]...
_STORE_VERSION = re.compile(r'"141":\[\[\["([^"\\]{1,40})"\]\]')
_VERSION_SHAPE = re.compile(r"^[0-9][0-9A-Za-z._-]*$")


def store_version(html):
    """The versionName the public store page offers, or None if it cannot be read with certainty (no match, several
    different values, or a non-version such as "Varies with device")."""
    if not html:
        return None
    found = set(_STORE_VERSION.findall(html))
    if len(found) != 1:
        return None
    value = found.pop()
    return value if _VERSION_SHAPE.match(value) else None


def review_state(releases, version_code):
    """From release_states() rows of the production track: (state of the release holding version_code or None,
    highest versionCode in any production release)."""
    state, highest = None, 0
    for r in releases or []:
        codes = [int(c) for c in r.get("versionCodes") or []]
        highest = max([highest, *codes])
        if version_code in codes:
            state = r.get("state")
    return state, highest


def verdict(api_ok, state, highest_code, version_code, store_versions, version_name):
    """One check. store_versions: the version read from each store page (None = unreadable). Returns (verdict, why)."""
    if not api_ok:
        return UNKNOWN, "no se pudo leer el estado de revisión en la API de Play"
    if highest_code > version_code:
        return ANOMALY, f"producción tiene un versionCode {highest_code} mayor que {version_code}"
    if state is None:
        return REJECTED, f"el versionCode {version_code} ya no está en producción (¿detenido o reemplazado?)"
    if state == NOT_APPROVED:
        return REJECTED, "Google no aprobó la versión"
    if state in (APPROVED_NOT_PUBLISHED, NOT_SENT, DRAFT):
        hint = {APPROVED_NOT_PUBLISHED: "aprobada pero sin publicar: Play Console → Resumen de la publicación → Publicar",
                NOT_SENT: "los cambios no se enviaron a revisión: Play Console → Enviar a revisión",
                DRAFT: "la versión quedó como borrador"}[state]
        return ATTENTION, hint
    if state != PUBLISHED:
        return WAITING, f"en revisión ({state})"
    if not store_versions or any(v is None for v in store_versions):
        return UNKNOWN, f"Google la publicó, pero no se pudo leer la versión de la ficha pública ({store_versions})"
    behind = [v for v in store_versions if v != version_name]
    if behind:
        return WAITING, f"Google la publicó; la ficha pública aún ofrece {', '.join(sorted(set(behind)))}"
    return CANDIDATE, f"Google la publicó y la ficha pública ofrece {version_name}"


class Tracker:
    """Turns single checks into decisions. Live = two candidate checks in a row (the confirmation runs ~1 min after the
    first: maintenance should end soon). Rejected/anomaly = the same bad verdict twice in a row, the second one a full
    interval later ("recheck"), so a lagging or odd API answer never stops the watch. Anything else resets the streaks."""

    def __init__(self, state=None):
        state = state or {}
        self.candidate_streak = state.get("candidate_streak", 0)
        self.bad_streak = state.get("bad_streak", 0)
        self.bad_kind = state.get("bad_kind")

    def to_dict(self):
        return {"candidate_streak": self.candidate_streak, "bad_streak": self.bad_streak, "bad_kind": self.bad_kind}

    def feed(self, kind):
        """Returns "live", "confirm" (check again in a minute), "recheck" (bad once: check again after the interval),
        "stop-rejected", "stop-anomaly", "attention" or "wait"."""
        if kind == CANDIDATE:
            self.bad_streak, self.bad_kind = 0, None
            self.candidate_streak += 1
            return "live" if self.candidate_streak >= 2 else "confirm"
        self.candidate_streak = 0
        if kind in (REJECTED, ANOMALY):
            self.bad_streak = self.bad_streak + 1 if self.bad_kind == kind else 1
            self.bad_kind = kind
            if self.bad_streak >= 2:
                return "stop-rejected" if kind == REJECTED else "stop-anomaly"
            return "recheck"
        self.bad_streak, self.bad_kind = 0, None
        return "attention" if kind == ATTENTION else "wait"


def set_flag(text, key, value):
    """Sets a JSON boolean ("key": true|false) in place, keeping every other byte. Exactly one occurrence required."""
    pattern = re.compile(r'("' + re.escape(key) + r'"\s*:\s*)(true|false)')
    matches = pattern.findall(text)
    if len(matches) != 1:
        raise ValueError(f'"{key}": expected exactly one boolean, found {len(matches)}')
    return pattern.sub(lambda m: m.group(1) + ("true" if value else "false"), text, count=1)


def get_flag(text, key):
    """The JSON boolean "key" of a text, or None if it is not there exactly once."""
    matches = re.findall(r'"' + re.escape(key) + r'"\s*:\s*(true|false)', text or "")
    return matches[0] == "true" if len(matches) == 1 else None


def cafecito_end(always_on_at_start, keep_always_on):
    """What "No suspender nunca" must be when the deploy ends. Started in normal mode -> back to normal, no question
    asked. Started in "Siempre" -> what the user chose at the start (keep_always_on: True/False; None = not asked)."""
    if not always_on_at_start:
        return False
    if keep_always_on is None:
        raise ValueError("Cafecito was already in 'No suspender nunca': ask the user what to leave at the end")
    return bool(keep_always_on)
