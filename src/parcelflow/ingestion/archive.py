from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from shutil import copyfile

from parcelflow.domain.hashing import sha256_bytes


@dataclass(frozen=True)
class ArchiveResult:
    source_file_hash: str
    archive_path: Path
    already_existed: bool


def archive_source(source_path: Path, archive_directory: Path) -> ArchiveResult:
    """Store one immutable copy per byte-identical input payload."""
    payload = source_path.read_bytes()
    source_hash = sha256_bytes(payload)
    archive_directory.mkdir(parents=True, exist_ok=True)
    destination = archive_directory / f"{source_hash}{source_path.suffix.lower()}"
    already_existed = destination.exists()
    if not already_existed:
        copyfile(source_path, destination)
    return ArchiveResult(source_hash, destination, already_existed)

