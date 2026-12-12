"""owui_build_kb：不連線，以假的 API 驗證流程（同名就停、每檔只加一次、回傳 id）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import owui_build_kb as kb  # noqa: E402


class FakeApi:
    def __init__(self, existing=()):
        self.existing = [{"id": f"k{i}", "name": n} for i, n in enumerate(existing)]
        self.calls = []

    def call(self, base, key, method, path, body=None):
        self.calls.append((method, path, body))
        if path.startswith("/api/v1/knowledge/?page="):
            page = int(path.rsplit("=", 1)[1])
            return {"items": self.existing if page == 1 else [], "total": len(self.existing)}
        if path == "/api/v1/knowledge/create":
            return {"id": "new-kb", "name": body["name"]}
        if path.endswith("/file/add"):
            return {"id": "new-kb"}
        raise AssertionError(path)

    def upload(self, base, key, p):
        return {"id": "f-" + p.name}


def test_builds_and_adds_each_file_once(tmp_path):
    files = [tmp_path / "a.pdf", tmp_path / "b.pdf"]
    api = FakeApi(existing=["噪音"])
    kid = kb.build("http://x", "k", "案場-SYN01", files, "d", call=api.call, up=api.upload)
    assert kid == "new-kb"
    adds = [c for c in api.calls if c[1].endswith("/file/add")]
    assert adds == [("POST", "/api/v1/knowledge/new-kb/file/add", {"file_id": "f-a.pdf"}),
                    ("POST", "/api/v1/knowledge/new-kb/file/add", {"file_id": "f-b.pdf"})]


def test_refuses_when_name_exists(tmp_path):
    api = FakeApi(existing=["案場-SYN01"])
    with pytest.raises(SystemExit, match="已存在"):
        kb.build("http://x", "k", "案場-SYN01", [tmp_path / "a.pdf"], "d", call=api.call, up=api.upload)
    assert not any(c[1] == "/api/v1/knowledge/create" for c in api.calls)


def test_add_failure_reports_kb_and_file_ids(tmp_path):
    api = FakeApi()

    def failing_call(base, key, method, path, body=None):
        if path.endswith("/file/add"):
            raise SystemExit("/file/add 失敗 HTTP 400")  # owui_eval._call 的失敗方式
        return api.call(base, key, method, path, body)

    with pytest.raises(SystemExit) as e:
        kb.build("http://x", "k", "案場-SYN01", [tmp_path / "a.pdf"], "d", call=failing_call, up=api.upload)
    msg = str(e.value)
    assert "new-kb" in msg and "f-a.pdf" in msg


def test_processing_error_stops_before_add(tmp_path):
    api = FakeApi()
    bad = lambda base, key, p: {"id": "f-x", "data": {"status": "failed"}}  # noqa: E731
    with pytest.raises(SystemExit, match="處理失敗"):
        kb.build("http://x", "k", "案場-SYN01", [tmp_path / "a.pdf"], "d", call=api.call, up=bad)
    assert not any(c[1].endswith("/file/add") for c in api.calls)


def test_upload_network_error_is_reported(tmp_path):
    api = FakeApi()

    def down(base, key, p):
        raise RuntimeError("上傳 a.pdf 失敗：connection refused")

    with pytest.raises(SystemExit, match="知識庫 id：new-kb"):
        kb.build("http://x", "k", "案場-SYN01", [tmp_path / "a.pdf"], "d", call=api.call, up=down)


def test_no_key_exits(monkeypatch):
    monkeypatch.delenv("OWUI_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="OWUI_API_KEY"):
        kb.main(["--name", "x", "a.pdf"])
