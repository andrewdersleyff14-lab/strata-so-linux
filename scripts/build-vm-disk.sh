#!/bin/bash
# Build a bootc qcow2/VDI from a Strata VM container image.
# The release disk has no user account and no password.
set -euo pipefail

IMAGE_REF="${1:-}"
OUT_DIR="${2:-output/vm-disk}"
MODE="${3:-release}"

if [[ -z "${IMAGE_REF}" ]]; then
    echo "usage: build-vm-disk.sh IMAGE_REF OUT_DIR [release|ci]" >&2
    exit 1
fi

if [[ "${MODE}" != "release" && "${MODE}" != "ci" ]]; then
    echo "mode must be release or ci" >&2
    exit 1
fi

mkdir -p "${OUT_DIR}"
WORK="$(mktemp -d)"
cleanup() { rm -rf "${WORK}"; }
trap cleanup EXIT

CONFIG_ARGS=()
if [[ "${MODE}" == "ci" ]]; then
    CI_PASSWORD="${STRATA_CI_PASSWORD:-}"
    if [[ -z "${CI_PASSWORD}" ]]; then
        echo "STRATA_CI_PASSWORD is required for a CI disk" >&2
        exit 1
    fi
    cat > "${WORK}/config.toml" <<EOF
[[customizations.user]]
name = "strata-ci"
password = "${CI_PASSWORD}"
groups = ["wheel"]
EOF
    CONFIG_ARGS=(-v "${WORK}/config.toml:/config.toml:ro")
fi

# A modest build size keeps the runner disk usable. The finished disk is
# resized to 65 GiB and the guest grows the root filesystem on first boot.
cat > "${WORK}/disk.toml" <<'EOF'
[disk]
image_size = 21474836480
EOF
if [[ "${MODE}" == "ci" ]]; then
    cat "${WORK}/config.toml" >> "${WORK}/disk.toml"
fi
CONFIG_ARGS=(-v "${WORK}/disk.toml:/config.toml:ro")

BUILDER_IMAGE="${BOOTC_IMAGE_BUILDER:-quay.io/centos-bootc/bootc-image-builder:latest}"
sudo podman pull "${BUILDER_IMAGE}"

sudo rm -rf "${OUT_DIR}/bib"
mkdir -p "${OUT_DIR}/bib"

sudo podman run --rm --privileged --pull=newer \
    --security-opt label=type:unconfined_t \
    "${CONFIG_ARGS[@]}" \
    -v "${OUT_DIR}/bib:/output" \
    -v /var/lib/containers/storage:/var/lib/containers/storage \
    "${BUILDER_IMAGE}" \
    --local \
    --type qcow2 \
    --rootfs btrfs \
    --use-librepo=True \
    "${IMAGE_REF}"

QCOW="$(sudo find "${OUT_DIR}/bib" -name '*.qcow2' | head -n 1)"
if [[ -z "${QCOW}" ]]; then
    echo "bootc-image-builder did not produce a qcow2" >&2
    sudo find "${OUT_DIR}/bib" -maxdepth 3 -print >&2 || true
    exit 1
fi

RAW_QCOW="${OUT_DIR}/strata-os-vm-${MODE}.qcow2"
sudo cp "${QCOW}" "${RAW_QCOW}"
sudo qemu-img resize "${RAW_QCOW}" 65G

if [[ "${MODE}" == "release" ]]; then
    VDI="${OUT_DIR}/strata-os-vm-ai-test.vdi"
    sudo qemu-img convert -p -f qcow2 -O vdi -o subformat=dynamic "${RAW_QCOW}" "${VDI}"
    sudo qemu-img info "${VDI}"
    sudo qemu-img info "${RAW_QCOW}"
    (
        cd "${OUT_DIR}"
        sudo sha256sum strata-os-vm-ai-test.vdi | sudo tee strata-os-vm-ai-test.vdi.sha256
        sudo qemu-img info strata-os-vm-ai-test.vdi | sudo tee strata-os-vm-ai-test.vdi.info
    )
    # Confirm the download disk has no interactive user.
    sudo bash scripts/inspect-vm-disk.sh "${RAW_QCOW}" --expect-no-user
fi

sudo chown -R "$(id -u):$(id -g)" "${OUT_DIR}"
echo "Disk build finished (${MODE}): ${OUT_DIR}"
