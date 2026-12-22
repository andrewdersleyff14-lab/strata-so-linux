#!/bin/bash
# Install the small set of packages Strata needs on top of silverblue-main.
set -ouex pipefail

# silverblue-main stopped bundling Firefox after the Fedora Remix switch
# (ublue-os/main notice, 2026-12-14). Strata needs a browser for Grok Bot.
PACKAGES=(
    firefox
    python3
    python3-gobject
    gtk4
    libadwaita
    gnome-text-editor
    flatpak
    steam-devices
    mokutil
    openssl
    jq
    git-core
    libsecret
    ydotool
    gnome-screenshot
    gnome-initial-setup
    cloud-utils-growpart
    at-spi2-core
)

# dash-to-dock gives the bottom dock. Install if the RPM exists in the repos.
if dnf5 -q list --available gnome-shell-extension-dash-to-dock >/dev/null 2>&1 \
    || dnf -q list available gnome-shell-extension-dash-to-dock >/dev/null 2>&1; then
    PACKAGES+=(gnome-shell-extension-dash-to-dock)
fi

if command -v dnf5 >/dev/null 2>&1; then
    dnf5 install -y "${PACKAGES[@]}"
else
    dnf install -y "${PACKAGES[@]}"
fi

# Confirm the browser and GTK bindings landed.
rpm -q firefox python3-gobject gtk4 libadwaita steam-devices
