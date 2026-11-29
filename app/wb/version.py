"""Version and changelog of the app (KVI2 R2, config/r2.yaml R2-6).

    version()     the text of the VERSION file at the project (or public bundle) root, e.g. '2.2.0'
    changelog()   CHANGELOG.md at the same root ('' when the file is missing)
    upcoming()    the next version while it is not public yet: the first CHANGELOG section '## X.Y.Z (미공개 …' when X.Y.Z is
                  not VERSION ('' otherwise). KVI2 R3-5 3-5: staging shows '2.3.0 예정'; VERSION moves at promote only
Version scheme (SemVer form, proposed in reports/r2_foundation.md): MAJOR = tool generation (KVI 2.0 -> 2), MINOR = public
release stage (R1 -> 1, R2 -> 2 ...), PATCH = a fix of the same stage (R1-F -> 2.1.1). scripts/deploy_public.py promote
tags the promoted public commit 'v<VERSION>' (annotated, never moved or forced).
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def version() -> str:
    f = ROOT / "VERSION"
    return f.read_text(encoding="utf-8").strip() if f.exists() else ""


def changelog() -> str:
    f = ROOT / "CHANGELOG.md"
    return f.read_text(encoding="utf-8") if f.exists() else ""


def upcoming() -> str:
    import re

    m = re.search(r"^## (\d+\.\d+\.\d+) \(미공개", changelog(), re.M)
    return m.group(1) if m and m.group(1) != version() else ""
