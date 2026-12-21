#!/usr/bin/env python3
"""Unit tests for bootc and rpm-ostree status parsing."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from strata.snapshots_parser import (
    parse_bootc_status,
    parse_rpm_ostree_status,
    parse_status,
)


BOOTC_STATUS = {
    "apiVersion": "org.containers.bootc/v1",
    "kind": "BootcHost",
    "spec": {
        "image": {
            "image": "ghcr.io/example/strata-os-nvidia:latest",
            "transport": "registry",
        }
    },
    "status": {
        "staged": {
            "image": {
                "image": {
                    "image": "ghcr.io/example/strata-os-nvidia:latest",
                    "transport": "registry",
                },
                "version": "45.20261221.1",
                "timestamp": "2026-12-21T10:00:00Z",
                "imageDigest": "sha256:staged",
            },
            "pinned": False,
            "ostree": {"checksum": "aaa111"},
        },
        "booted": {
            "image": {
                "image": {
                    "image": "ghcr.io/example/strata-os-nvidia:latest",
                    "transport": "registry",
                },
                "version": "45.20261214.1",
                "timestamp": "2026-12-14T10:00:00Z",
                "imageDigest": "sha256:booted",
            },
            "pinned": True,
            "ostree": {"checksum": "bbb222"},
        },
        "rollback": {
            "image": {
                "image": {
                    "image": "ghcr.io/example/strata-os-nvidia:latest",
                    "transport": "registry",
                },
                "version": "45.20261207.1",
                "timestamp": "2026-12-07T10:00:00Z",
                "imageDigest": "sha256:rollback",
            },
            "pinned": False,
            "ostree": {"checksum": "ccc333"},
        },
        "rollbackQueued": False,
        "otherDeployments": [
            {
                "image": {
                    "image": {
                        "image": "ghcr.io/example/strata-os-nvidia:latest",
                        "transport": "registry",
                    },
                    "version": "45.20261130.1",
                    "timestamp": "2026-11-30T10:00:00Z",
                    "imageDigest": "sha256:pinned",
                },
                "pinned": True,
                "ostree": {"checksum": "ddd444"},
            }
        ],
    },
}

RPM_OSTREE_STATUS = {
    "deployments": [
        {
            "checksum": "aaa111",
            "version": "45.20261221.1",
            "timestamp": 1797847200,
            "booted": False,
            "staged": True,
            "pinned": False,
            "container-image-reference": "ostree-image-signed:docker://ghcr.io/example/strata-os-vm:latest",
        },
        {
            "checksum": "bbb222",
            "version": "45.20261214.1",
            "timestamp": 1797242400,
            "booted": True,
            "staged": False,
            "pinned": True,
            "container-image-reference": "ostree-image-signed:docker://ghcr.io/example/strata-os-vm:latest",
        },
        {
            "checksum": "ccc333",
            "version": "45.20261207.1",
            "timestamp": 1796637600,
            "booted": False,
            "staged": False,
            "pinned": False,
            "container-image-reference": "ostree-image-signed:docker://ghcr.io/example/strata-os-vm:latest",
        },
    ]
}


class SnapshotsParserTests(unittest.TestCase):
    def test_parse_bootc_status_timeline(self) -> None:
        status = parse_bootc_status(BOOTC_STATUS)
        self.assertEqual(status.source, "bootc")
        self.assertEqual(status.booted_image, "ghcr.io/example/strata-os-nvidia:latest")
        self.assertIsNotNone(status.booted())
        self.assertEqual(status.booted().version, "45.20261214.1")
        self.assertTrue(status.booted().pinned)
        self.assertEqual(status.staged().version, "45.20261221.1")
        self.assertEqual(status.rollback().checksum, "ccc333")
        self.assertFalse(status.rollback_queued)
        pinned_others = [item for item in status.deployments if item.role == "other"]
        self.assertEqual(len(pinned_others), 1)
        self.assertTrue(pinned_others[0].pinned)

    def test_parse_bootc_status_from_json_string(self) -> None:
        status = parse_bootc_status(json.dumps(BOOTC_STATUS))
        self.assertEqual(status.booted().checksum, "bbb222")

    def test_rollback_queued_snake_case(self) -> None:
        payload = json.loads(json.dumps(BOOTC_STATUS))
        del payload["status"]["rollbackQueued"]
        payload["status"]["rollback_queued"] = True
        status = parse_bootc_status(payload)
        self.assertTrue(status.rollback_queued)

    def test_parse_rpm_ostree_status(self) -> None:
        status = parse_rpm_ostree_status(RPM_OSTREE_STATUS)
        self.assertEqual(status.source, "rpm-ostree")
        self.assertEqual(len(status.deployments), 3)
        self.assertEqual(status.staged().version, "45.20261221.1")
        self.assertEqual(status.booted().index, 1)
        self.assertTrue(status.booted().pinned)
        self.assertEqual(status.rollback().checksum, "ccc333")
        self.assertTrue(status.booted().timestamp.endswith("+00:00") or "T" in status.booted().timestamp)

    def test_parse_status_autodetect(self) -> None:
        bootc = parse_status(BOOTC_STATUS)
        ostree = parse_status(RPM_OSTREE_STATUS)
        self.assertEqual(bootc.source, "bootc")
        self.assertEqual(ostree.source, "rpm-ostree")

    def test_rpm_ostree_requires_deployments(self) -> None:
        with self.assertRaises(ValueError):
            parse_rpm_ostree_status({"ok": True})

    def test_unrecognized_payload(self) -> None:
        with self.assertRaises(ValueError):
            parse_status({"hello": "world"})


if __name__ == "__main__":
    unittest.main()
