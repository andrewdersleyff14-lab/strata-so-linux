"""Desktop helpers shared by strata-bar and the launch wrappers."""

from __future__ import annotations

from pathlib import Path
import os
import shutil
import subprocess
from typing import Iterable

from strata.bar_parser import DesktopApp


DESKTOP_DIRS = (
    Path("/usr/share/applications"),
    Path("/usr/local/share/applications"),
    Path.home() / ".local/share/applications",
    Path("/var/lib/flatpak/exports/share/applications"),
    Path.home() / ".local/share/flatpak/exports/share/applications",
)


def _parse_desktop_file(path: Path) -> DesktopApp | None:
    name = ""
    exec_line = ""
    keywords: list[str] = []
    hidden = False
    no_display = False
    in_entry = False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("[") and line.endswith("]"):
            in_entry = line == "[Desktop Entry]"
            continue
        if not in_entry or "=" not in line or line.startswith("#"):
            continue
        key, value = line.split("=", 1)
        if key == "Name" and not name:
            name = value
        elif key == "Exec":
            exec_line = value
        elif key == "Keywords":
            keywords.extend(part for part in value.split(";") if part)
        elif key == "Hidden" and value.lower() == "true":
            hidden = True
        elif key == "NoDisplay" and value.lower() == "true":
            no_display = True
        elif key == "Type" and value != "Application":
            return None

    if hidden or no_display or not name:
        return None
    return DesktopApp(
        desktop_id=path.stem,
        name=name,
        keywords=tuple(keywords),
        exec_line=exec_line,
        filename=path.name,
    )


def load_desktop_apps(directories: Iterable[Path] | None = None) -> list[DesktopApp]:
    apps: list[DesktopApp] = []
    seen: set[str] = set()
    for directory in directories or DESKTOP_DIRS:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.desktop")):
            app = _parse_desktop_file(path)
            if app is None or app.desktop_id in seen:
                continue
            seen.add(app.desktop_id)
            apps.append(app)
    return apps


def which_terminal() -> list[str]:
    for candidate in ("ptyxis", "kgx", "gnome-terminal", "xdg-terminal-exec"):
        path = shutil.which(candidate)
        if path:
            return [path]
    return ["xdg-terminal-exec"]


def launch_desktop(desktop_id: str) -> None:
    desktop_file = desktop_id if desktop_id.endswith(".desktop") else f"{desktop_id}.desktop"
    try:
        from strata_ai.session import session_environment

        env = session_environment()
    except Exception:
        env = os.environ.copy()
    gio = shutil.which("gio")
    if gio:
        subprocess.Popen([gio, "launch", desktop_file], start_new_session=True, env=env)
        return
    gtk_launch = shutil.which("gtk-launch")
    if gtk_launch:
        subprocess.Popen([gtk_launch, desktop_id], start_new_session=True, env=env)
        return
    raise RuntimeError(f"Could not launch {desktop_id}")


def run_detached(command: list[str]) -> None:
    subprocess.Popen(command, start_new_session=True)


def notify(title: str, body: str) -> None:
    sender = shutil.which("notify-send")
    if sender:
        subprocess.Popen([sender, title, body], start_new_session=True)


def home_dir() -> Path:
    return Path(os.path.expanduser("~"))
