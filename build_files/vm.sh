#!/bin/bash
# VirtualBox guest integration for display resize and clipboard.
set -ouex pipefail

VM_PACKAGES=(
    virtualbox-guest-additions
    spice-vdagent
    qemu-guest-agent
)

if command -v dnf5 >/dev/null 2>&1; then
    dnf5 install -y "${VM_PACKAGES[@]}"
else
    dnf install -y "${VM_PACKAGES[@]}"
fi

rpm -q virtualbox-guest-additions spice-vdagent

# Enable guest services. They no-op on hardware that is not a VM.
systemctl enable vboxservice.service || true
systemctl enable spice-vdagentd.socket || true
systemctl enable spice-vdagentd.service || true
systemctl enable qemu-guest-agent.service || true

# Confirm a vboxguest module exists for the installed kernel when possible.
KERNEL_VERSION="$(rpm -q --queryformat='%{VERSION}-%{RELEASE}.%{ARCH}' kernel-core)"
if [[ -d "/usr/lib/modules/${KERNEL_VERSION}" ]]; then
    if ! find "/usr/lib/modules/${KERNEL_VERSION}" -name 'vboxguest.ko*' | grep -q .; then
        echo "WARNING: vboxguest.ko not found for ${KERNEL_VERSION}." >&2
        echo "VirtualBox display resize may need the matching kmod package." >&2
        # Try the versioned kmod if the guest-additions RPM did not pull it.
        if command -v dnf5 >/dev/null 2>&1; then
            dnf5 install -y "kmod-VirtualBox-${KERNEL_VERSION}" || \
                dnf5 install -y akmod-VirtualBox || true
        fi
    fi
fi
