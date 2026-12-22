#!/bin/bash
# Validate Strata OS scripts, Python, unit tests, workflows, Containerfiles, and dconf.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

fail=0

echo "== bash -n =="
while IFS= read -r -d '' script; do
    if ! bash -n "${script}"; then
        echo "bash -n failed: ${script}" >&2
        fail=1
    fi
done < <(find build_files scripts -type f -name '*.sh' -print0)

# Also syntax-check extensionless shell launchers.
for script in system_files/usr/bin/strata system_files/usr/bin/strata-update \
    system_files/usr/libexec/strata-flatpak-setup \
    system_files/usr/libexec/strata-update-notify \
    system_files/usr/libexec/strata-grow-root; do
    bash -n "${script}"
done

echo "== shellcheck =="
if command -v shellcheck >/dev/null 2>&1; then
    shellcheck -x build_files/*.sh scripts/*.sh \
        system_files/usr/bin/strata \
        system_files/usr/bin/strata-update \
        system_files/usr/libexec/strata-flatpak-setup \
        system_files/usr/libexec/strata-update-notify \
        system_files/usr/libexec/strata-grow-root
else
    echo "shellcheck is not installed; skipped" >&2
fi

echo "== python compile =="
python3 -m py_compile src/strata/*.py src/strata_shield/*.py src/strata_ai/*.py \
    src/strata_learn/*.py tests/*.py \
    scripts/train-shield-nn.py \
    system_files/usr/bin/strata-bar \
    system_files/usr/bin/strata-snapshots \
    system_files/usr/bin/strata-shield \
    system_files/usr/bin/strata-shield-watch \
    system_files/usr/bin/strata-ai \
    system_files/usr/bin/strata-ai-panel \
    system_files/usr/bin/strata-learn \
    system_files/usr/bin/strata-learn-panel \
    system_files/usr/bin/strata-ai-approve \
    system_files/usr/bin/strata-ai-indicator \
    system_files/usr/libexec/strata-learn-train \
    system_files/usr/libexec/strata-learn-watch \
    system_files/usr/libexec/strata-ai-admin \
    scripts/boot-vm-disk.py \
    scripts/guest-desktop-test.py \
    system_files/usr/libexec/strata-open-permissions \
    system_files/usr/libexec/strata-open-bottles \
    system_files/usr/libexec/strata-open-steam \
    system_files/usr/libexec/strata-open-office \
    system_files/usr/libexec/strata-open-mail \
    system_files/usr/libexec/strata-open-pdf \
    system_files/usr/libexec/strata-open-pdf-arranger \
    system_files/usr/libexec/strata-open-grok

echo "== unit tests =="
python3 -m unittest discover -s tests -v

echo "== GitHub Actions YAML =="
python3 - <<'PY'
from pathlib import Path
import sys
import yaml

root = Path(".github/workflows")
errors = 0
for path in sorted(root.glob("*.yml")):
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"{path}: invalid YAML: {exc}", file=sys.stderr)
        errors += 1
        continue
    if not isinstance(data, dict) or "jobs" not in data:
        print(f"{path}: missing jobs", file=sys.stderr)
        errors += 1
        continue
    # PyYAML parses the GitHub key "on" as boolean True.
    if "on" not in data and True not in data:
        print(f"{path}: missing on", file=sys.stderr)
        errors += 1
        continue
    print(f"{path}: ok")
if errors:
    sys.exit(1)
PY

echo "== Containerfile =="
python3 - <<'PY'
from pathlib import Path
import sys

required = {
    "Containerfile": ["silverblue-main:45", "akmods-nvidia-open:main-45", "bootc container lint"],
    "Containerfile.vm": ["silverblue-main:45", "TARGET=vm", "bootc container lint"],
    "Containerfile.nvidia": ["silverblue-main:45", "akmods-nvidia-open:main-45", "TARGET=nvidia"],
}
retired = ("silverblue-nvidia", "kinoite-nvidia", "base-nvidia")
errors = 0
for name, needles in required.items():
    text = Path(name).read_text(encoding="utf-8")
    for needle in needles:
        if needle not in text:
            print(f"{name}: missing {needle}", file=sys.stderr)
            errors += 1
    for bad in retired:
        # Mentions in comments are allowed; FROM lines are not.
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("FROM ") and bad in stripped:
                print(f"{name}: retired base image referenced: {stripped}", file=sys.stderr)
                errors += 1
    if "FROM " not in text:
        print(f"{name}: no FROM instruction", file=sys.stderr)
        errors += 1
    print(f"{name}: checked")
if errors:
    sys.exit(1)
PY

echo "== dconf =="
python3 - <<'PY'
from pathlib import Path
import re
import sys

errors = 0
profile = Path("system_files/etc/dconf/profile/user")
text = profile.read_text(encoding="utf-8")
if "user-db:user" not in text or "system-db:local" not in text:
    print("dconf profile is missing user-db or system-db", file=sys.stderr)
    errors += 1

keyfile_re = re.compile(r"^[A-Za-z0-9_./:+-]+=")
for path in sorted(Path("system_files/etc/dconf/db/local.d").glob("*")):
    if path.is_dir() or path.name == "locks":
        continue
    section = None
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line
            continue
        if section is None or not keyfile_re.match(line):
            print(f"{path}:{lineno}: invalid dconf line: {raw}", file=sys.stderr)
            errors += 1
    print(f"{path}: checked")

desktop = Path("system_files/etc/dconf/db/local.d/00-strata-desktop").read_text(encoding="utf-8")
for needle in ("prefer-dark", "favorite-apps", "strata-permissions.desktop", "strata-grok-bot.desktop"):
    if needle not in desktop:
        print(f"desktop defaults missing {needle}", file=sys.stderr)
        errors += 1

keys = Path("system_files/etc/dconf/db/local.d/01-strata-keybindings").read_text(encoding="utf-8")
if "<Control>k" not in keys or "<Super>k" not in keys:
    print("command bar shortcuts are missing", file=sys.stderr)
    errors += 1

if errors:
    sys.exit(1)
PY

echo "== desktop entries =="
python3 - <<'PY'
from pathlib import Path
import sys

errors = 0
for path in sorted(Path("system_files/usr/share/applications").glob("*.desktop")):
    text = path.read_text(encoding="utf-8")
    for key in ("[Desktop Entry]", "Type=Application", "Name=", "Exec="):
        if key not in text:
            print(f"{path}: missing {key}", file=sys.stderr)
            errors += 1
    print(f"{path}: checked")
if errors:
    sys.exit(1)
PY

if [[ "${fail}" -ne 0 ]]; then
    echo "Validation failed." >&2
    exit 1
fi

echo "All Strata OS checks passed."
