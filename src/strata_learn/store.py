"""Persist learner data and refuse to replace a better model with a worse one."""

from __future__ import annotations

import json
from typing import Any

from strata_learn.events import load_events, paused
from strata_learn.model import HabitNetwork, features_from_event, train_network
from strata_learn.paths import ensure_home, metrics_path, pause_path, weights_path


def _atomic_write(path, payload: dict[str, Any]) -> None:
    ensure_home()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


class LearnStore:
    def pause(self) -> None:
        ensure_home()
        pause_path().write_text("paused\n", encoding="utf-8")

    def resume(self) -> None:
        if pause_path().exists():
            pause_path().unlink()

    def erase(self) -> None:
        root = ensure_home()
        for child in list(root.iterdir()):
            if child.is_file():
                child.unlink()
            elif child.is_dir():
                for nested in child.rglob("*"):
                    if nested.is_file():
                        nested.unlink()

    def load_model(self) -> HabitNetwork | None:
        path = weights_path()
        if not path.is_file():
            return None
        return HabitNetwork(json.loads(path.read_text(encoding="utf-8")))

    def metrics(self) -> dict[str, Any]:
        path = metrics_path()
        if not path.is_file():
            return {"history": [], "samples": 0, "accuracy": 0.0, "baseline": 0.0}
        return json.loads(path.read_text(encoding="utf-8"))

    def _dataset(self) -> tuple[list[tuple[list[float], int]], list[str], list[str]]:
        events = [
            event
            for event in load_events()
            if event.get("kind") in {"app_launch", "app_focus", "bar_command"}
        ]
        counts: dict[str, int] = {}
        sequence: list[str] = []
        labeled_events: list[dict[str, Any]] = []
        for event in events:
            payload = event.get("payload") or {}
            label = str(payload.get("app") or payload.get("command") or event.get("kind"))
            counts[label] = counts.get(label, 0) + 1
            sequence.append(label)
            labeled_events.append(event)
        labels = [name for name, _count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:8]]
        labels = labels or ["unknown"]
        events = labeled_events
        samples: list[tuple[list[float], int]] = []
        last = ""
        for event, label in zip(events, sequence):
            if label not in labels:
                last = label
                continue
            samples.append((features_from_event(event, last, labels), labels.index(label)))
            last = label
        return samples, labels, sequence

    def baseline_accuracy(self, samples: list[tuple[list[float], int]], labels: list[str]) -> float:
        if not samples or not labels:
            return 0.0
        counts: dict[int, int] = {}
        for _features, label_index in samples:
            counts[label_index] = counts.get(label_index, 0) + 1
        majority = max(counts, key=counts.get)
        hits = sum(1 for _features, label_index in samples if label_index == majority)
        return hits / len(samples)

    def evaluate(self, model: HabitNetwork, samples: list[tuple[list[float], int]]) -> float:
        if not samples:
            return 0.0
        hits = 0
        for features, label_index in samples:
            predicted, _prob = model.predict(features)
            if predicted == model.labels[label_index]:
                hits += 1
        return hits / len(samples)

    def train(self, epochs: int = 30) -> dict[str, Any]:
        if paused():
            return {"ok": False, "reason": "Learning is paused."}
        samples, labels, sequence = self._dataset()
        if len(samples) < 4:
            return {"ok": False, "reason": "Need more app or command events before training.", "samples": len(samples)}
        split = max(1, int(len(samples) * 0.75))
        train_rows = samples[:split]
        holdout = samples[split:] or samples[-1:]
        payload = train_network(train_rows, labels, epochs=epochs)
        candidate = HabitNetwork({**payload, "accuracy": 0.0, "baseline": 0.0, "samples": len(samples)})
        accuracy = self.evaluate(candidate, holdout)
        baseline = self.baseline_accuracy(holdout, labels)
        candidate.accuracy = accuracy
        candidate.baseline = baseline
        candidate.samples = len(samples)
        current = self.load_model()
        saved_on_holdout = self.evaluate(current, holdout) if current is not None else None
        if saved_on_holdout is not None and accuracy + 1e-9 < saved_on_holdout:
            return {
                "ok": False,
                "reason": "New model was worse than the saved model, so the old weights were kept.",
                "new_accuracy": accuracy,
                "kept_accuracy": saved_on_holdout,
            }
        _atomic_write(weights_path(), candidate.to_dict())
        metrics = self.metrics()
        history = list(metrics.get("history") or [])
        history.append({"samples": len(samples), "accuracy": accuracy, "baseline": baseline})
        _atomic_write(
            metrics_path(),
            {
                "history": history[-50:],
                "samples": len(samples),
                "accuracy": accuracy,
                "baseline": baseline,
                "labels": labels,
            },
        )
        return {"ok": True, "accuracy": accuracy, "baseline": baseline, "samples": len(samples)}

    def predict_next(self) -> dict[str, Any]:
        model = self.load_model()
        samples, labels, sequence = self._dataset()
        if model is None or not samples:
            guess = sequence[-1] if sequence else "unknown"
            return {"ok": True, "prediction": guess, "confidence": 0.0, "source": "last-event"}
        features, _label = samples[-1]
        name, confidence = model.predict(features)
        return {"ok": True, "prediction": name, "confidence": confidence, "source": "neural-network"}

    def unusual(self) -> dict[str, Any]:
        events = load_events()
        failures = [event for event in events if event.get("kind") == "service_failure"]
        resources = [event for event in events if event.get("kind") == "resource_sample"]
        cpus = [float((event.get("payload") or {}).get("cpu") or 0) for event in resources]
        mems = [float((event.get("payload") or {}).get("mem") or 0) for event in resources]
        method = "fixed-fallback"
        high_load = [
            event
            for event in resources
            if float((event.get("payload") or {}).get("cpu") or 0) >= 0.9
            or float((event.get("payload") or {}).get("mem") or 0) >= 0.9
        ]
        if len(resources) >= 8:
            method = "learned-stats"
            cpu_mean = sum(cpus) / len(cpus)
            mem_mean = sum(mems) / len(mems)
            cpu_var = sum((value - cpu_mean) ** 2 for value in cpus) / len(cpus)
            mem_var = sum((value - mem_mean) ** 2 for value in mems) / len(mems)
            cpu_std = cpu_var ** 0.5
            mem_std = mem_var ** 0.5
            high_load = [
                event
                for event in resources
                if float((event.get("payload") or {}).get("cpu") or 0) > cpu_mean + 2.5 * max(cpu_std, 0.05)
                or float((event.get("payload") or {}).get("mem") or 0) > mem_mean + 2.5 * max(mem_std, 0.05)
            ]
        return {
            "ok": True,
            "method": method,
            "service_failures": len(failures),
            "high_load_samples": len(high_load),
            "unusual": bool(failures or high_load),
        }

    def inspect(self) -> dict[str, Any]:
        events = load_events()
        kinds: dict[str, int] = {}
        for event in events:
            kinds[event.get("kind", "unknown")] = kinds.get(event.get("kind", "unknown"), 0) + 1
        metrics = self.metrics()
        return {
            "paused": paused(),
            "events": len(events),
            "kinds": kinds,
            "metrics": metrics,
            "prediction": self.predict_next(),
            "unusual": self.unusual(),
            "note": "This is a small model of habits and system behaviour, not a chatbot.",
        }

    def context_for_ai(self) -> dict[str, Any]:
        data = self.inspect()
        return {
            "prediction": data["prediction"],
            "unusual": data["unusual"],
            "samples": data["metrics"].get("samples", 0),
            "accuracy": data["metrics"].get("accuracy", 0.0),
            "baseline": data["metrics"].get("baseline", 0.0),
        }
