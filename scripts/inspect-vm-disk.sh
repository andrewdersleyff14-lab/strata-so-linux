#!/bin/bash
# Mount a bootc qcow2 and check users / bootc layout.
set -euo pipefail

DISK="${1:-}"
EXPECT="${2:-}"
if [[ -z "${DISK}" || ! -f "${DISK}" ]]; then
    echo "usage: inspect-vm-disk.sh DISK.qcow2 [--expect-no-user|--expect-ci-user]" >&2
    exit 1
fi

NBD="${STRATA_NBD:-/dev/nbd0}"
MNT="$(mktemp -d)"
cleanup() {
    sudo umount "${MNT}" >/dev/null 2>&1 || true
    sudo qemu-nbd --disconnect "${NBD}" >/dev/null 2>&1 || true
    rmdir "${MNT}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

sudo modprobe nbd max_part=16
sudo modprobe btrfs || true
sudo qemu-nbd --disconnect "${NBD}" >/dev/null 2>&1 || true
sudo qemu-nbd --connect="${NBD}" "${DISK}"
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
    sudo partprobe "${NBD}" || true
    sudo udevadm settle || true
    if [[ -b "${NBD}p4" || -b "${NBD}p3" ]]; then
        break
    fi
    sleep 1
done

ROOT_PART=""
ROOT_SIZE=0
for part in "${NBD}p1" "${NBD}p2" "${NBD}p3" "${NBD}p4" "${NBD}p5"; do
    if [[ -b "${part}" ]]; then
        fstype="$(sudo blkid -o value -s TYPE "${part}" || true)"
        if [[ -z "${fstype}" ]]; then
            fstype="$(lsblk -no FSTYPE "${part}" || true)"
        fi
        if [[ "${fstype}" == "btrfs" || "${fstype}" == "xfs" || "${fstype}" == "ext4" ]]; then
            size="$(sudo blockdev --getsize64 "${part}")"
            if [[ "${size}" -gt "${ROOT_SIZE}" ]]; then
                ROOT_PART="${part}"
                ROOT_SIZE="${size}"
            fi
        fi
    fi
done
if [[ -z "${ROOT_PART}" ]]; then
    echo "Could not find a root partition on ${DISK}" >&2
    sudo lsblk -f "${NBD}" >&2 || true
    sudo blkid >&2 || true
    sudo fdisk -l "${NBD}" >&2 || true
    exit 1
fi

# bootc btrfs disks keep the deployment in subvol=root. The sysroot with
# ostree/deploy is the top-level volume.
if ! sudo mount -o subvolid=5 "${ROOT_PART}" "${MNT}"; then
    sudo mount "${ROOT_PART}" "${MNT}"
fi
SYSROOT="${MNT}"
if [[ ! -d "${SYSROOT}/ostree/deploy" && -d "${MNT}/root/ostree/deploy" ]]; then
    SYSROOT="${MNT}/root"
fi
if [[ ! -d "${SYSROOT}/ostree/deploy" ]]; then
    echo "Disk is not an ostree/bootc deployment" >&2
    sudo ls -la "${MNT}" >&2 || true
    sudo btrfs subvolume list "${MNT}" >&2 || true
    exit 1
fi

PASSWD="$(sudo find "${SYSROOT}/ostree/deploy" -path '*/etc/passwd' | head -n 1)"
if [[ -z "${PASSWD}" ]]; then
    echo "No deployment passwd file found" >&2
    exit 1
fi

echo "Deployment passwd: ${PASSWD}"
sudo awk -F: '$3 >= 1000 { print }' "${PASSWD}" || true

if [[ "${EXPECT}" == "--expect-no-user" ]]; then
    if sudo awk -F: '$3 >= 1000 { found=1 } END { exit found ? 0 : 1 }' "${PASSWD}"; then
        echo "Release disk contains an interactive user; refusing to publish it." >&2
        exit 1
    fi
    echo "Release disk has no interactive user."
elif [[ "${EXPECT}" == "--expect-ci-user" ]]; then
    if ! sudo grep -q '^strata-ci:' "${PASSWD}"; then
        echo "CI disk is missing the strata-ci user." >&2
        exit 1
    fi
    echo "CI disk has the temporary strata-ci user."
fi

# EFI boot files should be present for VirtualBox EFI.
if [[ -d "${MNT}/boot/efi/EFI" ]] || sudo find "${MNT}" -iname 'grubx64.efi' | grep -q .; then
    echo "EFI boot files are present."
else
    echo "WARNING: EFI boot files were not obvious on the mounted sysroot." >&2
fi
