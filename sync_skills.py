"""Keep ~/.claude/skills in step with this backup repo (D:/Projects/skills).

    python sync_skills.py            # check only: what differs, what is missing, what is left over
    python sync_skills.py --apply    # copy repo -> ~/.claude/skills (and rename old installed folders)
    python sync_skills.py --pull     # copy installed files that are NEWER than the repo's -> repo (then commit)

--apply never overwrites an installed file that is newer than the repo's copy (someone edited the installed
skill): it is listed as NEWER INSTALLED; bring it back with --pull, or force with --apply --force.

Per-PC files (apps.json, config.json, accounts.json, last-tick.json, node_modules, caches) are never
copied or overwritten: they live only in the installed copy. A skill renamed in the repo (RENAMES) has its
installed folder renamed first, so its per-PC files and node_modules move with it.
"""
import filecmp
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
DEST = Path.home() / ".claude" / "skills"
RENAMES = {  # old installed name -> new name (2026-12-09)
    "orchestrate": "app-orchestrate", "feature-architect": "app-architect", "app-screen-design": "app-design",
    "app-design-implementation": "app-build", "android-release": "app-release", "cloudflare-site": "app-website",
    "app-promo-video": "promo-video", "ad-creator": "promo-ad", "play-image-text": "play-screenshots",
}
SKIP_DIRS = {"node_modules", "__pycache__", ".venv", ".git", "work", "cache"}
PER_PC = {"apps.json", "config.json", "accounts.json", "last-tick.json"}
NOT_SKILLS = {"synced", ".trash"}


def files(root):
    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if p.is_file() and not (set(rel.parts) & SKIP_DIRS) and p.suffix != ".pyc":
            yield rel


def per_pc(skill, rel):
    return rel.name in PER_PC and not (skill == "play-launch" and rel.parts[0] in ("templates", "policies", "rules"))


def main():
    apply = "--apply" in sys.argv
    pull = "--pull" in sys.argv
    force = "--force" in sys.argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    skills = sorted(d.name for d in REPO.iterdir() if (d / "SKILL.md").is_file())
    issues = 0
    for old, new in RENAMES.items():
        if (DEST / old).is_dir() and not (DEST / new).exists():
            issues += 1
            print(f"RENAME  {old} -> {new}")
            if apply:
                (DEST / old).rename(DEST / new)
        elif (DEST / old).is_dir():
            issues += 1
            print(f"LEFTOVER {old} (already have {new}): move it to the trash by hand after checking its per-PC files")
    for s in skills:
        src, dst = REPO / s, DEST / s
        if not dst.is_dir():
            issues += 1
            print(f"MISSING {s}")
            if apply:
                dst.mkdir(parents=True)
        changed, newer = [], []
        for rel in files(src):
            if per_pc(s, rel):
                continue
            d = dst / rel
            if d.exists() and filecmp.cmp(src / rel, d, shallow=False):
                continue
            if d.exists() and d.stat().st_mtime > (src / rel).stat().st_mtime + 1 and not force:
                newer.append(rel)
                if pull:
                    shutil.copy2(d, src / rel)
                continue
            changed.append(rel)
            if apply:
                d.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src / rel, d)
        if newer:
            issues += 1
            print(f"{'PULLED' if pull else 'NEWER INSTALLED'} {s}: {', '.join(map(str, newer[:8]))}")
        extra = [rel for rel in (files(dst) if dst.is_dir() else []) if not (src / rel).exists() and not per_pc(s, rel)]
        if changed:
            issues += 1
            print(f"{'COPIED' if apply else 'DIFFERS'} {s}: {', '.join(map(str, changed[:8]))}{' …' if len(changed) > 8 else ''}")
        if extra:
            print(f"EXTRA   {s} (only installed, not in the repo): {', '.join(map(str, extra[:8]))}")
    for d in sorted(DEST.iterdir()):
        if d.is_dir() and d.name not in skills and d.name not in NOT_SKILLS and d.name not in RENAMES:
            print(f"ONLY INSTALLED {d.name} (not backed up in the repo)")
    print("In sync." if not issues else ("Done." if apply else "Run with --apply to install."))


if __name__ == "__main__":
    main()
