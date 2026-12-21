"""Launch helpers for Strata desktop actions."""

from __future__ import annotations

import shutil
import subprocess

from strata.desktop import launch_desktop, run_detached


def _flatpak_run(app_id: str) -> None:
    flatpak = shutil.which("flatpak")
    if not flatpak:
        raise RuntimeError("Flatpak is not installed")
    run_detached([flatpak, "run", app_id])


def ensure_flatpak(app_id: str) -> None:
    flatpak = shutil.which("flatpak")
    if not flatpak:
        raise RuntimeError("Flatpak is not installed")
    probe = subprocess.run(
        [flatpak, "info", "--system", app_id],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if probe.returncode == 0:
        return
    user_probe = subprocess.run(
        [flatpak, "info", "--user", app_id],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if user_probe.returncode == 0:
        return
    subprocess.run(
        ["pkexec", flatpak, "install", "--system", "--noninteractive", "-y", "flathub", app_id],
        check=True,
    )


def open_files(path: str | None = None) -> None:
    nautilus = shutil.which("nautilus")
    if nautilus:
        run_detached([nautilus, path] if path else [nautilus])
        return
    launch_desktop("org.gnome.Nautilus")


def open_permissions() -> None:
    ensure_flatpak("com.github.tchx84.Flatseal")
    _flatpak_run("com.github.tchx84.Flatseal")


def open_bottles() -> None:
    ensure_flatpak("com.usebottles.bottles")
    _flatpak_run("com.usebottles.bottles")


def open_steam() -> None:
    ensure_flatpak("com.valvesoftware.Steam")
    _flatpak_run("com.valvesoftware.Steam")


def open_office() -> None:
    ensure_flatpak("org.onlyoffice.desktopeditors")
    _flatpak_run("org.onlyoffice.desktopeditors")


def open_mail() -> None:
    ensure_flatpak("org.mozilla.thunderbird")
    _flatpak_run("org.mozilla.thunderbird")


def open_pdf() -> None:
    ensure_flatpak("org.gnome.Papers")
    _flatpak_run("org.gnome.Papers")


def open_pdf_arranger() -> None:
    ensure_flatpak("com.github.jeromerobert.pdfarranger")
    _flatpak_run("com.github.jeromerobert.pdfarranger")


def open_snapshots() -> None:
    run_detached(["strata-snapshots"])


def open_grok_bot() -> None:
    url = "https://grok.com"
    firefox = shutil.which("firefox")
    chromium_candidates = (
        "chromium",
        "chromium-browser",
        "google-chrome",
        "google-chrome-stable",
        "brave-browser",
    )
    for name in chromium_candidates:
        binary = shutil.which(name)
        if binary:
            run_detached([binary, f"--app={url}"])
            return
    if firefox:
        # Firefox has no Chromium-style --app flag; a dedicated window is the
        # closest standalone mode the preinstalled browser supports.
        run_detached([firefox, "--new-window", url])
        return
    xdg = shutil.which("xdg-open")
    if xdg:
        run_detached([xdg, url])
        return
    raise RuntimeError("No browser is available to open Grok Bot")
