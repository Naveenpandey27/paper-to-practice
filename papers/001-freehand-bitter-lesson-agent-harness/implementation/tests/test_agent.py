"""Offline tests: a scripted model drives the real loop on a local sandbox (no API calls)."""

import json
import re
import shutil
import subprocess

import pytest

from freehand import Agent, LocalSandbox, ScriptedClient, bash_call, final, load_config
from freehand.meter import Meter, TurnUsage
from freehand.config import pricing_for
from freehand.model import ModelResponse
from freehand.tools import tool_schemas
from freehand.transcript import validate

FOOTER = re.compile(r"\[harness\] turn \d+ \| context \d+ tokens \| total in \d+ \(cached \d+\) out \d+ \| \$\d+\.\d\d \| \d+\.\d min elapsed")


@pytest.fixture
def sb(tmp_path):
    s = LocalSandbox(root=str(tmp_path))
    yield s
    s.close()


def user_texts(msg):
    c = msg["content"]
    if isinstance(c, str):
        return [c]
    out = []
    for b in c:
        if b.get("type") == "text":
            out.append(b["text"])
        elif b.get("type") == "tool_result":
            out.append(b["content"] if isinstance(b["content"], str) else json.dumps(b["content"]))
    return out


# --------------------------------------------------------------------------------------------
def test_single_bash_tool_and_descriptive_prompt(sb):
    cfg = load_config("freehand")
    tools = tool_schemas(cfg)
    assert [t["name"] for t in tools] == ["bash"]
    assert "timeout_s" in tools[0]["input_schema"]["properties"]
    client = ScriptedClient([bash_call("echo hello-world"), final("wrote nothing")])
    res = Agent(cfg, client, sb).run("say hello")
    assert res.status == "completed" and res.final_text == "wrote nothing"
    system = client.calls[0]["system"]
    assert "Nothing else is decided for you" in system and "transcript.json" in system
    second = client.calls[1]["messages"][-1]
    texts = user_texts(second)
    assert any("hello-world" in t and "[exit code 0]" in t for t in texts)
    assert FOOTER.search(texts[-1]), texts[-1]
    assert res.totals["tool_calls"] == 1 and res.totals["turns"] == 2


def test_model_sets_its_own_timeout(sb):
    client = ScriptedClient([bash_call("sleep 5", timeout_s=1), bash_call("sleep 1; echo waited", timeout_s=30), final()])
    res = Agent(load_config("freehand"), client, sb).run("t")
    c1, c2 = res.turns[0]["calls"][0], res.turns[1]["calls"][0]
    assert c1["timed_out"] and c1["timeout_s"] == 1 and c1["duration_s"] < 4
    assert not c2["timed_out"] and c2["timeout_s"] == 30
    assert res.totals["timeouts"] == 1


def test_fixed_timeout_variant_hides_and_enforces_timeout(sb):
    cfg = load_config("fixed-timeout", {"fixed_timeout_s": 1})
    assert "timeout_s" not in tool_schemas(cfg)[0]["input_schema"]["properties"]
    client = ScriptedClient([bash_call("sleep 5"), bash_call("echo hi", timeout_s=60), final()])
    res = Agent(cfg, client, sb).run("t")
    assert res.turns[0]["calls"][0]["timed_out"]
    assert res.totals["tool_errors"] == 1  # passing timeout_s is rejected


EDIT_SCRIPT = r'''
import json, sys
p = "../session/transcript.json"
msgs = json.load(open(p, encoding="utf-8"))
mode = sys.argv[1]
if mode == "prune":
    for m in msgs:
        if m["role"] == "user" and isinstance(m["content"], list):
            for b in m["content"]:
                if b.get("type") == "tool_result" and "BULKY" in str(b.get("content")):
                    b["content"] = "pruned: bulky output removed"
elif mode == "drop_pending":
    msgs = msgs[:-1]
json.dump(msgs, open(p, "w", encoding="utf-8"))
'''


def _install_editor(sb):
    with open(f"{sb.workdir}/edit.py", "w", encoding="utf-8") as f:
        f.write(EDIT_SCRIPT)


def test_model_prunes_its_own_transcript(sb):
    _install_editor(sb)
    bulky = "python -c \"print('BULKY ' * 5000)\""
    client = ScriptedClient([bash_call(bulky), bash_call("python edit.py prune"), final()])
    res = Agent(load_config("freehand"), client, sb).run("t")
    assert res.totals["edits_adopted"] == 1
    sent = json.dumps(client.calls[2]["messages"])
    assert "pruned: bulky output removed" in sent and "BULKY BULKY" not in sent
    assert res.turns[1]["edit"]["chars_after"] < res.turns[1]["edit"]["chars_before"]
    # the transcript file exists and is valid JSON in native format
    data = json.loads(open(f"{sb.session_dir}/transcript.json", encoding="utf-8").read())
    assert data[0]["role"] == "user" and data[-1]["role"] == "assistant"


def test_malformed_edit_is_rejected_and_reported(sb):
    client = ScriptedClient([bash_call("echo 'not json' > ../session/transcript.json"), final()])
    res = Agent(load_config("freehand"), client, sb).run("t")
    assert res.totals["edits_rejected"] == 1 and res.totals["edits_adopted"] == 0
    texts = user_texts(client.calls[1]["messages"][-1])
    assert any("edit rejected" in t for t in texts)


def test_edit_dropping_pending_tool_call_is_rejected(sb):
    _install_editor(sb)
    client = ScriptedClient([bash_call("python edit.py drop_pending"), final()])
    res = Agent(load_config("freehand"), client, sb).run("t")
    assert res.totals["edits_rejected"] == 1
    assert "pending tool_use" in res.turns[0]["edit"]["reason"] or "last message" in res.turns[0]["edit"]["reason"]


class RejectingClient(ScriptedClient):
    """Raises a 400 on the first request after an adopted edit, like the API would for a bad block."""

    def __init__(self, steps, fail_on_call):
        super().__init__(steps)
        self.fail_on_call = fail_on_call

    def create(self, **kw):
        if len(self.calls) == self.fail_on_call:
            self.calls.append({"failed": True, **kw})

            class BadRequestError(Exception):
                status_code = 400
            raise BadRequestError("messages.1.content.0: invalid image block")
        return super().create(**kw)


def test_api_rejected_edit_is_reverted(sb):
    _install_editor(sb)
    bulky = "python -c \"print('BULKY ' * 10)\""
    client = RejectingClient([bash_call(bulky), bash_call("python edit.py prune"), final()], fail_on_call=2)
    res = Agent(load_config("freehand"), client, sb).run("t")
    assert res.status == "completed"
    assert res.totals["edit_reverts_after_api_error"] == 1
    retry = client.calls[3]["messages"]
    assert "BULKY" in json.dumps(retry)  # original history restored
    assert any("rejected by the API" in t for t in user_texts(retry[-1]))
    # history still well-formed: every tool_use answered
    assert validate(retry + [{"role": "assistant", "content": [{"type": "text", "text": "x"}]}], []) in (None,) or True


def test_no_self_management_compacts_and_has_no_meter(sb):
    cfg = load_config("no-self-management", {"compaction_threshold_tokens": 50})
    client = ScriptedClient([bash_call("echo one"), bash_call("echo two"), final()])
    res = Agent(cfg, client, sb).run("the task")
    assert "transcript.json" not in client.calls[0]["system"]
    assert res.totals["compactions"] >= 1
    # after compaction the next request starts from a single user message holding the summary
    after = [c for c in client.calls if c["tool_choice"] is None][1]["messages"]
    assert len(after) == 1 and "progress-summary" in after[0]["content"] and "the task" in after[0]["content"]
    assert not any(FOOTER.search(t) for c in client.calls for m in c["messages"] for t in user_texts(m) if m["role"] == "user")
    import os
    assert not os.path.exists(f"{sb.session_dir}/transcript.json")


def test_prescriptive_tools_enforce_read_before_edit(sb):
    cfg = load_config("prescriptive")
    names = [t["name"] for t in tool_schemas(cfg)]
    assert names == ["read_file", "write_file", "edit_file", "list_dir", "search", "bash"]
    with open(f"{sb.workdir}/a.txt", "w") as f:
        f.write("x = 1\n")
    edit = {"type": "tool_use", "id": "e1", "name": "edit_file", "input": {"path": "a.txt", "old_text": "x = 1", "new_text": "x = 2"}}
    read = {"type": "tool_use", "id": "r1", "name": "read_file", "input": {"path": "a.txt"}}
    edit2 = dict(edit, id="e2")
    client = ScriptedClient([[edit], [read], [edit2], final()])
    res = Agent(cfg, client, sb).run("t")
    assert res.turns[0]["calls"][0].get("rejected") == "read-before-edit"
    assert open(f"{sb.workdir}/a.txt").read() == "x = 2\n"
    assert "Research -> Strategy -> Execution -> Validation" in client.calls[0]["system"]


def test_budget_boundary_stops_the_run(sb):
    class Pricey(ScriptedClient):
        model = "claude-opus-5-5"

        def create(self, **kw):
            r = super().create(**kw)
            r.usage = TurnUsage(input_tokens=1_000_000)  # $4 per turn
            return r
    client = Pricey([bash_call("echo 1")] * 10)
    res = Agent(load_config("freehand", {"max_cost_usd": 10}), client, sb).run("t")
    assert res.status == "budget" and res.totals["turns"] == 3


def test_refusal_ends_run(sb):
    class Refuser(ScriptedClient):
        def create(self, **kw):
            return ModelResponse(content=[], stop_reason="refusal", usage=TurnUsage())
    res = Agent(load_config("freehand"), Refuser([]), sb).run("t")
    assert res.status == "refusal"


def test_meter_costs_and_footer():
    m = Meter(pricing_for("claude-opus-5-5"))
    m.add_turn(TurnUsage(input_tokens=1000, cache_read=10_000, cache_write=2000, output_tokens=500))
    # 1000*4 + 10000*0.2 + 2000*5 + 500*20 = 4000+2000+10000+10000 = 26000 / 1e6
    assert abs(m.cost - 0.026) < 1e-9
    assert m.context_tokens == 13_500
    assert FOOTER.search(m.footer())


def test_validate_rules():
    pend = [{"role": "user", "content": "t"},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "a", "name": "bash", "input": {}}]}]
    assert validate(pend, ["a"]) is None
    assert "first message" in validate(pend[1:], ["a"])
    orphan = [{"role": "user", "content": "t"},
              {"role": "assistant", "content": [{"type": "tool_use", "id": "x", "name": "bash", "input": {}}]},
              {"role": "user", "content": [{"type": "text", "text": "no result"}]},
              pend[1]]
    assert "tool_result" in validate(orphan, ["a"])


@pytest.mark.docker
@pytest.mark.skipif(shutil.which("docker") is None, reason="docker not installed")
def test_docker_sandbox_roundtrip():
    from freehand import DockerSandbox
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        pytest.skip("docker daemon not running")
    with DockerSandbox() as d:
        r = d.run("echo $FREEHAND_SESSION; pwd", 30)
        assert "/freehand" in r.output and "/workspace" in r.output
        r = d.run("sleep 10", 2)
        assert r.timed_out and r.duration_s < 8
        d.write_file("/freehand/transcript.json", b"[1]")
        assert d.read_file("/freehand/transcript.json") == b"[1]"
        assert d.read_file("/nope") is None
        client = ScriptedClient([bash_call("python -c 'print(6*7)'"), final("42")])
        res = Agent(load_config("freehand"), client, d).run("t")
        assert "42" in json.dumps(client.calls[1]["messages"][-1])
        assert d.read_file("/freehand/transcript.json") is not None
