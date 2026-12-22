"""Small CPU neural network for next-app prediction and anomaly scoring."""

from __future__ import annotations

import math
from typing import Any, Sequence

FEATURE_SIZE = 16


def relu(value: float) -> float:
    return value if value > 0.0 else 0.0


def softmax(values: Sequence[float]) -> list[float]:
    if not values:
        return []
    peak = max(values)
    exps = [math.exp(value - peak) for value in values]
    total = sum(exps) or 1.0
    return [value / total for value in exps]


def _matvec(weights: Sequence[Sequence[float]], inputs: Sequence[float], bias: Sequence[float]) -> list[float]:
    outputs: list[float] = []
    for row, bias_value in zip(weights, bias):
        total = bias_value
        for weight, value in zip(row, inputs):
            total += weight * value
        outputs.append(total)
    return outputs


class HabitNetwork:
    def __init__(self, payload: dict[str, Any]) -> None:
        self.labels = list(payload["labels"])
        self.layers = payload["layers"]
        self.accuracy = float(payload.get("accuracy", 0.0))
        self.baseline = float(payload.get("baseline", 0.0))
        self.samples = int(payload.get("samples", 0))

    def forward(self, inputs: Sequence[float]) -> list[float]:
        activations = list(inputs)
        for layer in self.layers:
            raw = _matvec(layer["weights"], activations, layer["bias"])
            if layer.get("activation") == "relu":
                activations = [relu(value) for value in raw]
            elif layer.get("activation") == "softmax":
                activations = softmax(raw)
            else:
                activations = raw
        return activations

    def predict(self, inputs: Sequence[float]) -> tuple[str, float]:
        probs = self.forward(inputs)
        if not probs or not self.labels:
            return "unknown", 0.0
        index = max(range(len(probs)), key=lambda i: probs[i])
        return self.labels[index], float(probs[index])

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": "strata-habit-mlp",
            "version": 1,
            "labels": self.labels,
            "layers": self.layers,
            "accuracy": self.accuracy,
            "baseline": self.baseline,
            "samples": self.samples,
        }


def features_from_event(event: dict[str, Any], last_label: str, labels: Sequence[str]) -> list[float]:
    payload = event.get("payload") or {}
    hour = 0.0
    dow = 0.0
    stamp = str(event.get("time") or "")
    if "T" in stamp:
        try:
            hour = int(stamp.split("T", 1)[1][:2]) / 23.0
        except ValueError:
            hour = 0.0
    cpu = float(payload.get("cpu") or 0.0)
    mem = float(payload.get("mem") or 0.0)
    kind = str(event.get("kind") or "")
    values = [
        hour,
        dow,
        min(cpu, 1.0),
        min(mem, 1.0),
        1.0 if kind == "app_launch" else 0.0,
        1.0 if kind == "bar_command" else 0.0,
        1.0 if kind == "service_failure" else 0.0,
        1.0 if kind == "update_result" else 0.0,
    ]
    for label in list(labels)[:8]:
        values.append(1.0 if last_label == label else 0.0)
    while len(values) < FEATURE_SIZE:
        values.append(0.0)
    return values[:FEATURE_SIZE]


class _LCG:
    def __init__(self, seed: int) -> None:
        self.state = seed % 2147483647 or 1

    def next(self) -> float:
        self.state = (1103515245 * self.state + 12345) % 2147483648
        return self.state / 2147483648

    def normal(self) -> float:
        u1 = max(self.next(), 1e-12)
        u2 = self.next()
        return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)


def train_network(
    samples: list[tuple[list[float], int]],
    labels: list[str],
    *,
    hidden: int = 12,
    epochs: int = 40,
    learning_rate: float = 0.08,
    seed: int = 7,
) -> dict[str, Any]:
    if not samples or not labels:
        raise ValueError("training needs samples and labels")
    rng = _LCG(seed)
    sizes = [FEATURE_SIZE, hidden, len(labels)]
    layers: list[dict[str, Any]] = []
    for index in range(len(sizes) - 1):
        fan_in, fan_out = sizes[index], sizes[index + 1]
        scale = math.sqrt(2.0 / fan_in)
        weights = [[rng.normal() * scale for _ in range(fan_in)] for _ in range(fan_out)]
        bias = [0.0 for _ in range(fan_out)]
        activation = "softmax" if index == len(sizes) - 2 else "relu"
        layers.append({"weights": weights, "bias": bias, "activation": activation})

    for _ in range(epochs):
        for features, label_index in samples:
            activations = [features]
            preacts: list[list[float]] = []
            current = features
            for layer in layers:
                raw = _matvec(layer["weights"], current, layer["bias"])
                preacts.append(raw)
                if layer["activation"] == "relu":
                    current = [relu(value) for value in raw]
                elif layer["activation"] == "softmax":
                    current = softmax(raw)
                else:
                    current = raw
                activations.append(current)
            prediction = activations[-1]
            delta = [prediction[i] - (1.0 if i == label_index else 0.0) for i in range(len(prediction))]
            deltas = [[] for _ in layers]
            deltas[-1] = delta
            for layer_index in range(len(layers) - 2, -1, -1):
                next_layer = layers[layer_index + 1]
                current_delta = []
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

    return {"labels": labels, "layers": layers}
