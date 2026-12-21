"""Static file features used by the Strata Shield neural network."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import math
from pathlib import Path
import re
import stat


FEATURE_NAMES: tuple[str, ...] = (
    "entropy",
    "pe_header",
    "elf_header",
    "script_file",
    "double_extension",
    "high_risk_extension",
    "packer_ratio",
    "obfuscation_ratio",
    "shell_danger",
    "powershell_danger",
    "script_danger",
    "size_score",
    "executable_bit",
    "null_ratio",
    "nonprintable_ratio",
    "embedded_executable",
)

HIGH_RISK_EXTENSIONS = {
    ".exe",
    ".dll",
    ".bat",
    ".cmd",
    ".ps1",
    ".vbs",
    ".js",
    ".jse",
    ".scr",
    ".msi",
    ".com",
    ".pif",
    ".hta",
}

SCRIPT_EXTENSIONS = {
    ".sh",
    ".bash",
    ".ps1",
    ".bat",
    ".cmd",
    ".vbs",
    ".js",
    ".py",
    ".pl",
}

BENIGN_DOCUMENT_EXTENSIONS = {
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".txt",
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".odt",
}

PACKER_MARKERS = (
    b"UPX0",
    b"UPX1",
    b"UPX!",
    b" Themida",
    b".aspack",
    b"PEC2",
    b"PECompact",
    b"MPRESS1",
    b"FSG!",
)

SHELL_PATTERNS = (
    r"curl\s+[^\n|]*\|\s*(?:ba)?sh",
    r"wget\s+[^\n|]*\|\s*(?:ba)?sh",
    r"\bchmod\s+\+x\b",
    r"/dev/tcp/",
    r"\bnc\s+-[elp]",
    r"base64\s+-d",
    r"\beval\s+[\"'$]",
)

POWERSHELL_PATTERNS = (
    r"(?i)invoke-expression",
    r"(?i)\biex\b",
    r"(?i)frombase64string",
    r"(?i)downloadstring",
    r"(?i)encodedcommand",
    r"(?i)-enc\b",
    r"(?i)bypass\s+.*executionpolicy",
    r"(?i)new-object\s+net\.webclient",
    r"(?i)start-process",
)

SCRIPT_PATTERNS = (
    r"(?i)wscript\.shell",
    r"(?i)powershell(?:\.exe)?\s+-",
    r"(?i)cmd\.exe\s+/c",
    r"(?i)document\.write\s*\(\s*unescape",
    r"(?i)fromcharcode",
    r"(?i)eval\s*\(\s*atob",
)

MAX_READ_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class FeatureVector:
    """Normalized features plus the raw observations used for explanations."""

    values: tuple[float, ...]
    observations: dict[str, float | str | bool]

    def as_list(self) -> list[float]:
        return list(self.values)


def shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    counts = Counter(data)
    length = len(data)
    entropy = 0.0
    for count in counts.values():
        probability = count / length
        entropy -= probability * math.log2(probability)
    return entropy


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _ratio(count: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return count / total


def _pattern_score(text: str, patterns: tuple[str, ...]) -> float:
    if not text:
        return 0.0
    hits = sum(1 for pattern in patterns if re.search(pattern, text))
    return _clamp(hits / 3.0)


def _extensions(path: Path) -> list[str]:
    return [suffix.lower() for suffix in path.suffixes]


def extract_features(path: str | Path, data: bytes | None = None) -> FeatureVector:
    """Extract a fixed-length feature vector from a file path and its bytes."""
    file_path = Path(path)
    if data is None:
        with file_path.open("rb") as handle:
            data = handle.read(MAX_READ_BYTES)
        file_size = file_path.stat().st_size
        mode = file_path.stat().st_mode
    else:
        file_size = len(data)
        mode = 0
        if file_path.exists():
            file_size = file_path.stat().st_size
            mode = file_path.stat().st_mode

    sample = data[:MAX_READ_BYTES]
    entropy = shannon_entropy(sample)
    suffixes = _extensions(file_path)
    last_ext = suffixes[-1] if suffixes else ""
    earlier = suffixes[:-1]

    is_pe = sample.startswith(b"MZ")
    is_elf = sample.startswith(b"\x7fELF")
    script_file = last_ext in SCRIPT_EXTENSIONS or sample.startswith(b"#!")
    double_extension = bool(
        last_ext in HIGH_RISK_EXTENSIONS
        and any(ext in BENIGN_DOCUMENT_EXTENSIONS for ext in earlier)
    )
    high_risk_ext = last_ext in HIGH_RISK_EXTENSIONS

    packer_hits = sum(1 for marker in PACKER_MARKERS if marker.lower() in sample.lower())
    packer_ratio = _clamp((packer_hits / 2.0) + (0.35 if entropy >= 7.2 and (is_pe or is_elf) else 0.0))

    text = sample.decode("utf-8", errors="ignore")
    long_b64 = len(re.findall(r"[A-Za-z0-9+/]{80,}={0,2}", text))
    hex_blobs = len(re.findall(r"(?:\\x[0-9a-fA-F]{2}){16,}", text))
    obfuscation_ratio = _clamp((long_b64 + hex_blobs) / 3.0)

    shell_danger = _pattern_score(text, SHELL_PATTERNS)
    powershell_danger = _pattern_score(text, POWERSHELL_PATTERNS)
    script_danger = _pattern_score(text, SCRIPT_PATTERNS)

    size_score = _clamp(math.log2(file_size + 1) / 24.0)
    executable_bit = 1.0 if mode and (mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)) else 0.0
    null_ratio = _ratio(sample.count(0), len(sample))
    nonprintable = sum(1 for byte in sample if byte < 9 or (13 < byte < 32) or byte > 126)
    nonprintable_ratio = _ratio(nonprintable, len(sample))
    embedded_executable = 1.0 if (b"MZ" in sample[2:] or b"\x7fELF" in sample[4:]) and not (is_pe or is_elf) else 0.0

    values = (
        _clamp(entropy / 8.0),
        1.0 if is_pe else 0.0,
        1.0 if is_elf else 0.0,
        1.0 if script_file else 0.0,
        1.0 if double_extension else 0.0,
        1.0 if high_risk_ext else 0.0,
        packer_ratio,
        obfuscation_ratio,
        shell_danger,
        powershell_danger,
        script_danger,
        size_score,
        executable_bit,
        _clamp(null_ratio),
        _clamp(nonprintable_ratio),
        embedded_executable,
    )
    observations: dict[str, float | str | bool] = {
        "entropy": round(entropy, 3),
        "is_pe": is_pe,
        "is_elf": is_elf,
        "double_extension": double_extension,
        "high_risk_extension": high_risk_ext,
        "extension": last_ext,
        "packer_hits": packer_hits,
        "shell_danger": shell_danger,
        "powershell_danger": powershell_danger,
        "script_danger": script_danger,
        "obfuscation_ratio": obfuscation_ratio,
        "file_size": file_size,
    }
    return FeatureVector(values=values, observations=observations)
