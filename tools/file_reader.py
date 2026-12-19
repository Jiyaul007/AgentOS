"""Safe document reader and output writer tools for AgentOS."""

from pathlib import Path
from typing import Any, Optional
from pypdf import PdfReader

from config import get_settings

ALLOWED_READ_EXTENSIONS = {".txt", ".md", ".markdown", ".pdf"}
ALLOWED_WRITE_EXTENSIONS = {".md", ".txt"}


def validate_safe_path(
    file_path: str | Path,
    allowed_roots: Optional[list[Path]] = None,
    allowed_extensions: Optional[set[str]] = None,
) -> Path:
    """Validate path against directory traversal and extension allowlists."""
    if not file_path or not str(file_path).strip():
        raise ValueError("File path cannot be empty.")

    raw = Path(file_path)
    if ".." in raw.parts:
        raise ValueError("Directory traversal ('..') is not permitted.")

    resolved = raw.resolve()

    if allowed_extensions is not None:
        if resolved.suffix.lower() not in allowed_extensions:
            raise ValueError(
                f"Unsupported file format '{resolved.suffix}'. "
                f"Allowed formats: {', '.join(sorted(allowed_extensions))}"
            )

    if allowed_roots:
        in_allowed = any(
            resolved == root.resolve() or root.resolve() in resolved.parents
            for root in allowed_roots
        )
        if not in_allowed:
            raise ValueError(f"Access denied: '{resolved}' is outside permitted directories.")

    return resolved


def read_document(
    file_path: str | Path,
    max_chars: int = 12000,
    allowed_roots: Optional[list[Path]] = None,
) -> dict[str, Any]:
    """Read a TXT, Markdown, or PDF file safely with size and chunking limits."""
    settings = get_settings()
    max_bytes = settings.max_file_size_mb * 1024 * 1024

    try:
        resolved = validate_safe_path(
            file_path,
            allowed_roots=allowed_roots,
            allowed_extensions=ALLOWED_READ_EXTENSIONS,
        )
    except ValueError as exc:
        return {"ok": False, "path": str(file_path), "content": "", "truncated": False, "error": str(exc)}

    if not resolved.exists() or not resolved.is_file():
        return {
            "ok": False,
            "path": str(resolved),
            "content": "",
            "truncated": False,
            "error": f"File not found: {resolved.name}",
        }

    size_bytes = resolved.stat().st_size
    if size_bytes == 0:
        return {
            "ok": False,
            "path": str(resolved),
            "content": "",
            "truncated": False,
            "error": f"Document '{resolved.name}' is empty.",
        }
    if size_bytes > max_bytes:
        return {
            "ok": False,
            "path": str(resolved),
            "content": "",
            "truncated": False,
            "error": (
                f"Document '{resolved.name}' ({size_bytes / (1024*1024):.2f} MB) "
                f"exceeds the {settings.max_file_size_mb} MB limit."
            ),
        }

    ext = resolved.suffix.lower()
    try:
        if ext == ".pdf":
            reader = PdfReader(str(resolved))
            pages_text: list[str] = []
            total_len = 0
            truncated = False
            for idx, page in enumerate(reader.pages, start=1):
                txt = (page.extract_text() or "").strip()
                if txt:
                    block = f"[Page {idx}]\n{txt}"
                    if total_len + len(block) > max_chars:
                        remaining = max(0, max_chars - total_len)
                        pages_text.append(block[:remaining])
                        truncated = True
                        break
                    pages_text.append(block)
                    total_len += len(block)
            content = "\n\n".join(pages_text).strip()
        else:
            raw_text = resolved.read_text(encoding="utf-8", errors="replace").strip()
            truncated = len(raw_text) > max_chars
            content = raw_text[:max_chars]

        if not content:
            return {
                "ok": False,
                "path": str(resolved),
                "content": "",
                "truncated": False,
                "error": f"No readable text found in '{resolved.name}'.",
            }

        return {
            "ok": True,
            "path": str(resolved),
            "filename": resolved.name,
            "extension": ext,
            "char_count": len(content),
            "truncated": truncated,
            "content": content,
            "error": None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "path": str(resolved),
            "content": "",
            "truncated": False,
            "error": f"Failed to read '{resolved.name}': {exc}",
        }


def check_output_write(filename: str, output_dir: Optional[Path] = None) -> dict[str, Any]:
    """Validate an output filename and report whether writing it would overwrite an existing file."""
    settings = get_settings()
    base_out = (output_dir or settings.resolved_output_dir).resolve()
    base_out.mkdir(parents=True, exist_ok=True)

    clean_name = Path(filename).name
    if not clean_name:
        return {"ok": False, "error": "Output filename cannot be empty."}

    try:
        target = validate_safe_path(
            base_out / clean_name,
            allowed_roots=[base_out],
            allowed_extensions=ALLOWED_WRITE_EXTENSIONS,
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}

    return {
        "ok": True,
        "target_path": str(target),
        "filename": target.name,
        "exists": target.exists(),
        "error": None,
    }


def write_safe_output(
    filename: str,
    content: str,
    allow_overwrite: bool = False,
    output_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Write Markdown or text output inside the sandboxed outputs/ directory."""
    check = check_output_write(filename, output_dir=output_dir)
    if not check["ok"]:
        return check

    target = Path(check["target_path"])
    if target.exists() and not allow_overwrite:
        return {
            "ok": False,
            "requires_approval": True,
            "target_path": str(target),
            "error": f"File '{target.name}' already exists. Human approval is required to overwrite.",
        }

    try:
        target.write_text(content, encoding="utf-8")
        return {
            "ok": True,
            "requires_approval": False,
            "target_path": str(target),
            "filename": target.name,
            "bytes_written": len(content.encode("utf-8")),
            "error": None,
        }
    except Exception as exc:
        return {"ok": False, "target_path": str(target), "error": f"Failed to write output: {exc}"}
