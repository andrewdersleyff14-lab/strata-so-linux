#!/bin/bash
# Brand the image as Strata OS while keeping Fedora compatibility IDs.
set -ouex pipefail

TARGET="${TARGET:-vm}"
IMAGE_NAME="${IMAGE_NAME:-strata-os-vm}"

if [[ -f /usr/lib/os-release ]]; then
    # Keep ID=fedora so bootc/ostree tooling stays compatible.
    sed -i \
        -e 's/^NAME=.*/NAME="Strata OS"/' \
        -e 's/^PRETTY_NAME=.*/PRETTY_NAME="Strata OS (Linux)"/' \
        -e "s/^VARIANT=.*/VARIANT=\"Strata OS (${TARGET})\"/" \
        -e "s/^VARIANT_ID=.*/VARIANT_ID=strata-${TARGET}/" \
        /usr/lib/os-release
    if ! grep -q '^VARIANT=' /usr/lib/os-release; then
        echo "VARIANT=\"Strata OS (${TARGET})\"" >> /usr/lib/os-release
        echo "VARIANT_ID=strata-${TARGET}" >> /usr/lib/os-release
    fi
    if ! grep -q '^HOME_URL=' /usr/lib/os-release; then
        echo 'HOME_URL="https://github.com/strata-os"' >> /usr/lib/os-release
    fi
fi

install -d /usr/share/strata
cat > /usr/share/strata/release <<EOF
STRATA_NAME="Strata OS"
STRATA_TARGET="${TARGET}"
STRATA_IMAGE="${IMAGE_NAME}"
EOF

# Quiet, readable login banner.
cat > /usr/lib/motd.d/strata.motd <<'EOF'
Strata OS — immutable desktop. Try Ctrl+K, or run: strata status
EOF
