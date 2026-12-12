"""Identify metadata parts in an owner-supplied Office file without opening its contents."""
from pathlib import Path
from zipfile import BadZipFile, ZipFile
import io
import os
import stat

TYPES = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml", ".pptx": "ppt/presentation.xml"}
LIMIT = 8 * 1024 * 1024


def inspect_parts(path):
    path = Path(path)
    expected = TYPES.get(path.suffix.lower())
    if not expected or path.is_symlink() or not path.is_file():
        raise ValueError("Select a regular DOCX, XLSX or PPTX file you own.")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError("Not a regular document.")
        raw = source.read(LIMIT + 1)
    if len(raw) > LIMIT or raw.count(b"PK\x01\x02") > 4096:
        raise ValueError("Document exceeds the 8 MiB or 4096-entry inspection budget.")
    try:
        with ZipFile(io.BytesIO(raw)) as archive:
            names = archive.namelist()
    except (BadZipFile, UnicodeError, NotImplementedError):
        raise ValueError("Unsupported Office package.") from None
    if len(names) > 4096 or expected not in names or "[Content_Types].xml" not in names:
        raise ValueError("Document does not match its extension.")
    parts = {name.lower() for name in names}
    checks = {
        "document_properties": "docprops/core.xml" in parts,
        "custom_properties": "docprops/custom.xml" in parts,
        "comments": any(p.startswith(("word/comments", "xl/comments", "ppt/comments/", "xl/threadedcomments/")) for p in parts),
        "speaker_notes": any(p.startswith("ppt/notesslides/notes") for p in parts),
        "embedded_objects": any("/embeddings/" in p for p in parts),
    }
    return dict(signals=checks, scope="Part names only. Presence does not prove sensitive content.",
                action="Review the flagged parts in an offline editor before sharing a separate copy.")
