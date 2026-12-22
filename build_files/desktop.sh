#!/bin/bash
# Enable Strata desktop services and compile schemas if needed.
set -ouex pipefail

# First-boot Flatpak setup (Flathub + Flatseal, Bottles, Steam, Office,
# Mail, Papers, and PDF Arranger) if the image build could not preinstall them.
systemctl enable strata-flatpak-setup.service

# First boot of a preinstalled disk has no user yet. Keep GNOME Initial Setup
# available so the owner creates their own account. Do not add a default user.
if [[ -f /etc/gdm/custom.conf ]]; then
    if grep -q '^InitialSetupEnable=' /etc/gdm/custom.conf; then
        sed -i 's/^InitialSetupEnable=.*/InitialSetupEnable=True/' /etc/gdm/custom.conf
    fi
fi

# Grow the installed root filesystem to the virtual disk on first boot.
systemctl enable strata-grow-root.service

# Stage OS updates in the background. Previous deployments stay in GRUB.
systemctl enable bootc-fetch-apply-updates.timer || true
systemctl enable strata-update-notify.timer || true
systemctl --global enable strata-learn.timer || true
systemctl --global enable strata-learn-watch.service || true
systemctl --global enable strata-ai-indicator.service || true

# VirtualBox / SPICE helpers are enabled only on the vm target (vm.sh).

# Hide vendor welcome apps that fight the Strata first-run experience.
for desktop in \
    /usr/share/applications/gnome-tour.desktop \
    /usr/share/applications/org.gnome.Tour.desktop \
    /usr/share/applications/fedora-welcome.desktop
do
    if [[ -f "${desktop}" ]]; then
        if ! grep -q '^Hidden=' "${desktop}"; then
            echo 'Hidden=true' >> "${desktop}"
        else
            sed -i 's/^Hidden=.*/Hidden=true/' "${desktop}"
        fi
        if ! grep -q '^NoDisplay=' "${desktop}"; then
            echo 'NoDisplay=true' >> "${desktop}"
        fi
    fi
done
