# Strata OS build and helper recipes.
# Image tags verified 2026-12-21 — see image-versions.env.

set dotenv-load := false

fedora_version := "45"
base_image := "ghcr.io/ublue-os/silverblue-main:45"
nvidia_akmods := "ghcr.io/ublue-os/akmods-nvidia-open:main-45"
default_tag := "latest"
image_registry := "ghcr.io/andrewdersleyff14-lab"

# Show available recipes.
default:
    @just --list

# Validate scripts, Python, tests, workflows, Containerfiles, and dconf.
check:
    bash scripts/validate.sh

# Build one target: vm or nvidia.
build target="vm" tag=default_tag:
    #!/usr/bin/env bash
    set -euo pipefail
    target="{{target}}"
    tag="{{tag}}"
    if [[ "${target}" != "vm" && "${target}" != "nvidia" ]]; then
        echo "target must be vm or nvidia" >&2
        exit 1
    fi
    image="strata-os-${target}"
    file="Containerfile.${target}"
    podman build \
        --file "${file}" \
        --build-arg FEDORA_VERSION="{{fedora_version}}" \
        --build-arg BASE_IMAGE="{{base_image}}" \
        --build-arg IMAGE_NAME="${image}" \
        --build-arg IMAGE_REF="{{image_registry}}/${image}" \
        --build-arg IMAGE_TAG="${tag}" \
        --tag "${image}:${tag}" \
        .

# Build both image targets.
build-all tag=default_tag:
    just build vm {{tag}}
    just build nvidia {{tag}}

# Rebuild a target without cache.
rebuild target="vm" tag=default_tag:
    #!/usr/bin/env bash
    set -euo pipefail
    target="{{target}}"
    tag="{{tag}}"
    image="strata-os-${target}"
    podman build --no-cache \
        --file "Containerfile.${target}" \
        --build-arg IMAGE_NAME="${image}" \
        --build-arg IMAGE_REF="{{image_registry}}/${image}" \
        --build-arg IMAGE_TAG="${tag}" \
        --tag "${image}:${tag}" \
        .

# Show deployment status on an installed Strata system.
status:
    strata status

# Stage an OS update.
update:
    strata update

# Queue a rollback.
rollback:
    strata rollback

# Pin a deployment index (default: booted / 0).
pin index="0":
    strata pin {{index}}

# Remove local build tags.
clean:
    -podman rmi strata-os-vm:{{default_tag}} strata-os-nvidia:{{default_tag}}
