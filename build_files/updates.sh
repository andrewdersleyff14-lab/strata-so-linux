#!/bin/bash
# Automatic background OS image updates with GRUB rollback kept available.
set -ouex pipefail

# Stage updates without forcing a reboot in the middle of a session.
# The stock bootc timer would otherwise download, apply, and reboot.
install -d /usr/lib/systemd/system/bootc-fetch-apply-updates.service.d
cat > /usr/lib/systemd/system/bootc-fetch-apply-updates.service.d/10-strata-stage.conf <<'EOF'
[Service]
# Download and stage the new deployment. Apply it on the next reboot so
# the previous deployment stays available in the GRUB menu for rollback.
ExecStart=
ExecStart=/usr/bin/bootc upgrade --quiet
EOF

# Keep a short, visible GRUB timeout so the previous deployment is reachable.
# bootupd/ostree regenerate grub.cfg; this snippet is sourced when present.
install -d /usr/lib/bootc
if [[ -d /etc/default ]]; then
    install -d /etc/default/grub.d
    cat > /etc/default/grub.d/10-strata-rollback.cfg <<'EOF'
GRUB_TIMEOUT=5
GRUB_TIMEOUT_STYLE=menu
GRUB_DISABLE_OS_PROBER=false
EOF
fi

# Document the rollback path for Snapshots and the strata CLI.
install -d /usr/share/strata
cat > /usr/share/strata/updates.txt <<'EOF'
Strata OS stages image updates in the background.
Reboot to boot the new deployment. The previous deployment stays in GRUB.
Pin a known-good snapshot with: strata pin
Roll back with: strata rollback
EOF
