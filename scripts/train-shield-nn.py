#!/usr/bin/env python3
"""Train and export the Strata Shield neural network from curated feature profiles.

The profiles are synthetic stand-ins for benign and malicious static traits.
They are not live malware samples. Re-run this script to regenerate
src/strata_shield/weights.json deterministically.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from strata_shield.features import FEATURE_NAMES
from strata_shield.nn_model import train_network


def profile(**overrides: float) -> list[float]:
    values = {name: 0.0 for name in FEATURE_NAMES}
    values.update(overrides)
    return [float(values[name]) for name in FEATURE_NAMES]


def training_rows() -> list[tuple[list[float], float]]:
    benign = [
        profile(entropy=0.45, size_score=0.20),  # plain text
        profile(entropy=0.50, script_file=1.0, size_score=0.25),  # ordinary source
        profile(entropy=0.55, size_score=0.40, nonprintable_ratio=0.05),  # PDF-like
        profile(entropy=0.35, size_score=0.15),  # notes
        profile(entropy=0.62, elf_header=1.0, executable_bit=1.0, size_score=0.55, nonprintable_ratio=0.40),
        profile(entropy=0.58, pe_header=1.0, high_risk_extension=1.0, size_score=0.60, nonprintable_ratio=0.35),
        profile(entropy=0.48, script_file=1.0, size_score=0.18),
        profile(entropy=0.52, size_score=0.30, null_ratio=0.02),
    ]
    malicious = [
        profile(
            entropy=0.96,
            pe_header=1.0,
            high_risk_extension=1.0,
            packer_ratio=0.9,
            size_score=0.7,
            nonprintable_ratio=0.7,
            executable_bit=1.0,
        ),
        profile(
            entropy=0.70,
            double_extension=1.0,
            high_risk_extension=1.0,
            pe_header=1.0,
            size_score=0.5,
        ),
        profile(
            entropy=0.60,
            script_file=1.0,
            high_risk_extension=1.0,
            powershell_danger=1.0,
            obfuscation_ratio=0.8,
        ),
        profile(
            entropy=0.58,
            script_file=1.0,
            shell_danger=1.0,
            obfuscation_ratio=0.5,
        ),
        profile(
            entropy=0.92,
            pe_header=1.0,
            packer_ratio=1.0,
            high_risk_extension=1.0,
            null_ratio=0.2,
        ),
        profile(
            entropy=0.66,
            script_file=1.0,
            script_danger=1.0,
            powershell_danger=0.7,
            high_risk_extension=1.0,
        ),
        profile(
            entropy=0.80,
            embedded_executable=1.0,
            double_extension=1.0,
            high_risk_extension=1.0,
        ),
        profile(
            entropy=0.74,
            elf_header=1.0,
            packer_ratio=0.8,
            shell_danger=0.7,
            executable_bit=1.0,
        ),
    ]
    rows: list[tuple[list[float], float]] = []
    rows.extend((item, 0.0) for item in benign)
    rows.extend((item, 1.0) for item in malicious)
    return rows


def main() -> int:
    payload = train_network(training_rows())
    destination = ROOT / "src" / "strata_shield" / "weights.json"
    destination.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
