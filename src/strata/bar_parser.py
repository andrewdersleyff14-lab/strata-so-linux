"""Plain-English and structured command parser for strata-bar."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Iterable, Sequence


@dataclass(frozen=True)
class DesktopApp:
    """An installed application that strata-bar can launch."""

    desktop_id: str
    name: str
    keywords: tuple[str, ...] = ()
    exec_line: str = ""
    filename: str = ""


@dataclass(frozen=True)
class ParsedCommand:
    """Result of parsing one strata-bar query."""

    action: str
    argument: str | None = None
    label: str = ""
    raw: str = ""
    desktop_id: str | None = None
    suggestions: tuple[str, ...] = field(default_factory=tuple)


# Canonical actions and the phrases that trigger them.
_ALIASES: dict[str, tuple[str, ...]] = {
    "open_files": (
        "open files",
        "files",
        "open file manager",
        "file manager",
        "open nautilus",
    ),
    "open_terminal": (
        "open terminal",
        "terminal",
        "open console",
        "console",
        "open ptyxis",
    ),
    "open_permissions": (
        "open permissions",
        "permissions",
        "open flatseal",
        "flatseal",
        "app permissions",
    ),
    "open_snapshots": (
        "open snapshots",
        "snapshots",
        "open snapshot",
        "system snapshots",
    ),
    "check_updates": (
        "check for updates",
        "check updates",
        "updates",
        "update",
        "update system",
        "check update",
    ),
    "rollback": (
        "rollback system",
        "rollback",
        "roll back",
        "roll back system",
        "undo update",
    ),
    "lock_screen": (
        "lock screen",
        "lock",
        "lock the screen",
    ),
    "open_bottles": (
        "open windows apps",
        "windows apps",
        "open bottles",
        "bottles",
        "windows applications",
        "run windows apps",
    ),
    "open_steam": (
        "open steam",
        "steam",
        "open games",
        "games",
    ),
    "open_shield": (
        "open antivirus",
        "antivirus",
        "open strata shield",
        "strata shield",
        "open shield",
    ),
    "scan_downloads": (
        "scan downloads",
        "scan download folder",
        "quick scan",
    ),
    "open_office": (
        "open word",
        "word",
        "open excel",
        "excel",
        "open office",
        "office",
        "open onlyoffice",
        "open powerpoint",
        "powerpoint",
    ),
    "open_mail": (
        "open mail",
        "mail",
        "open outlook",
        "outlook",
        "open email",
        "email",
        "open thunderbird",
        "open calendar",
        "calendar",
    ),
    "open_pdf": (
        "open pdf",
        "pdf",
        "open papers",
        "pdf reader",
    ),
    "merge_pdf": (
        "merge pdf",
        "merge pdfs",
        "split pdf",
        "open pdf arranger",
        "pdf arranger",
    ),
    "open_ai": (
        "open ai",
        "strata ai",
        "ai settings",
        "open assistant",
    ),
    "open_learn": (
        "open learning",
        "strata learning",
        "what have you learned",
        "learning",
    ),
    "stop_ai": (
        "stop ai",
        "stop the ai",
        "halt ai",
    ),
}

_LABELS: dict[str, str] = {
    "open_files": "Open Files",
    "open_terminal": "Open Terminal",
    "open_permissions": "Open Permissions",
    "open_snapshots": "Open Snapshots",
    "check_updates": "Check for updates",
    "rollback": "Roll back system",
    "lock_screen": "Lock screen",
    "open_bottles": "Open Windows apps",
    "open_steam": "Open Steam",
    "open_shield": "Open Strata Shield",
    "scan_downloads": "Scan Downloads",
    "open_office": "Open Office",
    "open_mail": "Open Mail",
    "open_pdf": "Open PDF",
    "merge_pdf": "Merge PDF",
    "open_ai": "Open Strata AI",
    "open_learn": "Open Strata Learning",
    "stop_ai": "Stop AI now",
    "ask_assistant": "Ask the assistant",
    "create_folder": "Create folder",
    "new_note": "New note",
    "launch_app": "Launch app",
    "unknown": "No matching command",
    "empty": "Type a command",
}

_CREATE_FOLDER = re.compile(
    r"^(?:create|make|new)\s+(?:a\s+)?folder(?:\s+(?:named|called))?\s+(.+)$",
    re.IGNORECASE,
)
_NEW_NOTE = re.compile(
    r"^(?:new|create|make)\s+(?:a\s+)?note(?:\s+(?:titled|called|named))?\s+(.+)$",
    re.IGNORECASE,
)
_LAUNCH_PREFIX = re.compile(r"^(?:launch|open|start|run)\s+(.+)$")


def normalize(text: str) -> str:
    """Lowercase, strip, and collapse internal whitespace."""
    return " ".join((text or "").strip().lower().split())


def _alias_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for action, phrases in _ALIASES.items():
        for phrase in phrases:
            lookup[phrase] = action
    return lookup


_ALIAS_LOOKUP = _alias_lookup()


def _clean_name(value: str) -> str:
    cleaned = value.strip().strip("\"'")
    cleaned = cleaned.replace("/", "-").replace("\\", "-")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def match_desktop_app(query: str, apps: Sequence[DesktopApp]) -> DesktopApp | None:
    """Return the best desktop app match for a query, if any."""
    needle = normalize(query)
    if not needle or not apps:
        return None

    exact: list[DesktopApp] = []
    prefix: list[DesktopApp] = []
    partial: list[DesktopApp] = []

    for app in apps:
        names = {normalize(app.name), normalize(app.desktop_id), normalize(app.filename)}
        names.update(normalize(k) for k in app.keywords)
        names.discard("")
        if needle in names:
            exact.append(app)
            continue
        if any(name.startswith(needle) for name in names):
            prefix.append(app)
            continue
        if any(needle in name for name in names):
            partial.append(app)

    for group in (exact, prefix, partial):
        if group:
            return sorted(group, key=lambda item: item.name.lower())[0]
    return None


def suggest(query: str, apps: Sequence[DesktopApp] | None = None, limit: int = 14) -> list[ParsedCommand]:
    """Return command suggestions for a partial query."""
    needle = normalize(query)
    results: list[ParsedCommand] = []
    seen: set[str] = set()

    catalog = [
        ("open files", "open_files"),
        ("open terminal", "open_terminal"),
        ("open permissions", "open_permissions"),
        ("open snapshots", "open_snapshots"),
        ("check for updates", "check_updates"),
        ("rollback system", "rollback"),
        ("lock screen", "lock_screen"),
        ("open windows apps", "open_bottles"),
        ("open steam", "open_steam"),
        ("open antivirus", "open_shield"),
        ("scan downloads", "scan_downloads"),
        ("open word", "open_office"),
        ("open excel", "open_office"),
        ("open office", "open_office"),
        ("open mail", "open_mail"),
        ("open outlook", "open_mail"),
        ("open pdf", "open_pdf"),
        ("merge pdf", "merge_pdf"),
        ("open ai", "open_ai"),
        ("open learning", "open_learn"),
        ("stop ai", "stop_ai"),
        ("ask ", "ask_assistant"),
        ("create folder ", "create_folder"),
        ("new note ", "new_note"),
    ]
    for phrase, action in catalog:
        if not needle or phrase.startswith(needle) or needle in phrase:
            key = action
            if key in seen:
                continue
            seen.add(key)
            results.append(
                ParsedCommand(
                    action=action,
                    label=_LABELS[action],
                    raw=phrase.strip(),
                )
            )

    if apps:
        for app in apps:
            hay = normalize(app.name)
            if needle and needle not in hay and not hay.startswith(needle):
                continue
            if not needle and len(results) >= limit:
                break
            results.append(
                ParsedCommand(
                    action="launch_app",
                    argument=app.name,
                    label=app.name,
                    raw=app.name,
                    desktop_id=app.desktop_id,
                )
            )
            if len(results) >= limit:
                break

    return results[:limit]


def parse_command(text: str, apps: Sequence[DesktopApp] | None = None) -> ParsedCommand:
    """Parse a plain-English or structured strata-bar command."""
    raw = text or ""
    normalized = normalize(raw)
    app_list: Sequence[DesktopApp] = apps or ()

    if not normalized:
        return ParsedCommand(action="empty", label=_LABELS["empty"], raw=raw)

    if normalized.startswith("ask ") and len(normalized) > 4:
        question = " ".join((raw or "").strip().split())[4:].strip()
        return ParsedCommand(
            action="ask_assistant",
            argument=question,
            label=f"Ask the assistant: {question}",
            raw=raw,
        )

    if normalized in _ALIAS_LOOKUP:
        action = _ALIAS_LOOKUP[normalized]
        return ParsedCommand(action=action, label=_LABELS[action], raw=raw)

    collapsed = " ".join((raw or "").strip().split())
    folder_match = _CREATE_FOLDER.match(collapsed)
    if folder_match:
        name = _clean_name(folder_match.group(1))
        if not name:
            return ParsedCommand(
                action="unknown",
                label="Folder name is required",
                raw=raw,
            )
        return ParsedCommand(
            action="create_folder",
            argument=name,
            label=f"Create folder {name}",
            raw=raw,
        )

    note_match = _NEW_NOTE.match(collapsed)
    if note_match:
        title = _clean_name(note_match.group(1))
        if not title:
            return ParsedCommand(
                action="unknown",
                label="Note title is required",
                raw=raw,
            )
        return ParsedCommand(
            action="new_note",
            argument=title,
            label=f"New note {title}",
            raw=raw,
        )

    launch_match = _LAUNCH_PREFIX.match(normalized)
    launch_query = launch_match.group(1) if launch_match else normalized

    # Structured leftovers such as "open files please" should still hit aliases
    # after the prefix is removed.
    if launch_query in _ALIAS_LOOKUP:
        action = _ALIAS_LOOKUP[launch_query]
        return ParsedCommand(action=action, label=_LABELS[action], raw=raw)

    app = match_desktop_app(launch_query, app_list)
    if app is not None:
        return ParsedCommand(
            action="launch_app",
            argument=app.name,
            label=f"Launch {app.name}",
            raw=raw,
            desktop_id=app.desktop_id,
        )

    if launch_match:
        return ParsedCommand(
            action="launch_app",
            argument=launch_query,
            label=f"Launch {launch_query}",
            raw=raw,
        )

    return ParsedCommand(
        action="unknown",
        label=_LABELS["unknown"],
        raw=raw,
        suggestions=tuple(item.label for item in suggest(normalized, app_list)),
    )


def known_phrases() -> Iterable[str]:
    """Yield every built-in phrase the parser accepts."""
    for phrases in _ALIASES.values():
        yield from phrases
