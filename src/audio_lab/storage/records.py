"""Reproducible measurement records: raw PCM, JSON and a SQLite index.

The raw format is interleaved little-endian signed 32-bit PCM.  Float samples
are converted with a symmetric full-scale factor of 2**31-1; the conversion is
explicit in the record metadata.  Results are never recomputed implicitly: a
stored record references the PCM and the exact parameters used.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from dataclasses import asdict, dataclass, is_dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

_INT32_MAX = 2**31 - 1
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]+$")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_safe(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    if is_dataclass(value) and not isinstance(value, type):
        return _json_safe(asdict(value))
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    if isinstance(value, float):
        # Python's JSON encoder writes Infinity/NaN; keep this explicit rather
        # than silently converting a valid limit result to null.
        return value
    return str(value)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_pcm32(
    path: str | Path,
    samples: np.ndarray,
) -> dict[str, Any]:
    """Write normalized float samples as interleaved little-endian int32 PCM.

    Accepted shapes are ``(frames,)`` and ``(frames, channels)``.  Samples are
    clipped to [-1, 1] and rounded with the symmetric full-scale factor
    ``2**31 - 1``.  The returned metadata records this convention.
    """
    data = np.asarray(samples, dtype=np.float64)
    if data.ndim not in (1, 2) or data.size == 0:
        raise ValueError("samples must be a non-empty 1-D or 2-D array")
    clipped = int(np.count_nonzero((data < -1.0) | (data > 1.0)))
    scaled = np.clip(data, -1.0, 1.0) * float(_INT32_MAX)
    codes = np.rint(scaled).astype("<i4")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    codes.tofile(target)
    return {
        "file": target.name,
        "frames": int(codes.shape[0]),
        "channels": 1 if codes.ndim == 1 else int(codes.shape[1]),
        "dtype": "int32",
        "endianness": "little",
        "scale": _INT32_MAX,
        "clipped_samples": clipped,
        "bytes": int(target.stat().st_size),
        "sha256": _sha256_file(target),
    }


def read_pcm32(
    path: str | Path,
    *,
    channels: int = 1,
) -> np.ndarray:
    """Read interleaved int32 PCM and return normalized float64 samples."""
    channels = int(channels)
    if channels < 1:
        raise ValueError("channels must be >= 1")
    codes = np.fromfile(Path(path), dtype="<i4")
    if codes.size == 0:
        raise ValueError("PCM file is empty")
    if codes.size % channels != 0:
        raise ValueError("PCM length is not a whole number of frames")
    frames = codes.size // channels
    normalized = codes.astype(np.float64) / float(_INT32_MAX)
    data = normalized.reshape(frames, channels)
    return data[:, 0] if channels == 1 else data


@dataclass(frozen=True)
class MeasurementRecord:
    record_id: str
    kind: str
    fs: float
    channels: int
    results: dict[str, Any]
    metadata: dict[str, Any] | None = None
    created_utc: str = ""
    pcm_file: str | None = None
    pcm_sha256: str | None = None
    software_version: str = "0.1.0"

    def __post_init__(self) -> None:
        if not _SAFE_ID.match(self.record_id):
            raise ValueError("record_id may contain only letters, digits, '.', '_' and '-'")
        if not self.kind.strip():
            raise ValueError("kind must be non-empty")
        if not math.isfinite(float(self.fs)) or self.fs <= 0.0:
            raise ValueError("fs must be positive and finite")
        if int(self.channels) < 1:
            raise ValueError("channels must be >= 1")
        if not self.created_utc:
            object.__setattr__(self, "created_utc", _utc_now())

    def as_dict(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "kind": self.kind,
            "created_utc": self.created_utc,
            "fs": self.fs,
            "channels": self.channels,
            "pcm_file": self.pcm_file,
            "pcm_sha256": self.pcm_sha256,
            "software_version": self.software_version,
            "metadata": _json_safe(self.metadata or {}),
            "results": _json_safe(self.results),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "MeasurementRecord":
        return cls(
            record_id=str(payload["record_id"]),
            kind=str(payload["kind"]),
            fs=float(payload["fs"]),
            channels=int(payload["channels"]),
            results=dict(payload.get("results", {})),
            metadata=dict(payload.get("metadata", {})),
            created_utc=str(payload.get("created_utc", "")),
            pcm_file=payload.get("pcm_file"),
            pcm_sha256=payload.get("pcm_sha256"),
            software_version=str(payload.get("software_version", "0.1.0")),
        )


class MeasurementStore:
    """A directory of JSON records, raw PCM files and a SQLite index."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "index.sqlite3"
        self._init_index()

    def _init_index(self) -> None:
        with sqlite3.connect(self.index_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS measurements (
                    record_id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    created_utc TEXT NOT NULL,
                    fs REAL NOT NULL,
                    channels INTEGER NOT NULL,
                    pcm_file TEXT,
                    pcm_sha256 TEXT,
                    software_version TEXT NOT NULL,
                    results_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save(
        self,
        record: MeasurementRecord,
        pcm: np.ndarray | None = None,
        *,
        overwrite: bool = False,
    ) -> MeasurementRecord:
        json_path = self.root / f"{record.record_id}.json"
        if json_path.exists() and not overwrite:
            raise FileExistsError(f"record already exists: {json_path}")

        saved = record
        if pcm is not None:
            pcm_array = np.asarray(pcm)
            pcm_channels = 1 if pcm_array.ndim == 1 else int(pcm_array.shape[1])
            if int(record.channels) != pcm_channels:
                raise ValueError("record channels do not match the PCM shape")
            pcm_path = self.root / f"{record.record_id}.pcm32"
            pcm_meta = write_pcm32(pcm_path, pcm)
            saved = replace(
                saved,
                pcm_file=str(pcm_path.name),
                pcm_sha256=str(pcm_meta["sha256"]),
            )
            metadata = dict(saved.metadata or {})
            metadata["pcm"] = pcm_meta
            saved = replace(saved, metadata=metadata)

        payload = saved.as_dict()
        json_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=True),
            encoding="utf-8",
        )
        with sqlite3.connect(self.index_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO measurements
                (record_id, kind, created_utc, fs, channels, pcm_file, pcm_sha256,
                 software_version, results_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    saved.record_id,
                    saved.kind,
                    saved.created_utc,
                    saved.fs,
                    saved.channels,
                    saved.pcm_file,
                    saved.pcm_sha256,
                    saved.software_version,
                    json.dumps(_json_safe(saved.results), allow_nan=True),
                ),
            )
            conn.commit()
        return saved

    def load(self, record_id: str) -> MeasurementRecord:
        path = self.root / f"{record_id}.json"
        if not path.exists():
            raise FileNotFoundError(path)
        return MeasurementRecord.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def read_pcm(self, record: MeasurementRecord) -> np.ndarray | None:
        if record.pcm_file is None:
            return None
        return read_pcm32(self.root / record.pcm_file, channels=record.channels)

    def list_records(self, *, kind: str | None = None) -> list[dict[str, Any]]:
        query = (
            "SELECT record_id, kind, created_utc, fs, channels, pcm_file, "
            "pcm_sha256, software_version FROM measurements"
        )
        params: tuple[Any, ...] = ()
        if kind is not None:
            query += " WHERE kind = ?"
            params = (str(kind),)
        query += " ORDER BY created_utc, record_id"
        with sqlite3.connect(self.index_path) as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "record_id": row[0],
                "kind": row[1],
                "created_utc": row[2],
                "fs": row[3],
                "channels": row[4],
                "pcm_file": row[5],
                "pcm_sha256": row[6],
                "software_version": row[7],
            }
            for row in rows
        ]
