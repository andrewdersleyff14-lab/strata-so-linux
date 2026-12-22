#!/bin/bash
# Install Strata AI into the production paths and run unprivileged layout tests.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ "$(id -u)" -ne 0 ]]; then
    echo "installed-layout-test.sh must start as root so it can install files" >&2
    exit 1
fi

install -d /usr/lib/strata /var/lib/strata-ai /usr/libexec /usr/bin
cp -a "${ROOT}/src/strata_ai" /usr/lib/strata/
cp -a "${ROOT}/src/strata_learn" /usr/lib/strata/
cp -a "${ROOT}/src/strata" /usr/lib/strata/strata
install -m 0755 "${ROOT}/system_files/usr/bin/strata-ai" /usr/bin/strata-ai
install -m 0755 "${ROOT}/system_files/usr/bin/strata-ai-approve" /usr/bin/strata-ai-approve
install -m 0755 "${ROOT}/system_files/usr/libexec/strata-ai-admin" /usr/libexec/strata-ai-admin
chmod 0755 /var/lib/strata-ai

install -d -m 0755 /var/spool/mail /usr/local/lib
if ! id strata >/dev/null 2>&1; then
    useradd --create-home --shell /bin/bash strata
fi
echo "strata ALL=(root) NOPASSWD: /usr/libexec/strata-ai-admin" > /etc/sudoers.d/strata-ai-test
chmod 0440 /etc/sudoers.d/strata-ai-test

if command -v dnf5 >/dev/null 2>&1; then
    dnf5 install -y python3-pip >/dev/null || true
elif command -v dnf >/dev/null 2>&1; then
    dnf install -y python3-pip >/dev/null || true
fi
install -d -m 0755 /opt/strata-mcp
python3 -m pip install -q --target /opt/strata-mcp mcp

# The checkout may be unreadable to the unprivileged test user.
install -d -m 0755 /tmp/strata-installed-tests
install -m 0644 "${ROOT}/tests/test_installed_layout.py" /tmp/strata-installed-tests/test_installed_layout.py

sudo -u strata -H env -u STRATA_AI_HOME -u STRATA_AI_GRANTS -u STRATA_AI_STOP \
    -u STRATA_AI_CONFIRM -u STRATA_AI_USER_HOME -u STRATA_LEARN_HOME \
    -u STRATA_AI_KEYRING -u STRATA_AI_TOKEN \
    PYTHONPATH=/opt/strata-mcp \
    STRATA_RUN_INSTALLED=1 \
    python3 /tmp/strata-installed-tests/test_installed_layout.py -v
