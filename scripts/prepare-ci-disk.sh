#!/bin/bash
# Turn a CI qcow2 into an autologin test disk. Never run this on the release disk.
set -euo pipefail

DISK="${1:-}"
TEST_SCRIPT="${2:-scripts/guest-desktop-test.py}"
if [[ -z "${DISK}" || ! -f "${DISK}" ]]; then
    echo "usage: prepare-ci-disk.sh DISK.qcow2 [guest-test.py]" >&2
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
    echo "Could not find CI root partition" >&2
    exit 1
fi
if ! sudo mount -o subvolid=5 "${ROOT_PART}" "${MNT}"; then
    sudo mount "${ROOT_PART}" "${MNT}"
fi

SYSROOT="${MNT}"
if [[ ! -d "${SYSROOT}/ostree/deploy" && -d "${MNT}/root/ostree/deploy" ]]; then
    SYSROOT="${MNT}/root"
fi
DEPLOY_ETC="$(sudo find "${SYSROOT}/ostree/deploy" -path '*/etc' -type d | head -n 1)"
if [[ -z "${DEPLOY_ETC}" ]]; then
    echo "Could not find deployment /etc" >&2
    sudo ls -la "${MNT}" >&2 || true
    exit 1
fi

sudo install -d "${DEPLOY_ETC}/gdm" "${DEPLOY_ETC}/polkit-1/rules.d" "${SYSROOT}/var/lib/strata-ci"
sudo tee "${DEPLOY_ETC}/gdm/custom.conf" >/dev/null <<'EOF'
[daemon]
AutomaticLoginEnable=True
AutomaticLogin=strata-ci
InitialSetupEnable=False
EOF

sudo tee "${DEPLOY_ETC}/polkit-1/rules.d/49-strata-ci.rules" >/dev/null <<'EOF'
// CI-only rule. This file is not placed on the download disk.
polkit.addRule(function(action, subject) {
    if (action.id == "os.strata.ai.admin" && subject.user == "strata-ci") {
        return polkit.Result.YES;
    }
});
EOF

sudo install -m 0755 "${TEST_SCRIPT}" "${SYSROOT}/var/lib/strata-ci/guest-desktop-test.py"
echo "CI disk prepared."
