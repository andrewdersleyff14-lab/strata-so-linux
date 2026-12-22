#!/bin/bash
# Shared Strata OS image customization for both vm and nvidia targets.
set -ouex pipefail

TARGET="${TARGET:-vm}"
FEDORA_VERSION="${FEDORA_VERSION:-45}"
IMAGE_NAME="${IMAGE_NAME:-strata-os-vm}"
IMAGE_REF="${IMAGE_REF:-ghcr.io/andrewdersleyff14-lab/strata-os-vm}"
IMAGE_TAG="${IMAGE_TAG:-latest}"

if [[ "${TARGET}" != "vm" && "${TARGET}" != "nvidia" ]]; then
    echo "TARGET must be 'vm' or 'nvidia', got: ${TARGET}" >&2
    exit 1
fi

echo "Building Strata OS target=${TARGET} image=${IMAGE_NAME}"

# Overlay system files (desktop entries, dconf, units, helpers).
cp -avf /ctx/system_files/. /

# Install the Python packages used by the desktop tools and Strata Shield.
install -d /usr/lib/strata
cp -avf /ctx/src/strata/. /usr/lib/strata/strata/
cp -avf /ctx/src/strata_shield /usr/lib/strata/strata_shield
cp -avf /ctx/src/strata_ai /usr/lib/strata/strata_ai
cp -avf /ctx/src/strata_learn /usr/lib/strata/strata_learn
# The launchers add /usr/lib/strata to sys.path.

/ctx/build_files/packages.sh
/ctx/build_files/shield.sh
/ctx/build_files/branding.sh
/ctx/build_files/desktop.sh
/ctx/build_files/updates.sh
/ctx/build_files/flatpaks.sh
/ctx/build_files/iso-contract.sh

if [[ "${TARGET}" == "vm" ]]; then
    /ctx/build_files/vm.sh
elif [[ "${TARGET}" == "nvidia" ]]; then
    /ctx/build_files/nvidia.sh
fi

# Persistent root-owned AI grant store. /var survives bootc updates.
install -d -m 0755 /var/lib/strata-ai

# Compile GNOME dconf system defaults after all keyfiles are in place.
dconf update

# Record image identity for bootc / ublue-style tooling.
install -d /usr/share/ublue-os /usr/share/strata
cat > /usr/share/ublue-os/image-info.json <<EOF
{
  "image-name": "${IMAGE_NAME}",
  "image-flavor": "${TARGET}",
  "image-vendor": "strata",
  "image-ref": "${IMAGE_REF}",
  "image-tag": "${IMAGE_TAG}",
  "fedora-version": "${FEDORA_VERSION}",
  "base-image": "ghcr.io/ublue-os/silverblue-main:${FEDORA_VERSION}"
}
EOF
cp /usr/share/ublue-os/image-info.json /usr/share/strata/image-info.json

# Make sure helper binaries are executable.
chmod 0755 /usr/bin/strata /usr/bin/strata-bar /usr/bin/strata-snapshots \
    /usr/bin/strata-update /usr/bin/strata-shield /usr/bin/strata-shield-watch \
    /usr/bin/strata-ai /usr/bin/strata-ai-panel /usr/bin/strata-learn \
    /usr/bin/strata-learn-panel /usr/bin/strata-ai-approve \
    /usr/bin/strata-ai-indicator /usr/libexec/strata-grow-root /usr/libexec/strata-* || true
find /usr/libexec -maxdepth 1 -name 'strata-*' -exec chmod 0755 {} +

# Clean caches left by dnf.
dnf5 clean all || dnf clean all || true
rm -rf /var/cache/dnf /var/cache/libdnf5 /tmp/akmods-rpms /tmp/kernel-rpms || true

echo "Strata OS ${TARGET} customization complete."
