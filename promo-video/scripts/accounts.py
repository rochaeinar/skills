"""Paid AI accounts of the promo video: is each key valid, what plan, how much is left.

    py accounts.py [--budget 20] [--json]

ElevenLabs (voice, music, effects): GET /v1/user/subscription -> tier, status, characters used / limit, next reset.
fal.ai (AI scenes of the hook): GET rest.alpha.fal.ai/billing/user_balance -> USD left (the newer
api.fal.ai/v1/account/billing answers 403 for normal keys; the pricing API proves the key works).

Exit code 0 when both can be used; 2 when at least one cannot (no key, invalid, inactive, no balance), so the
skill asks the user how to go on before spending anything (SKILL.md, step 2).
"""
import argparse
import datetime as dt
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

ELEVEN_SUB = "https://api.elevenlabs.io/v1/user/subscription"
FAL_BALANCE = "https://rest.alpha.fal.ai/billing/user_balance"
FAL_PRICING = "https://api.fal.ai/v1/models/pricing?endpoint_id=fal-ai%2Fveo3.1%2Ffast"
# A 2-language promo (2 formats, 1 hook each): ~4 AI hook scenes (draft + final) and ~2 500 characters of voice.
TYPICAL_FAL_USD = 2.0
TYPICAL_CHARS = 2500


def get(url, headers):
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read() or b"null"
            return r.status, json.loads(body)
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200].decode("utf-8", "replace")
    except Exception as e:  # network
        return None, str(e)


def key(target, env):
    try:
        return common.credential(target, env)
    except SystemExit:
        return None


def elevenlabs():
    k = key("PromoVideo-ElevenLabs", "ELEVENLABS_API_KEY")
    if not k:
        return {"usable": False, "reason": "no key (credential PromoVideo-ElevenLabs)"}
    status, body = get(ELEVEN_SUB, {"xi-api-key": k})
    if status != 200 or not isinstance(body, dict):
        return {"usable": False, "reason": f"key rejected ({status}): needs the 'user read' permission or a new key"}
    left = (body.get("character_limit") or 0) - (body.get("character_count") or 0)
    reset = body.get("next_character_count_reset_unix")
    info = {"tier": body.get("tier"), "status": body.get("status"), "characters_left": left,
            "characters_limit": body.get("character_limit"),
            "reset": dt.datetime.fromtimestamp(reset).date().isoformat() if reset else None}
    usable = body.get("status") in ("active", "trialing") and left >= TYPICAL_CHARS
    reason = None if usable else ("subscription " + str(body.get("status")) if body.get("status") not in ("active", "trialing")
                                  else f"only {left} characters left (a 2-language promo needs ~{TYPICAL_CHARS})")
    return {"usable": usable, "reason": reason, **info}


def fal():
    k = key("PromoVideo-Fal", "FAL_KEY")
    if not k:
        return {"usable": False, "reason": "no key (credential PromoVideo-Fal)"}
    status, _ = get(FAL_PRICING, {"Authorization": "Key " + k})
    if status != 200:
        return {"usable": False, "reason": f"key rejected ({status})"}
    status, balance = get(FAL_BALANCE, {"Authorization": "Key " + k})
    usd = float(balance) if status == 200 and isinstance(balance, (int, float)) else None
    usable = usd is None or usd >= TYPICAL_FAL_USD
    reason = None if usable else f"balance ${usd:.2f} (an AI hook in 2 languages needs ~${TYPICAL_FAL_USD:.0f})"
    return {"usable": usable, "reason": reason, "balance_usd": usd}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--budget", type=float, default=20.0, help="USD the user approved for this video")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    report = {"elevenlabs": elevenlabs(), "fal": fal(), "budget_usd": a.budget}
    bal = report["fal"].get("balance_usd")
    report["spend_cap_usd"] = min(a.budget, bal) if bal is not None else a.budget
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for name in ("elevenlabs", "fal"):
            r = report[name]
            mark = "OK " if r["usable"] else "NO "
            extra = {k: v for k, v in r.items() if k not in ("usable", "reason") and v is not None}
            print(f"{mark}{name}: {extra}" + (f"  -> {r['reason']}" if r.get("reason") else ""))
        print(f"spend cap: ${report['spend_cap_usd']:.2f} (budget ${a.budget:.2f}, fal balance {bal if bal is not None else '?'})")
    sys.exit(0 if all(report[n]["usable"] for n in ("elevenlabs", "fal")) else 2)


if __name__ == "__main__":
    main()
