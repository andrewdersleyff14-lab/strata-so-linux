"""Lightweight on-device multilayer perceptron for Strata Shield.

The model is a feedforward network with ReLU hidden layers and a sigmoid
output. Inference uses only the Python standard library and a JSON weights
file, so it runs on CPU in VirtualBox and on real hardware.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any, Iterable, Sequence

from strata_shield.features import FEATURE_NAMES, FeatureVector, extract_features


DEFAULT_WEIGHTS_PATHS = (
    Path("/usr/share/strata-shield/weights.json"),
    Path(__file__).resolve().parent / "weights.json",
)

TIER_CLEAN = "Clean"
TIER_SUSPICIOUS = "Suspicious"
TIER_HIGH = "High Risk"


def relu(value: float) -> float:
    return value if value > 0.0 else 0.0


def sigmoid(value: float) -> float:
    if value >= 0:
        exp = math.exp(-value)
        return 1.0 / (1.0 + exp)
    exp = math.exp(value)
    return exp / (1.0 + exp)


def _matvec(weights: Sequence[Sequence[float]], inputs: Sequence[float], bias: Sequence[float]) -> list[float]:
    outputs: list[float] = []
    for row, bias_value in zip(weights, bias):
        total = bias_value
        for weight, value in zip(row, inputs):
            total += weight * value
        outputs.append(total)
    return outputs


@dataclass
class RiskResult:
    """Neural-network score for one file."""

    score: int
    tier: str
    probability: float
    reasons: list[str]
    features: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "tier": self.tier,
            "probability": self.probability,
            "reasons": self.reasons,
            "features": self.features,
        }


class ShieldNetwork:
    """Feedforward network loaded from exported JSON weights."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self.feature_names = tuple(payload.get("feature_names") or FEATURE_NAMES)
        self.layers = payload["layers"]
        self.suspicious_threshold = float(payload.get("suspicious_threshold", 0.40))
        self.high_threshold = float(payload.get("high_threshold", 0.70))
        if len(self.feature_names) != len(FEATURE_NAMES):
            raise ValueError("weights feature count does not match the extractor")

    @classmethod
    def load(cls, path: str | Path | None = None) -> "ShieldNetwork":
        candidates = [Path(path)] if path else list(DEFAULT_WEIGHTS_PATHS)
        for candidate in candidates:
            if candidate and candidate.is_file():
                payload = json.loads(candidate.read_text(encoding="utf-8"))
                return cls(payload)
        raise FileNotFoundError("Strata Shield weights.json was not found")

    def forward(self, inputs: Sequence[float]) -> float:
        activations = list(inputs)
        for layer in self.layers:
            raw = _matvec(layer["weights"], activations, layer["bias"])
            activation = layer.get("activation", "relu")
            if activation == "relu":
                activations = [relu(value) for value in raw]
            elif activation == "sigmoid":
                activations = [sigmoid(value) for value in raw]
            else:
                activations = raw
        return float(activations[0])

    def tier_for(self, probability: float) -> str:
        if probability >= self.high_threshold:
            return TIER_HIGH
        if probability >= self.suspicious_threshold:
            return TIER_SUSPICIOUS
        return TIER_CLEAN

    def explain(self, features: FeatureVector, probability: float) -> list[str]:
        observations = features.observations
        reasons: list[str] = []
        if observations.get("double_extension"):
            reasons.append("The filename uses a double extension such as .pdf.exe, a common disguise for a program.")
        if observations.get("high_risk_extension"):
            reasons.append(
                f"The file ends in {observations.get('extension')}, a Windows program or script type that can run code."
            )
        if observations.get("is_pe"):
            reasons.append("The file has a Windows PE/MZ header.")
        if observations.get("is_elf"):
            reasons.append("The file has a Linux ELF header.")
        entropy = float(observations.get("entropy") or 0.0)
        if entropy >= 7.2:
            reasons.append(f"Byte entropy is high ({entropy:.2f}), which often means packed or encrypted content.")
        if float(observations.get("packer_hits") or 0) > 0:
            reasons.append("Packer markers such as UPX were found in the file.")
        if float(observations.get("powershell_danger") or 0) > 0:
            reasons.append("PowerShell download or invoke patterns were found.")
        if float(observations.get("shell_danger") or 0) > 0:
            reasons.append("Shell patterns that download or evaluate remote code were found.")
        if float(observations.get("script_danger") or 0) > 0:
            reasons.append("Script patterns associated with obfuscated launchers were found.")
        if float(observations.get("obfuscation_ratio") or 0) >= 0.34:
            reasons.append("Long encoded blobs were found, which can hide the real payload.")
        if not reasons:
            if probability < self.suspicious_threshold:
                reasons.append("Static features look consistent with an ordinary document, program, or source file.")
            else:
                reasons.append("The neural network scored the combination of static features as unusual.")
        return reasons

    def score_features(self, features: FeatureVector) -> RiskResult:
        probability = self.forward(features.as_list())
        score = int(round(probability * 100))
        score = max(0, min(100, score))
        named = {name: round(value, 4) for name, value in zip(FEATURE_NAMES, features.values)}
        return RiskResult(
            score=score,
            tier=self.tier_for(probability),
            probability=probability,
            reasons=self.explain(features, probability),
            features=named,
        )

    def score_file(self, path: str | Path) -> RiskResult:
        return self.score_features(extract_features(path))


def score_path(path: str | Path, weights: str | Path | None = None) -> RiskResult:
    return ShieldNetwork.load(weights).score_file(path)


def train_network(
    samples: Iterable[tuple[Sequence[float], float]],
    *,
    hidden_sizes: tuple[int, ...] = (12, 8),
    epochs: int = 400,
    learning_rate: float = 0.08,
    seed: int = 20261221,
) -> dict[str, Any]:
    """Train a small MLP with deterministic initialization and return weights."""
    rows = [(list(features), float(label)) for features, label in samples]
    if not rows:
        raise ValueError("training requires at least one sample")

    rng = _LCG(seed)
    sizes = [len(FEATURE_NAMES), *hidden_sizes, 1]
    layers: list[dict[str, Any]] = []
    for index in range(len(sizes) - 1):
        fan_in = sizes[index]
        fan_out = sizes[index + 1]
        scale = math.sqrt(2.0 / fan_in)
        weights = [[rng.normal() * scale for _ in range(fan_in)] for _ in range(fan_out)]
        bias = [0.0 for _ in range(fan_out)]
        activation = "sigmoid" if index == len(sizes) - 2 else "relu"
        layers.append({"weights": weights, "bias": bias, "activation": activation})

    for _ in range(epochs):
        for features, label in rows:
            activations = [features]
            preacts: list[list[float]] = []
            current = features
            for layer in layers:
                raw = _matvec(layer["weights"], current, layer["bias"])
                preacts.append(raw)
                if layer["activation"] == "relu":
                    current = [relu(value) for value in raw]
                elif layer["activation"] == "sigmoid":
                    current = [sigmoid(value) for value in raw]
                else:
                    current = raw
                activations.append(current)

            prediction = activations[-1][0]
            delta = prediction - label
            deltas: list[list[float]] = [[] for _ in layers]
            deltas[-1] = [delta]  # sigmoid + BCE derivative simplifies to prediction - label

            for layer_index in range(len(layers) - 2, -1, -1):
                next_layer = layers[layer_index + 1]
                current_delta: list[float] = []
                for neuron in range(sizes[layer_index + 1]):
                    downstream = 0.0
                    for next_neuron, next_delta in enumerate(deltas[layer_index + 1]):
                        downstream += next_layer["weights"][next_neuron][neuron] * next_delta
                    if layers[layer_index]["activation"] == "relu" and preacts[layer_index][neuron] <= 0:
                        downstream = 0.0
                    current_delta.append(downstream)
                deltas[layer_index] = current_delta

            for layer_index, layer in enumerate(layers):
                inputs = activations[layer_index]
                for neuron, neuron_delta in enumerate(deltas[layer_index]):
                    for weight_index, input_value in enumerate(inputs):
                        layer["weights"][neuron][weight_index] -= learning_rate * neuron_delta * input_value
                    layer["bias"][neuron] -= learning_rate * neuron_delta

    return {
        "model": "strata-shield-mlp",
        "version": 1,
        "feature_names": list(FEATURE_NAMES),
        "hidden_sizes": list(hidden_sizes),
        "suspicious_threshold": 0.40,
        "high_threshold": 0.70,
        "layers": layers,
    }


class _LCG:
    """Tiny deterministic generator so training does not depend on random.seed quirks."""

    def __init__(self, seed: int) -> None:
        self.state = seed % 2147483647 or 1

    def next(self) -> float:
        self.state = (1103515245 * self.state + 12345) % 2147483648
        return self.state / 2147483648

    def normal(self) -> float:
        # Box-Muller transform from two uniform samples.
        u1 = max(self.next(), 1e-12)
        u2 = self.next()
        return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)
