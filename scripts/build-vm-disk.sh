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
OUT_DIR="$(cd "${OUT_DIR}" && pwd)"
WORK="$(mktemp -d)"
cleanup() { rm -rf "${WORK}"; }
trap cleanup EXIT

BLUEPRINT_ARGS=()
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
    BLUEPRINT_ARGS=(--blueprint /config.toml)
fi

BUILDER_IMAGE="${BOOTC_IMAGE_BUILDER:-quay.io/centos-bootc/bootc-image-builder:latest}"
sudo podman pull "${BUILDER_IMAGE}"

sudo rm -rf "${OUT_DIR}/bib"
mkdir -p "${OUT_DIR}/bib"

# image-builder is the current CLI inside the bootc-image-builder container.
# Bind mounts must be absolute: a relative path with a slash is treated as a
# named volume. Build at 30 GiB so the runner disk stays usable, then resize
# the virtual disk to 65 GiB. The guest grows the root filesystem on first boot.
RUN_ARGS=(
    --rm --privileged --pull=newer
    --security-opt label=type:unconfined_t
    -v "${OUT_DIR}/bib:/output"
    -v /var/lib/containers/storage:/var/lib/containers/storage
)
if [[ "${MODE}" == "ci" ]]; then
    RUN_ARGS+=(-v "${WORK}/config.toml:/config.toml:ro")
fi

sudo podman run "${RUN_ARGS[@]}" \
    --entrypoint image-builder \
    "${BUILDER_IMAGE}" \
    build qcow2 \
    --bootc-ref "${IMAGE_REF}" \
    --bootc-target-ref "${IMAGE_REF}" \
    --bootc-default-fs btrfs \
    --image-size "30 GiB" \
    --output-dir /output \
    "${BLUEPRINT_ARGS[@]}"

QCOW="$(sudo find "${OUT_DIR}/bib" -name '*.qcow2' | head -n 1)"
if [[ -z "${QCOW}" ]]; then
    echo "bootc-image-builder did not produce a qcow2" >&2
    sudo find "${OUT_DIR}/bib" -maxdepth 3 -print >&2 || true
    exit 1
fi

RAW_QCOW="${OUT_DIR}/strata-os-vm-${MODE}.qcow2"
sudo cp "${QCOW}" "${RAW_QCOW}"
sudo qemu-img resize "${RAW_QCOW}" 65G
# The builder leaves the backup GPT at the old end of the disk. Move it and
# grow the root filesystem so the 65 GiB virtual disk is actually usable.
bash scripts/grow-vm-disk.sh "${RAW_QCOW}"

if [[ "${MODE}" == "release" ]]; then
    VDI="${OUT_DIR}/strata-os-vm-ai-test.vdi"
    # Ubuntu qemu-img writes a dynamic VDI by default and rejects subformat=.
    sudo qemu-img convert -p -f qcow2 -O vdi "${RAW_QCOW}" "${VDI}"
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
