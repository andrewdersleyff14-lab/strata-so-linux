# Strata OS — immutable bootc image
#
# Two targets share this file and the same customization layer:
#   vm      Intel/AMD/VM graphics + VirtualBox guest additions + spice-vdagent
#   nvidia  Pre-baked NVIDIA open drivers + Secure Boot MOK enrollment support
#
# Base tags verified 2026-12-21:
#   ghcr.io/ublue-os/silverblue-main:45          (also published as :latest)
#   ghcr.io/ublue-os/akmods-nvidia-open:main-45  (NVIDIA; silverblue-nvidia is retired)
#
# Build:
#   podman build --build-arg TARGET=vm     -t strata-os-vm:latest .
#   podman build --build-arg TARGET=nvidia -t strata-os-nvidia:latest .

ARG TARGET=vm
ARG FEDORA_VERSION=45
ARG BASE_IMAGE=ghcr.io/ublue-os/silverblue-main:45
ARG NVIDIA_AKMODS_IMAGE=ghcr.io/ublue-os/akmods-nvidia-open:main-45

FROM scratch AS ctx
COPY build_files /build_files
COPY system_files /system_files
COPY src /src

# NVIDIA driver RPMs and matching kernel RPMs. Referenced only by the nvidia
# target; the vm target never mounts this stage.
FROM ${NVIDIA_AKMODS_IMAGE} AS nvidia-akmods

FROM ${BASE_IMAGE}

ARG TARGET=vm
ARG FEDORA_VERSION=45
ARG IMAGE_NAME=strata-os-vm
ARG IMAGE_REF=ghcr.io/andrewdersleyff14-lab/strata-os-vm
ARG IMAGE_TAG=latest

LABEL org.opencontainers.image.title="Strata OS" \
      org.opencontainers.image.description="Immutable Strata OS desktop based on Universal Blue / Fedora Atomic" \
      org.opencontainers.image.vendor="Strata OS" \
      containers.bootc=1

# Shared Strata customization. The nvidia target also mounts akmods RPMs.
RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=bind,from=nvidia-akmods,source=/rpms,target=/tmp/akmods-rpms \
    --mount=type=bind,from=nvidia-akmods,source=/kernel-rpms,target=/tmp/kernel-rpms \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    TARGET="${TARGET}" \
    FEDORA_VERSION="${FEDORA_VERSION}" \
    IMAGE_NAME="${IMAGE_NAME}" \
    IMAGE_REF="${IMAGE_REF}" \
    IMAGE_TAG="${IMAGE_TAG}" \
    /ctx/build_files/build.sh

RUN bootc container lint
