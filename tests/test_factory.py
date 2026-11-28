"""Fast unit tests for the factory itself (no Docker, no network)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from factory import gates, mutate
from factory.candidate import load_dir, parse_edits
from factory.providers import LLMProvider
from factory.runtime.grade import grade

ROOT = Path(__file__).resolve().parent.parent


def test_reward_rules():
    f2p, p2p = ["a", "b", "c", "d"], ["r"]
    ok = {t: "passed" for t in f2p + p2p}
    assert grade(ok, f2p, p2p)[0] == 1.0
    assert grade({**ok, "a": "failed"}, f2p, p2p)[0] == 0.75
    assert grade({**ok, "r": "failed"}, f2p, p2p)[0] == 0.0
    assert grade({k: v for k, v in ok.items() if k != "r"}, f2p, p2p)[0] == 0.0
    assert grade({}, f2p, p2p)[0] == 0.0
    assert grade({"r": "passed"}, f2p, p2p)[0] == 0.0


def test_edit_format():
    [e] = parse_edits("@@@ FILE src/click/x.py\n@@@ FIND\na\n@@@ REPLACE\nb\nc\n@@@ END\n")
    assert (e.path, e.find, e.replace) == ("src/click/x.py", "a", "b\nc")
    with pytest.raises(ValueError):
        parse_edits("@@@ FILE f\n@@@ FIND\na\n")


def test_mutants_only_touch_added_lines():
    src = "def f(a):\n    if a == 1:\n        return a\n    return 0\n"
    got = [d for d, _ in mutate.mutants(src, {2})]
    assert got and all(d.startswith("line 2:") for d in got)


def test_leakage_gate():
    new = "x = 1\nalpha()\nbeta()\ngamma()\n"
    text = "word " * 150 + "\nalpha()\nbeta()\ngamma()\n"
    with pytest.raises(gates.GateError, match="leakage"):
        gates.instruction_quality(text, set(), {"f": ("x = 1\n", new)})


def test_bugfix_scope_gate():
    with pytest.raises(gates.GateError, match="bug-fix"):
        gates.instruction_quality("Fix the parser. " + "word " * 150, set(), {})


def test_unstated_match_text_gate():
    tests = "import pytest\ndef test_a():\n    with pytest.raises(TypeError, match='secret'):\n        pass\n"
    with pytest.raises(gates.GateError, match="never promises"):
        gates.message_contract("nothing here", {}, tests)


def test_diversity_gate_rejects_rewording():
    base = {"slug": "a", "axis": "x", "shingles": gates.shingles("add a new duration type to click please now"), "surface": {"Duration"}}
    clone = {**base, "slug": "b", "axis": "y"}
    with pytest.raises(gates.GateError, match="too similar"):
        gates.diversity(clone, [base])


def test_recorded_candidates_load():
    found = [load_dir(d) for d in sorted((ROOT / "candidates").iterdir())]
    assert len({c.meta["axis"] for c in found}) == len(found) == 5


@pytest.mark.parametrize("kind", ["anthropic", "openai"])
def test_llm_adapter_with_local_stub_server(kind, tmp_path, monkeypatch):
    """Exercises request format, parsing, repair feedback and recording. No real model."""
    d = ROOT / "candidates" / "01-option-relations"
    meta = json.loads((d / "meta.json").read_text())
    reply = (f"<meta>{json.dumps(meta)}</meta>\n<instruction>\n{(d / 'instruction.md').read_text()}\n</instruction>\n"
             f"<edits>\n{(d / 'edits.txt').read_text()}\n</edits>\n<tests>\n{(d / 'test_feature.py').read_text()}\n</tests>")
    seen = []

    class Stub(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append((self.path, json.loads(self.rfile.read(int(self.headers["content-length"])))))
            body = ({"content": [{"type": "text", "text": reply}]} if kind == "anthropic"
                    else {"choices": [{"message": {"content": reply}}]})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("ANTHROPIC_API_KEY" if kind == "anthropic" else "OPENAI_API_KEY", "stub")
    monkeypatch.setenv("FACTORY_MODEL", "stub-model")
    monkeypatch.setenv("FACTORY_API_BASE", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr("factory.providers.git", lambda *a, **k: "source")
    p = LLMProvider(kind, ROOT, "abc", tmp_path)
    first = p.propose("parameter-validation", [], None, None)
    p.propose("parameter-validation", [], "[oracle] failed", first)
    server.shutdown()
    assert first.slug == "option-relations" and len(first.edits) == 4
    assert (tmp_path / "option-relations" / "edits.txt").exists()
    assert "[oracle] failed" in seen[1][1]["messages"][-1]["content"]
    assert len(seen[1][1]["messages"]) == 3
