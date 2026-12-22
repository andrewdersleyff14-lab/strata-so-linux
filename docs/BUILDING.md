# Building Strata OS

Strata OS is an immutable [bootc](https://github.com/bootc-dev/bootc) image based on Universal Blue.

## Verified bases (2026-12-21)

| Role | Image | Notes |
| --- | --- | --- |
| Desktop base | `ghcr.io/ublue-os/silverblue-main:45` | Also published as `:latest` on 2026-12-21 |
| NVIDIA drivers | `ghcr.io/ublue-os/akmods-nvidia-open:main-45` | `silverblue-nvidia` was retired on 2026-11-07 |
| ISO builder | [Titanoboa](https://github.com/ublue-os/titanoboa) | Universal Blue's current live-ISO builder |

`bootc-image-builder` `anaconda-iso` is deprecated and currently fails on Fedora 45, so ISO builds use Titanoboa. Those live ISOs do not include an installer.

The VirtualBox test disk is built from the VM container with `scripts/build-vm-disk.sh`. That script uses `bootc-image-builder` to make a qcow2, resizes it to 65 GiB, and converts it to a dynamic VDI.

## Requirements

- Podman
- `just` (optional, recommended)
- Enough disk for a multi-gigabyte desktop image
- Network access to GHCR, Fedora repos, and Flathub

## Build the container images

```bash
just build vm
just build nvidia
```

Equivalent Podman commands:

```bash
podman build -f Containerfile.vm -t strata-os-vm:latest .
podman build -f Containerfile.nvidia -t strata-os-nvidia:latest .
```

Both targets run the same Strata customization layer, including Strata Shield (`clamav`, `clamav-freshclam`, `clamd`, and the local neural-network scorer) and the Flathub apps ONLYOFFICE, Thunderbird, Papers, and PDF Arranger. The VM target adds VirtualBox guest additions and `spice-vdagent`. The NVIDIA target replaces the kernel with the matching akmods kernel when needed, installs NVIDIA open drivers, and rebuilds the initramfs.

Retrain the Shield network with:

```bash
python3 scripts/train-shield-nn.py
```

## Validate without building an image

```bash
bash scripts/validate.sh
```

## Publish

GitHub Actions workflow `build-image.yml` builds both images on pushes to `main` and weekly, then pushes:

- `ghcr.io/andrewdersleyff14-lab/strata-os-vm:latest`
- `ghcr.io/andrewdersleyff14-lab/strata-os-nvidia:latest`

`build-iso.yml` turns those images into `strata-os-vm.iso` and `strata-os-nvidia.iso`.
