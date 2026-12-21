#!/bin/bash
# Bake NVIDIA open drivers into the image and rebuild the initramfs.
# silverblue-nvidia was retired; this follows the current ublue akmods path.
set -ouex pipefail

if [[ ! -d /tmp/akmods-rpms ]]; then
    echo "NVIDIA akmods RPMs were not mounted at /tmp/akmods-rpms" >&2
    exit 1
fi

KERNEL_VERSION="$(rpm -q --queryformat='%{VERSION}-%{RELEASE}.%{ARCH}' kernel-core)"
echo "Base kernel: ${KERNEL_VERSION}"

# silverblue-main and akmods-nvidia-open:main-45 can ship different kernels.
# Replace the kernel with the akmods kernel RPMs when they differ so the
# NVIDIA kmod matches exactly.
if [[ -d /tmp/kernel-rpms ]]; then
    mapfile -t kernel_rpms < <(find /tmp/kernel-rpms -name 'kernel-*.rpm' | sort)
    if [[ "${#kernel_rpms[@]}" -gt 0 ]]; then
        akmods_kver=""
        for rpm_path in "${kernel_rpms[@]}"; do
            case "$(basename "${rpm_path}")" in
                kernel-core-*.rpm)
                    akmods_kver="$(rpm -qp --queryformat='%{VERSION}-%{RELEASE}.%{ARCH}' "${rpm_path}")"
                    ;;
            esac
        done
        if [[ -n "${akmods_kver}" && "${akmods_kver}" != "${KERNEL_VERSION}" ]]; then
            echo "Replacing kernel ${KERNEL_VERSION} with akmods kernel ${akmods_kver}"
            if command -v dnf5 >/dev/null 2>&1; then
                dnf5 install -y "${kernel_rpms[@]}"
            else
                dnf install -y "${kernel_rpms[@]}"
            fi
            KERNEL_VERSION="$(rpm -q --queryformat='%{VERSION}-%{RELEASE}.%{ARCH}' kernel-core)"
        fi
    fi
fi

echo "Kernel for NVIDIA install: ${KERNEL_VERSION}"

INSTALLER=""
for candidate in \
    /tmp/akmods-rpms/ublue-os/nvidia-install.sh \
    /tmp/akmods-rpms/nvidia-install.sh
do
    if [[ -x "${candidate}" || -f "${candidate}" ]]; then
        INSTALLER="${candidate}"
        break
    fi
done

if [[ -z "${INSTALLER}" ]]; then
    echo "Could not find nvidia-install.sh in the akmods image." >&2
    find /tmp/akmods-rpms -maxdepth 3 -type f | head -50 >&2 || true
    exit 1
fi

# The akmods RPM tree is bind-mounted read-only, so run the installer with bash
# instead of chmod +x on the mount.
IMAGE_NAME=silverblue bash "${INSTALLER}"

# Rebuild initramfs so the NVIDIA modules and Titanoboa live ISO modules are present.
export DRACUT_NO_XATTR=1
dracut --force --no-hostonly --kver "${KERNEL_VERSION}" --reproducible \
    --add "dmsquash-live dmsquash-live-autooverlay ostree" \
    -f "/usr/lib/modules/${KERNEL_VERSION}/initramfs.img"
chmod 0600 "/usr/lib/modules/${KERNEL_VERSION}/initramfs.img"

# Confirm the driver landed.
if ! rpm -q nvidia-driver kmod-nvidia >/dev/null 2>&1 \
    && ! rpm -qa | grep -qi nvidia; then
    echo "NVIDIA packages were not installed." >&2
    exit 1
fi

# Secure Boot MOK enrollment helper support (certificate ships with ublue akmods).
install -d /usr/share/strata
if [[ -f /etc/pki/akmods/certs/public_key.der ]]; then
    cp /etc/pki/akmods/certs/public_key.der /usr/share/strata/nvidia-mok.der
fi

# Kernel arguments for NVIDIA modesetting. Stored where bootc can apply them.
install -d /usr/lib/bootc/kargs.d
cat > /usr/lib/bootc/kargs.d/10-strata-nvidia.toml <<'EOF'
kargs = ["rd.driver.blacklist=nouveau", "modprobe.blacklist=nouveau", "nvidia-drm.modeset=1"]
EOF

echo "NVIDIA drivers installed for kernel ${KERNEL_VERSION}."
