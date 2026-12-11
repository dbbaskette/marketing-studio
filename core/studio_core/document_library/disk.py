"""Small file and text helpers of the Document Library: whole writes, bounded reads, marks
that tell one state of a file from the next, and the plain names and types a record uses.

`_atomic`, `_json` and `_mark` are called as `disk._atomic(...)` (and so on) by the rest of
the library, so a test that patches one here sees every call."""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from .terms import CHANGED, ENDING, LIMITS, MISSING, RECORD_LIMIT, TYPES, LibraryError


def _now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _atomic(path: Path, data: bytes) -> os.stat_result:
    """Write a file whole. Returns its stat as it was written: putting it in place keeps
    its inode, size and modified time."""
    pending = path.with_name(f'.{path.name}.pending-{secrets.token_hex(4)}')
    try:
        with open(pending, 'xb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            written = os.fstat(stream.fileno())
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)
    return written


def _mark(path) -> tuple | None:
    """What tells one state of a file or folder from the next without opening it, or None
    when nothing is there. A link is marked as the link it is. The last two are times."""
    try:
        seen = os.lstat(path)
    except OSError:
        return None
    return (seen.st_mode, seen.st_dev, seen.st_ino, seen.st_nlink, seen.st_size,
            seen.st_mtime_ns, seen.st_ctime_ns)


def _bounded(path: Path, limit: int) -> bytes:
    """A file's bytes, refused when it is a link, not a file, or larger than `limit`."""
    if path.is_symlink() or not path.is_file():
        raise LibraryError(MISSING)
    with open(path, 'rb') as stream:
        size = os.fstat(stream.fileno()).st_size
        if size > limit:
            raise LibraryError(CHANGED)
        data = stream.read(size + 1)
    if len(data) != size:
        raise LibraryError(CHANGED)
    return data


def _json(path: Path, limit: int = RECORD_LIMIT):
    try:
        return json.loads(_bounded(path, limit).decode('utf-8'))
    except (LibraryError, OSError, ValueError):
        return None


def _plain(value, limit: int) -> str | None:
    """Short printable text, or None."""
    if not isinstance(value, str):
        return None
    value = ' '.join(unicodedata.normalize('NFC', value).split())
    if not value or len(value) > limit or not all(c.isprintable() for c in value):
        return None
    return value


def _slug(value: str) -> str:
    plain = unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', plain).strip('-')[:40] or 'document'


def _ending(name: str) -> str:
    return Path(name).suffix.lower()


def _kept_name(ending: str) -> str:
    """The name an original is kept under in its revision's folder: never the name it was
    sent with, and its ending only when that is plain letters and digits."""
    return 'original' + (ending if ENDING.match(ending) else '')


def _original_limit(record: dict) -> int:
    """How large a revision's original may be read: a research bundle's own limit, else
    every other original's."""
    return LIMITS['research'] if record.get('kind') == 'research' else max(LIMITS['bytes'], LIMITS['text'])


def file_type(name) -> str:
    """What kind of file a name says it is, for a person: `PDF`, `PowerPoint`, `PNG file`."""
    ending = _ending(name) if isinstance(name, str) else ''
    if ending in TYPES:
        return TYPES[ending]
    return ending[1:].upper() + ' file' if ENDING.match(ending) else 'File'

