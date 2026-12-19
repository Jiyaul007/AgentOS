"""Tests for calculator, file reader, document search, and path security."""

from pathlib import Path
from tools.calculator import calculate
from tools.document_search import search_text
from tools.file_reader import check_output_write, read_document, write_safe_output


def test_calculator_valid_and_invalid():
    res = calculate("1250 + 3400 + 875 + 450")
    assert res["ok"] is True
    assert res["result"] == 5975

    res_func = calculate("sum(10, 20, 30) / 2")
    assert res_func["ok"] is True
    assert res_func["result"] == 30

    div_zero = calculate("10 / 0")
    assert div_zero["ok"] is False
    assert "Division by zero" in div_zero["error"]

    unsafe = calculate("__import__('os').system('echo hi')")
    assert unsafe["ok"] is False


def test_read_document_txt_md_empty_and_traversal(tmp_path: Path):
    doc = tmp_path / "notes.md"
    doc.write_text("# Project\nAgentOS uses LangGraph and SQLite.", encoding="utf-8")

    ok = read_document(doc, allowed_roots=[tmp_path])
    assert ok["ok"] is True
    assert "LangGraph" in ok["content"]

    empty = tmp_path / "empty.txt"
    empty.write_text("", encoding="utf-8")
    empty_res = read_document(empty, allowed_roots=[tmp_path])
    assert empty_res["ok"] is False
    assert "empty" in empty_res["error"].lower()

    bad_ext = tmp_path / "script.exe"
    bad_ext.write_text("binary", encoding="utf-8")
    ext_res = read_document(bad_ext, allowed_roots=[tmp_path])
    assert ext_res["ok"] is False
    assert "Unsupported" in ext_res["error"]

    trav = read_document(str(tmp_path / ".." / "secret.txt"), allowed_roots=[tmp_path])
    assert trav["ok"] is False
    assert "traversal" in trav["error"].lower()


def test_document_search_and_safe_output(tmp_path: Path):
    search = search_text("Line one\nLangGraph workflow\nSQLite memory", "LangGraph")
    assert search["ok"] is True
    assert search["total_matches"] == 1
    assert search["matches"][0]["line"] == 2

    out1 = write_safe_output("report.md", "# Initial", allow_overwrite=False, output_dir=tmp_path)
    assert out1["ok"] is True

    check = check_output_write("report.md", output_dir=tmp_path)
    assert check["exists"] is True

    out2 = write_safe_output("report.md", "# Overwrite", allow_overwrite=False, output_dir=tmp_path)
    assert out2["ok"] is False
    assert out2["requires_approval"] is True

    out3 = write_safe_output("report.md", "# Approved", allow_overwrite=True, output_dir=tmp_path)
    assert out3["ok"] is True
    assert (tmp_path / "report.md").read_text(encoding="utf-8") == "# Approved"
