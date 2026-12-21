"""Combine ClamAV signatures with the local neural-network risk score."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from strata_shield.clamav import ClamResult, scan_with_clamav
from strata_shield.nn_model import TIER_CLEAN, TIER_HIGH, TIER_SUSPICIOUS, RiskResult, ShieldNetwork


SKIP_NAMES = {".", ".."}
MAX_SCAN_FILES = 5000


@dataclass
class ScanFinding:
    path: str
    tier: str
    score: int
    reasons: list[str] = field(default_factory=list)
    clam: ClamResult | None = None
    neural: RiskResult | None = None

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "tier": self.tier,
            "score": self.score,
            "reasons": self.reasons,
            "clam_infected": bool(self.clam and self.clam.infected),
            "clam_signature": self.clam.signature if self.clam else "",
            "neural": self.neural.to_dict() if self.neural else None,
        }


def _combine(neural: RiskResult, clam: ClamResult) -> tuple[str, int, list[str]]:
    reasons = list(neural.reasons)
    score = neural.score
    tier = neural.tier
    if clam.infected:
        tier = TIER_HIGH
        score = max(score, 95)
        label = clam.signature or "known malware"
        reasons.insert(0, f"ClamAV matched signature {label}.")
    elif clam.available and not clam.definitions_present:
        reasons.append("ClamAV definitions are not downloaded yet, so this result uses the neural network only.")
    elif not clam.available:
        reasons.append("ClamAV is not available, so this result uses the neural network only.")
    return tier, score, reasons


def scan_file(path: str | Path, network: ShieldNetwork | None = None) -> ScanFinding:
    target = Path(path)
    model = network or ShieldNetwork.load()
    neural = model.score_file(target)
    clam = scan_with_clamav(target)
    tier, score, reasons = _combine(neural, clam)
    return ScanFinding(
        path=str(target),
        tier=tier,
        score=score,
        reasons=reasons,
        clam=clam,
        neural=neural,
    )


def iter_files(path: str | Path) -> list[Path]:
    target = Path(path).expanduser()
    if target.is_file():
        return [target]
    files: list[Path] = []
    if not target.is_dir():
        raise FileNotFoundError(f"No such file or folder: {target}")
    for item in sorted(target.rglob("*")):
        if item.is_file() and item.name not in SKIP_NAMES:
            files.append(item)
            if len(files) >= MAX_SCAN_FILES:
                break
    return files


def scan_path(path: str | Path) -> list[ScanFinding]:
    network = ShieldNetwork.load()
    return [scan_file(item, network) for item in iter_files(path)]


def summarize(findings: list[ScanFinding]) -> dict[str, int]:
    summary = {TIER_CLEAN: 0, TIER_SUSPICIOUS: 0, TIER_HIGH: 0}
    for finding in findings:
        summary[finding.tier] = summary.get(finding.tier, 0) + 1
    return summary
