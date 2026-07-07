from __future__ import annotations

from pathlib import Path

from .models import DocumentBundle


def read_text_file(path: Path) -> str:
    encodings = ("utf-8-sig", "utf-8", "gb18030", "gbk")
    for encoding in encodings:
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("unknown", b"", 0, 1, f"Unable to decode file: {path}")


def load_documents(
    requirement_path: Path,
    history_path: Path,
    defects_path: Path,
) -> DocumentBundle:
    return DocumentBundle(
        requirement=read_text_file(requirement_path),
        history=read_text_file(history_path),
        defects=read_text_file(defects_path),
    )
