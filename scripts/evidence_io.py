"""Read the optional local evidence files without modifying the experiment."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class EvidenceBundle:
    metadata: dict = field(default_factory=dict)
    triage: dict = field(default_factory=dict)
    results: dict | None = None
    claims: dict | None = None
    waveform_count: int = 0
    read_errors: dict[str, str] = field(default_factory=dict)


def _scalar(value: str):
    # Keep unquoted identifiers such as 0001234 intact. A comment may follow
    # a quoted value or a one-line JSON array containing literal '#' signs.
    if value.startswith(('"', '[', '{')):
        try:
            parsed, end = json.JSONDecoder().raw_decode(value)
        except json.JSONDecodeError:
            pass  # Legacy YAML can contain unquoted items in flow sequences.
        else:
            if not value[end:].strip() or value[end:].lstrip().startswith('#'):
                return parsed
    quoted = re.fullmatch(r"'((?:[^']|'')*)'\s*(?:#.*)?", value)
    if quoted:
        return quoted[1].replace("''", "'")
    return re.split(r"(?:^|\s)#", value, maxsplit=1)[0].strip()


def parse_metadata(text: str) -> dict:
    """Accept a JSON object or top-level YAML keys with single-line values."""
    if text.lstrip().startswith('{'):
        return json.loads(text)
    data = {}
    for line in text.splitlines():
        if not line or line.startswith((' ', '\t', '#', '-')):
            continue
        key, sep, value = line.partition(':')
        if sep:
            data[key.strip()] = _scalar(value.strip())
    return data


def read_bundle(root: Path) -> EvidenceBundle:
    bundle = EvidenceBundle()

    def read(name: str, parse=json.loads):
        path = root / name
        if not path.exists():
            return None
        try:
            value = parse(path.read_text(encoding='utf-8-sig'))
            if not isinstance(value, dict):
                if name == 'results.json':
                    return None  # Older projects also use a bare list of results.
                raise ValueError('需要一个对象')
            return value
        except (OSError, ValueError) as exc:
            bundle.read_errors[name] = str(exc)
            return None

    bundle.metadata = read('experiment.yaml', parse_metadata) or {}
    bundle.triage = read('triage.json') or {}
    results = read('results.json')
    # A project may already have its own results file. Only opt into the
    # structured comparison when it declares the v1 case format.
    if results and type(results.get('version')) is int and results['version'] == 1 and 'cases' in results:
        bundle.results = results
        bundle.claims = read('claims.json')

    waves = root / 'waveforms'
    if waves.is_dir():
        bundle.waveform_count = sum(
            path.is_file() and path.suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp', '.svg'}
            for path in waves.iterdir()
        )
    return bundle
