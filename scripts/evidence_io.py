"""Read local v2 experiment evidence files without modifying the experiment."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class EvidenceBundle:
    metadata: dict = field(default_factory=dict)
    plan: dict | None = None
    triage: dict = field(default_factory=dict)
    findings: dict | None = None
    results: dict | None = None
    claims: dict | None = None
    waveform_count: int = 0
    read_errors: dict[str, str] = field(default_factory=dict)


def _read_json(path: Path, errors: dict[str, str], name: str) -> dict | None:
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(value, dict):
            raise ValueError("需要一个 JSON 对象")
        return value
    except (OSError, ValueError) as exc:
        errors[name] = str(exc)
        return None


def read_bundle(root: Path) -> EvidenceBundle:
    bundle = EvidenceBundle()
    bundle.metadata = _read_json(root / "experiment.json", bundle.read_errors, "experiment.json") or {}
    bundle.plan = _read_json(root / "plan.json", bundle.read_errors, "plan.json")
    bundle.triage = _read_json(root / "triage.json", bundle.read_errors, "triage.json") or {}
    bundle.findings = _read_json(root / "findings.json", bundle.read_errors, "findings.json")
    results = _read_json(root / "results.json", bundle.read_errors, "results.json")
    if results and type(results.get("version")) is int and results["version"] == 2 and "cases" in results:
        bundle.results = results
        bundle.claims = _read_json(root / "claims.json", bundle.read_errors, "claims.json")

    waves = root / "waveforms"
    if waves.is_dir():
        bundle.waveform_count = sum(
            path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".svg"}
            for path in waves.iterdir()
        )
    return bundle
