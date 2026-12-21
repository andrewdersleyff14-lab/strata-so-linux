#!/bin/bash
# Satisfy the Titanoboa / container-native ISO contract.
# Titanoboa is Universal Blue's current live-ISO builder. bootc-image-builder
# anaconda-iso is deprecated and currently broken on Fedora 45.
set -ouex pipefail

TARGET="${TARGET:-vm}"
IMAGE_NAME="${IMAGE_NAME:-strata-os-vm}"

install -d /usr/lib/bootc-image-builder

# Label must match the live kernel root=live:CDLABEL= argument.
if [[ "${TARGET}" == "nvidia" ]]; then
    ISO_LABEL="Strata-OS-NVIDIA"
    ISO_TITLE="Strata OS (NVIDIA)"
    EXTRA_KARGS="rd.driver.blacklist=nouveau modprobe.blacklist=nouveau nvidia-drm.modeset=1"
else
    ISO_LABEL="Strata-OS-VM"
    ISO_TITLE="Strata OS (VM)"
    EXTRA_KARGS=""
fi

cat > /usr/lib/bootc-image-builder/iso.yaml <<EOF
label: ${ISO_LABEL}
grub2:
  default: 0
  timeout: 10
  entries:
    - name: "${ISO_TITLE} Live"
      linux: "/images/pxeboot/vmlinuz quiet rhgb root=live:CDLABEL=${ISO_LABEL} enforcing=0 rd.live.image ${EXTRA_KARGS}"
      initrd: "/images/pxeboot/initrd.img"
    - name: "${ISO_TITLE} Live (Basic Graphics)"
      linux: "/images/pxeboot/vmlinuz quiet rhgb root=live:CDLABEL=${ISO_LABEL} enforcing=0 rd.live.image nomodeset"
      initrd: "/images/pxeboot/initrd.img"
EOF

# Titanoboa looks for vmlinuz + initramfs.img next to each kernel.
shopt -s nullglob
for kdir in /usr/lib/modules/*; do
    if [[ -f "${kdir}/vmlinuz" && ! -f "${kdir}/initramfs.img" ]]; then
        kver="$(basename "${kdir}")"
        export DRACUT_NO_XATTR=1
        dracut --no-hostonly --kver "${kver}" --reproducible --add ostree \
            -f "${kdir}/initramfs.img" || true
        if [[ -f "${kdir}/initramfs.img" ]]; then
            chmod 0600 "${kdir}/initramfs.img"
        fi
    fi
done

# Required bootloader bits for a hybrid live ISO.
need_pkgs=()
for pkg in grub2-efi-x64 grub2-pc-modules shim-x64 grub2-tools; do
    if ! rpm -q "${pkg}" >/dev/null 2>&1; then
        need_pkgs+=("${pkg}")
    fi
done
if [[ "${#need_pkgs[@]}" -gt 0 ]]; then
    if command -v dnf5 >/dev/null 2>&1; then
        dnf5 install -y "${need_pkgs[@]}" || true
    else
        dnf install -y "${need_pkgs[@]}" || true
    fi
fi

echo "ISO contract prepared for ${IMAGE_NAME} (${ISO_LABEL})."
