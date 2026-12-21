#!/bin/bash
# Install ClamAV and enable Strata Shield signature updates plus the user watcher.
set -ouex pipefail

# Fedora 45 package names verified 2026-12-21:
#   clamav, clamav-freshclam, clamd  (ClamAV 1.4.7-1.fc45)
PACKAGES=(
    clamav
    clamav-freshclam
    clamd
)

if command -v dnf5 >/dev/null 2>&1; then
    dnf5 install -y "${PACKAGES[@]}"
else
    dnf install -y "${PACKAGES[@]}"
fi

rpm -q clamav clamav-freshclam clamd

# Fedora ships an "Example" marker that blocks freshclam until it is removed.
for conf in /etc/freshclam.conf /etc/clamd.d/scan.conf; do
    if [[ -f "${conf}" ]]; then
        sed -i 's/^Example/# Example/' "${conf}"
    fi
done

# Fedora 45 does not ship clamav-freshclam.timer. The packaged daily/periodic
# updater is clamav-freshclam-once.timer, which runs clamav-freshclam-once.service.
systemctl enable clamav-freshclam-once.timer
systemctl enable clamav-freshclam.service || true
systemctl enable clamd@scan.service || true

# Start the per-user watcher for new desktop sessions.
systemctl --global enable strata-shield-watch.service

install -d /usr/share/strata-shield
if [[ -f /usr/lib/strata/strata_shield/weights.json ]]; then
    cp /usr/lib/strata/strata_shield/weights.json /usr/share/strata-shield/weights.json
fi

cat > /usr/share/strata-shield/README <<'EOF'
Strata Shield combines:
- ClamAV signatures updated by clamav-freshclam-once.timer
- A local neural-network heuristic in /usr/share/strata-shield/weights.json
- The immutable OS and Flatpak sandboxes

Optional larger model: place an ONNX malware classifier at
/usr/share/strata-shield/model.onnx and install onnxruntime. The built-in
scorer does not require ONNX and stays the default offline engine.
EOF
