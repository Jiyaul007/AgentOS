"""Local document search tool for AgentOS."""

import re
from pathlib import Path
from typing import Any, Optional

from tools.file_reader import ALLOWED_READ_EXTENSIONS, read_document


def search_text(text: str, query: str, max_matches: int = 10) -> dict[str, Any]:
    """Search within a text string for lines matching query keywords."""
    if not query or not query.strip():
        return {"ok": False, "matches": [], "error": "Search query cannot be empty."}
    if not text or not text.strip():
        return {"ok": False, "matches": [], "error": "Document text is empty."}

    terms = [t.lower() for t in re.split(r"\s+", query.strip()) if len(t) >= 2]
    if not terms:
        terms = [query.strip().lower()]

    matches: list[dict[str, Any]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        lower_line = stripped.lower()
        score = sum(1 for term in terms if term in lower_line)
        if score > 0:
            matches.append({"line": line_no, "score": score, "snippet": stripped[:300]})

    matches.sort(key=lambda m: (-m["score"], m["line"]))
    return {
        "ok": True,
        "query": query.strip(),
        "total_matches": len(matches),
        "matches": matches[:max_matches],
        "error": None,
    }


def search_directory(
    directory: str | Path,
    query: str,
    max_files: int = 20,
    max_matches_per_file: int = 5,
) -> dict[str, Any]:
    """Search TXT/MD/PDF files in a directory without loading everything into RAM at once."""
    root = Path(directory).resolve()
    if not root.exists() or not root.is_dir():
        return {"ok": False, "results": [], "error": f"Directory not found: {root}"}

    results: list[dict[str, Any]] = []
    scanned = 0
    for path in sorted(root.iterdir()):
        if scanned >= max_files:
            break
        if not path.is_file() or path.suffix.lower() not in ALLOWED_READ_EXTENSIONS:
            continue
        scanned += 1
        doc = read_document(path, max_chars=12000, allowed_roots=[root])
        if not doc["ok"]:
            continue
        found = search_text(doc["content"], query, max_matches=max_matches_per_file)
        if found["ok"] and found["matches"]:
            results.append({"file": path.name, "matches": found["matches"]})

    return {
        "ok": True,
        "directory": str(root),
        "query": query,
        "files_scanned": scanned,
        "results": results,
        "error": None,
    }
