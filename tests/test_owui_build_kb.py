"""owui_build_kb：不連線，以假的 API 驗證流程。

重點：先全部上傳並等處理完成，全部成功才建知識庫（第一檔失敗不會留下同名空知識庫）；同名就停；每檔只加一次；
任何失敗都列出善後需要的 id。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import owui_build_kb as kb  # noqa: E402


class FakeApi:
    """status：file id → 依序回傳的處理狀態（最後一個會一直重複）。"""

    def __init__(self, existing=(), status=None, fail_add=False):
        self.existing = [{"id": f"k{i}", "name": n} for i, n in enumerate(existing)]
        self.status = status or {}
        self.fail_add = fail_add
        self.calls = []

    def call(self, base, key, method, path, body=None):
        self.calls.append((method, path, body))
        if path.startswith("/api/v1/knowledge/?page="):
            page = int(path.rsplit("=", 1)[1])
            return {"items": self.existing if page == 1 else [], "total": len(self.existing)}
        if path.endswith("/process/status"):
            fid = path.split("/")[4]
            seq = self.status.get(fid, ["completed"])
            return {"status": seq.pop(0) if len(seq) > 1 else seq[0]}
        if path == "/api/v1/knowledge/create":
            return {"id": "new-kb", "name": body["name"]}
        if path.endswith("/file/add"):
            if self.fail_add:
                raise SystemExit("/file/add 失敗 HTTP 400")  # owui_eval._call 的失敗方式
            return {"id": "new-kb"}
        raise AssertionError(path)

    def upload(self, base, key, p):
        self.calls.append(("UPLOAD", p.name, None))
        return {"id": "f-" + p.name, "data": {"status": "pending"}}  # 0.13.4：回應是處理前的快照

    def created(self):
        return any(c[1] == "/api/v1/knowledge/create" for c in self.calls)

    def order(self):
        return [c[1] if c[0] == "UPLOAD" else c[1].rsplit("/", 1)[-1] for c in self.calls
                if c[0] == "UPLOAD" or c[1] == "/api/v1/knowledge/create" or c[1].endswith("/file/add")]


def files(tmp_path, *names):
    return [tmp_path / n for n in names or ("a.pdf", "b.pdf")]


def build(api, fs, **kw):
    return kb.build("http://x", "k", "案場-SYN01", fs, "d", call=api.call, up=kw.pop("up", api.upload),
                    sleep=lambda s: None, **kw)


def test_uploads_all_then_creates_then_adds_each_once(tmp_path):
    api = FakeApi(existing=["噪音"])
    assert build(api, files(tmp_path)) == "new-kb"
    # 上傳兩檔 → 建知識庫 → 加入兩檔，順序固定
    assert api.order() == ["a.pdf", "b.pdf", "create", "add", "add"]
    adds = [c[2] for c in api.calls if c[1].endswith("/file/add")]
    assert adds == [{"file_id": "f-a.pdf"}, {"file_id": "f-b.pdf"}]


def test_pending_upload_response_is_not_treated_as_failure_and_waits(tmp_path):
    api = FakeApi(status={"f-a.pdf": ["pending", "processing", "completed"]})
    assert build(api, files(tmp_path, "a.pdf")) == "new-kb"
    polls = [c for c in api.calls if c[1] == "/api/v1/files/f-a.pdf/process/status"]
    assert len(polls) == 3


def test_refuses_when_name_exists(tmp_path):
    api = FakeApi(existing=["案場-SYN01"])
    with pytest.raises(SystemExit, match="已存在"):
        build(api, files(tmp_path))
    assert not api.created() and not any(c[0] == "UPLOAD" for c in api.calls)


def test_first_upload_failure_leaves_no_knowledge_base(tmp_path):
    api = FakeApi()

    def down(base, key, p):
        raise RuntimeError(f"上傳 {p.name} 失敗：connection refused")

    with pytest.raises(SystemExit, match="尚未建立知識庫"):
        build(api, files(tmp_path), up=down)
    assert not api.created()


def test_processing_failed_lists_uploaded_ids_and_creates_nothing(tmp_path):
    api = FakeApi(status={"f-b.pdf": ["failed"]})
    with pytest.raises(SystemExit) as e:
        build(api, files(tmp_path))
    msg = str(e.value)
    assert "處理失敗" in msg and "f-a.pdf" in msg and "f-b.pdf" in msg
    assert not api.created()


def test_processing_timeout_creates_nothing(tmp_path):
    api = FakeApi(status={"f-a.pdf": ["processing"]})
    with pytest.raises(SystemExit, match="逾時"):
        build(api, files(tmp_path, "a.pdf"))
    assert not api.created()


def test_non_dict_status_response_is_reported_with_ids(tmp_path):
    api = FakeApi()

    def weird(base, key, method, path, body=None):
        return "<html>proxy error</html>" if path.endswith("/process/status") else api.call(base, key, method, path, body)

    with pytest.raises(SystemExit) as e:
        kb.build("http://x", "k", "案場-SYN01", files(tmp_path, "a.pdf"), "d", call=weird, up=api.upload,
                 sleep=lambda s: None)
    assert "格式不對" in str(e.value) and "f-a.pdf" in str(e.value)
    assert not api.created()


def test_upload_without_id_creates_nothing(tmp_path):
    api = FakeApi()
    with pytest.raises(SystemExit, match="沒有 id"):
        build(api, files(tmp_path, "a.pdf"), up=lambda base, key, p: {})
    assert not api.created()


def test_add_failure_reports_kb_and_remaining_file_ids(tmp_path):
    api = FakeApi(fail_add=True)
    with pytest.raises(SystemExit) as e:
        build(api, files(tmp_path))
    msg = str(e.value)
    assert "new-kb" in msg and "f-a.pdf" in msg and "f-b.pdf" in msg


def test_no_key_exits(monkeypatch):
    monkeypatch.delenv("OWUI_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="OWUI_API_KEY"):
        kb.main(["--name", "x", "a.pdf"])
