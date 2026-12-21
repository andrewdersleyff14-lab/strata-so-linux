#!/bin/bash
# Pre-configure Flathub and preinstall Strata's Flatpak apps when the
# build environment has network access. First boot retries anything missing.
set -ouex pipefail

FLATPAKS=(
    com.github.tchx84.Flatseal
    com.usebottles.bottles
    com.valvesoftware.Steam
    org.onlyoffice.desktopeditors
    org.mozilla.thunderbird
    org.gnome.Papers
    com.github.jeromerobert.pdfarranger
)

install -d /var/lib/flatpak /usr/share/strata
printf '%s\n' "${FLATPAKS[@]}" > /usr/share/strata/system-flatpaks.list

if ! command -v flatpak >/dev/null 2>&1; then
    echo "flatpak is not installed; first-boot setup will retry." >&2
    exit 0
fi

# Flathub, system-wide, so every user sees the same apps.
flatpak remote-add --system --if-not-exists flathub \
    https://dl.flathub.org/repo/flathub.flatpakrepo || true

# Fedora's filtered remote can hide Flathub apps. Prefer full Flathub.
if flatpak remotes --system --columns=NAME | grep -qx fedora; then
    flatpak remote-modify --system --disable fedora || true
fi

preinstall_ok=1
for app in "${FLATPAKS[@]}"; do
    if ! flatpak install --system --noninteractive --assumeyes flathub "${app}"; then
        echo "Could not preinstall ${app} during image build; first boot will retry." >&2
        preinstall_ok=0
    fi
done

if [[ "${preinstall_ok}" -eq 1 ]]; then
    mkdir -p /usr/share/strata
    touch /usr/share/strata/flatpaks-preinstalled
fi
