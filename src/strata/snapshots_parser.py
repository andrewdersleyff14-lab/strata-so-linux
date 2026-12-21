"""Parse bootc and rpm-ostree status into a deployment timeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from typing import Any, Mapping


@dataclass
class Deployment:
    """One OS deployment / snapshot."""

    role: str
    image: str = ""
    version: str = ""
    timestamp: str = ""
    digest: str = ""
    checksum: str = ""
    pinned: bool = False
    booted: bool = False
    staged: bool = False
    index: int | None = None
    source: str = ""

    def title(self) -> str:
        if self.version:
            return self.version
        if self.image:
            return self.image.rsplit("/", 1)[-1]
        if self.checksum:
            return self.checksum[:12]
        return "Unknown deployment"


@dataclass
class SystemStatus:
    """Normalized view of the current immutable OS state."""

    source: str
    deployments: list[Deployment] = field(default_factory=list)
    rollback_queued: bool = False
    booted_image: str = ""

    def booted(self) -> Deployment | None:
        for item in self.deployments:
            if item.booted or item.role == "booted":
                return item
        return None

    def staged(self) -> Deployment | None:
        for item in self.deployments:
            if item.staged or item.role == "staged":
                return item
        return None

    def rollback(self) -> Deployment | None:
        for item in self.deployments:
            if item.role == "rollback":
                return item
        return None


def _as_mapping(payload: Any) -> Mapping[str, Any]:
    if isinstance(payload, str):
        payload = json.loads(payload)
    if not isinstance(payload, Mapping):
        raise ValueError("status payload must be a JSON object")
    return payload


def _dig(mapping: Mapping[str, Any] | None, *keys: str) -> Any:
    current: Any = mapping
    for key in keys:
        if not isinstance(current, Mapping) or key not in current:
            return None
        current = current[key]
    return current


def _stringify_timestamp(value: Any) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(int(value), tz=timezone.utc).isoformat()
        except (OverflowError, OSError, ValueError):
            return str(value)
    return str(value)


def _image_from_bootc_entry(entry: Mapping[str, Any] | None) -> tuple[str, str, str, str]:
    if not entry:
        return "", "", "", ""
    image_status = entry.get("image") if isinstance(entry.get("image"), Mapping) else {}
    image_ref = ""
    image_obj = image_status.get("image") if isinstance(image_status, Mapping) else None
    if isinstance(image_obj, Mapping):
        image_ref = str(image_obj.get("image") or "")
    elif isinstance(image_obj, str):
        image_ref = image_obj
    version = str(image_status.get("version") or "") if isinstance(image_status, Mapping) else ""
    timestamp = _stringify_timestamp(
        image_status.get("timestamp") if isinstance(image_status, Mapping) else ""
    )
    digest = str(image_status.get("imageDigest") or image_status.get("digest") or "")
    if not digest:
        digest = str(_dig(entry, "ostree", "checksum") or "")
    return image_ref, version, timestamp, digest


def _deployment_from_bootc(entry: Mapping[str, Any] | None, role: str) -> Deployment | None:
    if not entry:
        return None
    image, version, timestamp, digest = _image_from_bootc_entry(entry)
    checksum = str(_dig(entry, "ostree", "checksum") or digest)
    return Deployment(
        role=role,
        image=image,
        version=version,
        timestamp=timestamp,
        digest=digest,
        checksum=checksum,
        pinned=bool(entry.get("pinned")),
        booted=role == "booted",
        staged=role == "staged",
        source="bootc",
    )


def parse_bootc_status(payload: Any) -> SystemStatus:
    """Parse `bootc status --format=json` output."""
    data = _as_mapping(payload)
    status = data.get("status") if isinstance(data.get("status"), Mapping) else data

    deployments: list[Deployment] = []
    booted = _deployment_from_bootc(status.get("booted"), "booted")
    staged = _deployment_from_bootc(status.get("staged"), "staged")
    rollback = _deployment_from_bootc(status.get("rollback"), "rollback")
    if staged:
        deployments.append(staged)
    if booted:
        deployments.append(booted)
    if rollback:
        deployments.append(rollback)

    others = status.get("other_deployments")
    if others is None:
        others = status.get("otherDeployments") or []
    if isinstance(others, list):
        for index, entry in enumerate(others):
            if isinstance(entry, Mapping):
                item = _deployment_from_bootc(entry, "other")
                if item:
                    item.index = index
                    deployments.append(item)

    rollback_queued = bool(
        status.get("rollbackQueued")
        if "rollbackQueued" in status
        else status.get("rollback_queued")
    )
    spec_image = _dig(data, "spec", "image", "image") or ""
    booted_image = booted.image if booted and booted.image else str(spec_image)
    return SystemStatus(
        source="bootc",
        deployments=deployments,
        rollback_queued=rollback_queued,
        booted_image=booted_image,
    )


def parse_rpm_ostree_status(payload: Any) -> SystemStatus:
    """Parse `rpm-ostree status --json` output."""
    data = _as_mapping(payload)
    raw_deployments = data.get("deployments")
    if not isinstance(raw_deployments, list):
        raise ValueError("rpm-ostree status is missing a deployments list")

    deployments: list[Deployment] = []
    booted_image = ""
    for index, entry in enumerate(raw_deployments):
        if not isinstance(entry, Mapping):
            continue
        booted = bool(entry.get("booted"))
        staged = bool(entry.get("staged"))
        if staged:
            role = "staged"
        elif booted:
            role = "booted"
        elif index == 1 or (deployments and deployments[-1].booted and not staged):
            role = "rollback"
        else:
            role = "other"

        image = str(
            entry.get("container-image-reference")
            or entry.get("origin")
            or entry.get("container-image-reference-digest")
            or ""
        )
        item = Deployment(
            role=role,
            image=image,
            version=str(entry.get("version") or ""),
            timestamp=_stringify_timestamp(entry.get("timestamp")),
            digest=str(
                entry.get("container-image-reference-digest")
                or entry.get("checksum")
                or ""
            ),
            checksum=str(entry.get("checksum") or ""),
            pinned=bool(entry.get("pinned")),
            booted=booted,
            staged=staged,
            index=index,
            source="rpm-ostree",
        )
        if booted and image:
            booted_image = image
        deployments.append(item)

    # If nothing was marked rollback, treat the first non-booted, non-staged
    # deployment as the rollback candidate.
    if not any(item.role == "rollback" for item in deployments):
        for item in deployments:
            if not item.booted and not item.staged:
                item.role = "rollback"
                break

    return SystemStatus(
        source="rpm-ostree",
        deployments=deployments,
        rollback_queued=False,
        booted_image=booted_image,
    )


def parse_status(payload: Any, source: str | None = None) -> SystemStatus:
    """Parse either bootc or rpm-ostree status JSON."""
    data = _as_mapping(payload)
    if source == "bootc" or (
        source is None and ("status" in data or data.get("kind") == "BootcHost")
    ):
        return parse_bootc_status(data)
    if source == "rpm-ostree" or (source is None and "deployments" in data):
        return parse_rpm_ostree_status(data)
    raise ValueError("unrecognized status payload")
