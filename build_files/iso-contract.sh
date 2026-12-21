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

# Titanoboa and a usable live session need these packages in the image.
ISO_PACKAGES=(
    dracut-live
    livesys-scripts
    grub2-efi-x64
    grub2-efi-x64-cdboot
    grub2-pc-modules
    grub2-tools
    shim-x64
)
if command -v dnf5 >/dev/null 2>&1; then
    dnf5 install -y "${ISO_PACKAGES[@]}"
else
    dnf install -y "${ISO_PACKAGES[@]}"
fi

# Live GNOME session on the ISO.
if [[ -f /etc/sysconfig/livesys ]]; then
    sed -i 's/^livesys_session=.*/livesys_session=gnome/' /etc/sysconfig/livesys
else
    install -d /etc/sysconfig
    printf 'livesys_session=gnome\n' > /etc/sysconfig/livesys
fi
systemctl enable livesys.service livesys-late.service

# bootc images keep EFI binaries in /usr/lib/efi. Titanoboa copies /boot/efi/EFI.
install -d /boot/efi/EFI
shopt -s nullglob
efi_trees=(/usr/lib/efi/*/*/EFI)
if [[ "${#efi_trees[@]}" -eq 0 ]]; then
    echo "No EFI trees found under /usr/lib/efi; Titanoboa cannot build an ISO." >&2
    exit 1
fi
for efi_tree in "${efi_trees[@]}"; do
    cp -av "${efi_tree}/." /boot/efi/EFI/
done

for efi_bin in shimx64.efi mmx64.efi grubx64.efi gcdx64.efi; do
    if [[ ! -f "/boot/efi/EFI/fedora/${efi_bin}" ]]; then
        echo "Missing /boot/efi/EFI/fedora/${efi_bin}" >&2
        find /boot/efi /usr/lib/efi -iname '*.efi' | head -50 >&2 || true
        exit 1
    fi
done

# Rebuild every kernel initramfs with the live squashfs modules Titanoboa boots.
export DRACUT_NO_XATTR=1
for kdir in /usr/lib/modules/*; do
    if [[ -f "${kdir}/vmlinuz" ]]; then
        kver="$(basename "${kdir}")"
        dracut --force --no-hostonly --kver "${kver}" --reproducible \
            --add "dmsquash-live dmsquash-live-autooverlay ostree" \
            -f "${kdir}/initramfs.img"
        chmod 0600 "${kdir}/initramfs.img"
    fi
done

echo "ISO contract prepared for ${IMAGE_NAME} (${ISO_LABEL})."
