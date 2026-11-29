"""Files readers attach to comments and replies (Kea 1.38).

What it does: stores each uploaded file once, by checksum, in an ``attachments/`` folder beside the comment log
(``data/feedback/attachments/`` for `kea serve`, ``projects/<name>/feedback/attachments/`` on a hub):

    attachments/<sha256>/<name>          the file, under the name it was first sent with
    attachments/<sha256>/REMOVED.json    the hub's owner removed it (kea hub attachment remove): the bytes are gone,
                                         the comment keeps its facts, and a download answers 410

The comment event names the file ({name, sha256, size, type}, store.clean_attachments); the bytes never go into the
log. On the agent's side `kea watch` / `kea list` copy every attached file into the same layout under
data/feedback/attachments/ (backend.Remote.fetch_attachments); that folder ignores itself in git: a file that is
used in the analysis is copied into data/raw/ with a README naming the thread (see the skill).

Rules: only the types in store.ATTACHMENT_TYPES (decided by the extension, checked against the file's first bytes
for png, pdf and xlsx; text types may hold no NUL byte); at most the configured size per file (default 10 MB);
the sha256 the browser sent must match (a browser on plain http
cannot compute one; the server then takes the file's own). Downloads always come as attachments (Content-Disposition: attachment,
X-Content-Type-Options: nosniff, a CSP that allows nothing), never shown inline, so an uploaded file can never run as
a page of the site.

Input: the raw request body (the browser sends the file itself, name and sha256 in headers).
Output: the folder above; :func:`download` builds the response.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from starlette.responses import FileResponse, JSONResponse, Response

from kea.feedback import store

REMOVED = "REMOVED.json"
SAFE_HEADERS = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox",
                "Cache-Control": "private, max-age=3600", "Referrer-Policy": "no-referrer"}
MAGIC = {".png": b"\x89PNG\r\n\x1a\n", ".pdf": b"%PDF-", ".xlsx": b"PK\x03\x04"}
TEXT_TYPES = (".csv", ".tsv", ".txt", ".json")


class AttachmentError(ValueError):
    """An upload that cannot be stored (status: the HTTP status to answer with)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def folder_of(root: Path, sha: str) -> Path:
    sha = str(sha or "").lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise AttachmentError("not a sha256", 404)
    return root / sha


def stored_file(root: Path, sha: str) -> Path | None:
    """The stored file of this checksum, or None (never stored, or removed)."""
    folder = folder_of(root, sha)
    if not folder.is_dir():
        return None
    files = sorted(path for path in folder.iterdir() if path.is_file() and path.name != REMOVED
                   and not path.name.endswith(".part"))
    return files[0] if files else None


def removed(root: Path, sha: str) -> dict | None:
    marker = folder_of(root, sha) / REMOVED
    if not marker.is_file():
        return None
    try:
        return json.loads(marker.read_text())
    except ValueError:
        return {}


def limit_bytes(megabytes: float | int | None) -> int:
    value = float(megabytes if megabytes not in (None, "") else store.DEFAULT_ATTACHMENT_MB)
    return int(value * 1024 * 1024)


def check_content(name: str, data: bytes) -> None:
    """The file's first bytes must fit its extension (a renamed page or program is refused)."""
    extension = Path(name).suffix.lower()
    if extension in MAGIC and not data.startswith(MAGIC[extension]):
        raise AttachmentError(f"{name} is not a {extension[1:]} file")
    if extension in TEXT_TYPES and b"\x00" in data:
        raise AttachmentError(f"{name} is not a text file (it holds binary data)")


def save(root: Path, name: str, sha: str, data: bytes, limit: int) -> dict:
    """Store an uploaded file (once per checksum) and return its facts {name, sha256, size, type}."""
    try:
        name = store.attachment_name(name)
    except store.FeedbackError as error:
        raise AttachmentError(str(error), 415) from error
    if len(data) > limit:
        raise AttachmentError(f"{name} is larger than {limit / 1048576:g} MB", 413)
    if not data:
        raise AttachmentError(f"{name} is empty")
    actual = hashlib.sha256(data).hexdigest()
    if sha and str(sha).lower() != actual:     # the browser's checksum (absent only where it cannot hash: plain http)
        raise AttachmentError(f"{name} does not match its sha256: send it again")
    folder = folder_of(root, actual)
    if removed(root, folder.name) is not None:
        raise AttachmentError("this file was removed by the hub's owner and cannot be sent again", 410)
    check_content(name, data)
    write_ignore(root)
    if stored_file(root, folder.name) is None:
        folder.mkdir(parents=True, exist_ok=True)
        temporary = folder / f".{os.getpid()}.part"
        temporary.write_bytes(data)
        os.replace(temporary, folder / name)
    return {"name": name, "sha256": folder.name, "size": len(data), "type": store.ATTACHMENT_TYPES[Path(name).suffix.lower()]}


def write_ignore(root: Path) -> None:
    """The folder keeps itself out of git (a project's data/feedback/ is otherwise committed)."""
    root.mkdir(parents=True, exist_ok=True)
    ignore = root / ".gitignore"
    if not ignore.exists():
        ignore.write_text("# files attached to comments (Kea 1.38): copy a file you use into data/raw/ with a README\n*\n")


def check_stored(root: Path, items: list[dict]) -> list[dict]:
    """Every attachment of a new comment must have been uploaded first; its size is taken from the stored file."""
    result = []
    for item in items:
        path = stored_file(root, item["sha256"])
        if path is None:
            raise store.FeedbackError(f"{item['name']} was not uploaded (send the file again)")
        result.append({**item, "size": path.stat().st_size})
    return result


def remove(root: Path, sha: str, by: str, reason: str = "") -> bool:
    """Delete a stored file and leave a marker; False when there was nothing stored."""
    folder = folder_of(root, sha)
    path = stored_file(root, sha)
    if path is None:
        return False
    from kea.feedback.store import now_iso
    (folder / REMOVED).write_text(json.dumps({"at": now_iso(), "by": by, "reason": reason, "name": path.name}))
    for item in folder.iterdir():
        if item.name != REMOVED:
            item.unlink() if item.is_file() else shutil.rmtree(item)
    return True


def listing(root: Path, events_path: Path) -> list[dict]:
    """Every attachment named in the log: facts, the thread, whether it is stored or removed."""
    rows = []
    for event in store.load_events(events_path):
        for item in event.get("attachments") or []:
            sha = item.get("sha256", "")
            try:
                state = "removed" if removed(root, sha) is not None else ("stored" if stored_file(root, sha) else "missing")
            except AttachmentError:
                state = "invalid"
            rows.append({**item, "thread": event.get("thread_id", ""), "author": event.get("author", ""),
                         "at": event.get("created_at", ""), "state": state})
    return rows


def download(root: Path, sha: str, name: str = "") -> Response:
    """The stored file as a download (never inline), or 404 / 410."""
    try:
        if removed(root, sha) is not None:
            return JSONResponse({"error": "this file was removed by the hub's owner"}, status_code=410)
        path = stored_file(root, sha)
    except AttachmentError:
        path = None
    if path is None:
        return JSONResponse({"error": "no such attachment"}, status_code=404)
    try:
        offered = store.attachment_name(name) if name else path.name
    except store.FeedbackError:
        offered = path.name
    if Path(offered).suffix.lower() != path.suffix.lower():
        offered = path.name
    return FileResponse(path, media_type=store.ATTACHMENT_TYPES.get(path.suffix.lower(), "application/octet-stream"),
                        filename=offered, headers=dict(SAFE_HEADERS))


async def read_body(request, limit: int) -> bytes:
    """The request body, refused (413) as soon as it passes the limit."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise AttachmentError(f"the file is larger than {limit / 1048576:g} MB", 413)
    chunks, total = [], 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > limit:
            raise AttachmentError(f"the file is larger than {limit / 1048576:g} MB", 413)
        chunks.append(chunk)
    return b"".join(chunks)
