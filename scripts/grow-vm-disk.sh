#!/bin/bash
# After qemu-img resize, repair the GPT and grow the root filesystem.
set -euo pipefail

DISK="${1:-}"
if [[ -z "${DISK}" || ! -f "${DISK}" ]]; then
    echo "usage: grow-vm-disk.sh DISK.qcow2" >&2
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
for _ in 1 2 3 4 5 6 7 8; do
    sudo partprobe "${NBD}" || true
    if [[ -b "${NBD}p4" ]]; then
        break
    fi
    sleep 1
done

sudo sgdisk -e "${NBD}"
ROOT_PART=""
ROOT_NUM=""
ROOT_SIZE=0
for num in 1 2 3 4 5; do
    part="${NBD}p${num}"
    if [[ -b "${part}" ]]; then
        fstype="$(sudo blkid -o value -s TYPE "${part}" || true)"
        if [[ "${fstype}" == "btrfs" || "${fstype}" == "xfs" || "${fstype}" == "ext4" ]]; then
            size="$(sudo blockdev --getsize64 "${part}")"
            if [[ "${size}" -gt "${ROOT_SIZE}" ]]; then
                ROOT_PART="${part}"
                ROOT_NUM="${num}"
                ROOT_SIZE="${size}"
            fi
        fi
    fi
done
if [[ -z "${ROOT_PART}" ]]; then
    echo "Could not find the root partition to grow" >&2
    sudo fdisk -l "${NBD}" >&2 || true
    exit 1
fi

sudo growpart "${NBD}" "${ROOT_NUM}"
sudo partprobe "${NBD}" || true
sleep 1
fstype="$(sudo blkid -o value -s TYPE "${ROOT_PART}")"
if ! sudo mount -o subvolid=5 "${ROOT_PART}" "${MNT}"; then
    sudo mount "${ROOT_PART}" "${MNT}"
fi
case "${fstype}" in
    btrfs) sudo btrfs filesystem resize max "${MNT}" ;;
    xfs) sudo xfs_growfs "${MNT}" ;;
    ext4) sudo resize2fs "${ROOT_PART}" ;;
esac
sudo umount "${MNT}"
echo "Grew ${ROOT_PART} (${fstype}) to fill ${DISK}"
sudo fdisk -l "${NBD}"
