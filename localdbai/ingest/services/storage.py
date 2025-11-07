import hashlib
import shutil
from pathlib import Path
from typing import Iterable

from django.conf import settings


def ensure_storage_dirs() -> None:
    (settings.BASE_DIR / "media" / "databases").mkdir(parents=True, exist_ok=True)
    Path(settings.EMBEDDING_STORAGE_PATH).mkdir(parents=True, exist_ok=True)


def compute_checksum(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    sha256 = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def write_uploaded_file(dest: Path, file_obj) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    size = 0
    with dest.open("wb") as target:
        for chunk in _iter_file_chunks(file_obj):
            target.write(chunk)
            size += len(chunk)
    return size


def _iter_file_chunks(file_obj, chunk_size: int = 64 * 1024) -> Iterable[bytes]:
    if hasattr(file_obj, "chunks"):
        yield from file_obj.chunks()
    else:
        while True:
            data = file_obj.read(chunk_size)
            if not data:
                break
            yield data


def copy_sqlite_file(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)

