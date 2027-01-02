"""Public delivery outputs must be safe before they leave the runner (ISSUE-301)."""

from __future__ import annotations

import argparse
import importlib.util
import json
import socket
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "afk_delivery.py"
PAT = "ghp_" + "A" * 36
INSTALLATION = "ghs_" + "Z" * 36
FINE_GRAINED = "github_pat_" + "B" * 22 + "_" + "C" * 59
ANTHROPIC = "sk-ant-" + "api03_" + "D" * 32 + "-end"
OPAQUE = "synthetic-opaque-value-724"
ARGS = argparse.Namespace(base="origin/main", permission_mode="auto", max_turns=10)


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("redact_afk", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


afk = load()


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("Redaction must not launch a process or contact the network")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(afk, "session_changes", lambda *_: [])
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setenv("GH_TOKEN", OPAQUE)


@pytest.fixture
def leaf(tmp_path: Path) -> dict[str, object]:
    paths = {name: f"{name}.md" for name in ("plan", "prd", "specification", "architecture")}
    for path in paths.values():
        (tmp_path / path).write_text(path, encoding="utf-8")
    return {
        **paths,
        "issue": 7,
        "local_id": "ISSUE-007",
        "url": "https://github.com/o/r/issues/7",
        "title": "[repository] Check delivery",
        "state": "OPEN",
        "ready": True,
        "risk": "critical",
        "workflow_profile": "critical",
        "policy_version": afk.POLICY_VERSION,
        "scope": "repository",
        "type": "security",
        "branch": "security/7-check-delivery",
    }


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            f"Keys: {PAT}, {FINE_GRAINED}, {ANTHROPIC}, {OPAQUE}.",
            "Keys: [REDACTED], [REDACTED], [REDACTED], [REDACTED].",
        ),
        ("Already [REDACTED].", "Already [REDACTED]."),
        ("Résumé: OK.\n  File #42", "Résumé: OK.\n  File #42"),
    ],
    ids=["token-patterns-and-known-value", "idempotent", "harmless"],
)
def test_session_log_and_report(tmp_path: Path, text: str, expected: str) -> None:
    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        event = {"type": "result", "result": f"{text}\nVERDICT: implementation-complete"}
        return subprocess.CompletedProcess(command, 0, json.dumps(event), "")

    runner = afk.Runner(tmp_path, publish=False, dry_run=False, log_dir=tmp_path, execute=execute)
    assert runner.claude(afk.CHAPTERS["ch05"], "run", ARGS) == "implementation-complete"
    report = f"{expected}\nVERDICT: implementation-complete"
    assert json.loads((tmp_path / "ch05.jsonl").read_text(encoding="utf-8"))["result"] == report
    assert (tmp_path / "ch05-report.md").read_text(encoding="utf-8") == report


@pytest.mark.parametrize(
    ("value", "split"),
    [(INSTALLATION, 3), (PAT, 2), (FINE_GRAINED, 40), (OPAQUE, 11)],
    ids=["installation", "prefix", "body", "env"],
)
def test_adjacent_stream_deltas_are_safe_when_reassembled(tmp_path: Path, value: str, split: int) -> None:
    def delta(text: str) -> str:
        event = {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}}
        return json.dumps({"type": "stream_event", "event": event})

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        stream = "\n".join(
            (delta("before " + value[:split]), delta(value[split:] + " after"), json.dumps({"type": "result"}))
        )
        return subprocess.CompletedProcess(command, 0, stream, "")

    runner = afk.Runner(tmp_path, publish=False, dry_run=False, log_dir=tmp_path, execute=execute)
    runner.claude(afk.CHAPTERS["ch05"], "run", ARGS)
    events = [json.loads(line) for line in (tmp_path / "ch05.jsonl").read_text(encoding="utf-8").splitlines()]
    text = "".join(item["event"]["delta"]["text"] for item in events if item["type"] == "stream_event")
    assert text == "before [REDACTED] after"


def test_manifest_events_snapshot_and_resume(tmp_path: Path) -> None:
    identity = {"issue": 7, "metadata": {"source": PAT}}
    run = afk.RunManifest.open(tmp_path, identity)
    run.block_chapter("ch05", f"failed: {OPAQUE}")
    events = [json.loads(line) for line in run.event_path.read_text(encoding="utf-8").splitlines()]
    snapshot = json.loads(run.snapshot_path.read_text(encoding="utf-8"))
    assert events[0]["data"]["identity"]["metadata"]["source"] == "[REDACTED]"
    assert events[1]["data"]["verdict"] == "failed: [REDACTED]"
    assert snapshot["identity"] == events[0]["data"]["identity"]
    assert snapshot["blocker"] == events[1]["data"]
    assert afk.RunManifest.open(tmp_path, identity).snapshot() == snapshot


def test_failed_command_log_and_error_are_safe(tmp_path: Path) -> None:
    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 1, "", f"denied {OPAQUE}")

    runner = afk.Runner(tmp_path, publish=False, dry_run=False, log_dir=tmp_path, execute=execute)
    with pytest.raises(RuntimeError) as error:
        runner.run(["example", PAT])
    assert "example [REDACTED]" in runner.log[-1]
    assert "example [REDACTED]" in str(error.value)
    assert "denied [REDACTED]" in str(error.value)


def test_comments_are_clean_at_dispatch(tmp_path: Path) -> None:
    posted = {}

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        assert command[:3] == ["gh", "issue", "comment"]
        path = Path(command[command.index("--body-file") + 1])
        posted[path.name] = path.read_text(encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    runner = afk.Runner(tmp_path, publish=True, dry_run=False, log_dir=tmp_path, execute=execute)
    runner.last_session = afk.session_outcome("", 1, f"denied {OPAQUE}")
    runner.note({"issue": 7}, "o/r", "blocked", "blocked", [f"limit {PAT}"])
    runner.metrics = [{"chapter": "ch05", "model": ANTHROPIC}]
    afk.report_metrics(runner, {"issue": 7}, "o/r", "blocked", 1, 0)
    assert "denied [REDACTED]" in posted["stop-note.md"]
    assert "limit [REDACTED]" in posted["stop-note.md"]
    assert '"model": "[REDACTED]"' in posted["metrics.md"]


def test_planning_and_feature_comments_are_clean_at_dispatch(tmp_path: Path) -> None:
    import afk_feature
    import afk_planning

    bodies = []

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        if "--body-file" in command:
            bodies.append(Path(command[command.index("--body-file") + 1]).read_text(encoding="utf-8"))
        return subprocess.CompletedProcess(command, 0, "[]", "")

    runner = afk.Runner(tmp_path, publish=True, dry_run=False, log_dir=tmp_path, execute=execute)
    planner = afk_planning.Planner(runner, ARGS, "o/r", None)
    planner.ask(SimpleNamespace(prd=SimpleNamespace(ident="PRD-003")), f"## Questions\nWhy {PAT}?")
    afk_feature.note(runner, "o/r", 1, f"answer {OPAQUE}")
    assert len(bodies) == 2
    assert "Why [REDACTED]?" in bodies[0]
    assert "answer [REDACTED]" in bodies[1]


def test_scan_covers_whole_workflow_upload_and_preserves_binary_bytes(tmp_path: Path, leaf: dict[str, object]) -> None:
    upload = tmp_path / "artifacts/afk-delivery"
    extra = upload / "other.bin"

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        if "--output-format" in command:
            extra.write_bytes(b"\xff" + OPAQUE.encode() + b"\r\n\x00")
        return subprocess.CompletedProcess(command, 0, "", "")

    runner = afk.Runner(tmp_path, publish=False, dry_run=False, log_dir=upload / "7", execute=execute)
    afk.deliver(ARGS, runner, leaf, ("owner", 1, "o/r"))
    assert extra.read_bytes() == b"\xff[REDACTED]\r\n\x00"


def test_blocked_chapter_cleans_receipts_and_nested_uploads(tmp_path: Path, leaf: dict[str, object]) -> None:
    logs = tmp_path / "artifacts" / "afk-delivery" / "7"
    receipt = tmp_path / "docs/product/traceability/ISSUE-7-ch06.json"

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        if "--output-format" not in command:
            return subprocess.CompletedProcess(command, 0, "", "")
        verdict = "implementation-complete"
        if command[-1].startswith(afk.CHAPTERS["ch06"].command):
            receipt.parent.mkdir(parents=True, exist_ok=True)
            receipt.write_text(json.dumps({"evidence": [PAT]}), encoding="utf-8")
            (logs / "delivery-receipt.md").write_text(f"Evidence: {PAT}", encoding="utf-8")
            (logs / "nested").mkdir()
            (logs / "nested/check.log").write_text(f"{PAT} {OPAQUE}", encoding="utf-8")
            verdict = "verification-and-validation-blocked"
        return subprocess.CompletedProcess(
            command, 0, json.dumps({"type": "result", "result": f"VERDICT: {verdict}"}), ""
        )

    runner = afk.Runner(tmp_path, publish=False, dry_run=False, log_dir=logs, execute=execute)
    assert afk.deliver(ARGS, runner, leaf, ("owner", 1, "o/r")) == "ch06: verification-and-validation-blocked"
    assert json.loads(receipt.read_text(encoding="utf-8")) == {"evidence": ["[REDACTED]"]}
    assert (logs / "delivery-receipt.md").read_text(encoding="utf-8") == "Evidence: [REDACTED]"
    assert (logs / "nested/check.log").read_text(encoding="utf-8") == "[REDACTED] [REDACTED]"


def test_a_secret_still_present_at_the_final_scan_stops_the_chapter(
    tmp_path: Path, leaf: dict[str, object], monkeypatch: pytest.MonkeyPatch
) -> None:
    logs = tmp_path / "artifacts/afk-delivery/7"
    planted = logs / "persistent.log"
    original_open = Path.open
    sessions = []

    def reopen(path: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        # Simulate a producer putting the secret back between cleanup and the final scan.
        if path == planted and "r" in mode and path.is_file():
            path.write_text(OPAQUE, encoding="utf-8")
        return original_open(path, mode, *args, **kwargs)

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        output = ""
        if "--output-format" in command:
            sessions.append(command[-1].split()[0])
            planted.write_text(OPAQUE, encoding="utf-8")
            verdict = "implementation-complete" if len(sessions) == 1 else "verification-and-validation-blocked"
            output = json.dumps({"type": "result", "result": f"VERDICT: {verdict}"})
        return subprocess.CompletedProcess(command, 0, output, "")

    monkeypatch.setattr(Path, "open", reopen)
    runner = afk.Runner(tmp_path, publish=False, dry_run=False, log_dir=logs, execute=execute)
    try:
        result = afk.deliver(ARGS, runner, leaf, ("owner", 1, "o/r"))
    except RuntimeError as error:
        result = str(error)
    assert sessions == [afk.CHAPTERS["ch05"].command]
    assert not result.startswith("ready-")
    assert OPAQUE not in result
    assert "ch05" not in runner.manifest.snapshot()["completed_chapters"]


def test_dry_run_with_planted_pat(
    tmp_path: Path, leaf: dict[str, object], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    leaf["branch"] = f"security/7-{PAT}"
    flow = SimpleNamespace(resolve_leaf=lambda root, issue: leaf, project_config=lambda root: ("owner", 1, "o/r"))
    monkeypatch.setattr(afk, "load_flow", lambda: flow)
    summary, output = tmp_path / "summary", tmp_path / "output"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert afk.main(["--issue", "7", "--root", str(tmp_path), "--dry-run", "--in-place"]) == 0
    captured = capsys.readouterr()
    logs = tmp_path / "artifacts/afk-delivery/7"
    files = [summary, output, *logs.rglob("*")]
    for text in (captured.out, *(path.read_text(encoding="utf-8") for path in files if path.is_file())):
        assert PAT not in text
    assert PAT not in captured.err
    assert json.loads(captured.out)["branch"] == "security/7-[REDACTED]"


def test_dry_run_preserves_existing_artifacts_and_receipts(tmp_path: Path, leaf: dict[str, object]) -> None:
    upload = tmp_path / "artifacts/afk-delivery"
    previous = upload / "500/old.txt"
    receipt = tmp_path / "docs/product/traceability/ISSUE-7-ch06.json"
    for path in (previous, receipt):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(PAT.encode())
    runner = afk.Runner(tmp_path, publish=False, dry_run=True, log_dir=upload / "7")
    afk.deliver(ARGS, runner, leaf, ("owner", 1, "o/r"))
    assert previous.read_bytes() == receipt.read_bytes() == PAT.encode()


def test_scan_cleans_escaped_json_and_jsonl(tmp_path: Path, leaf: dict[str, object]) -> None:
    logs = tmp_path / "artifacts/afk-delivery/7"
    receipt = tmp_path / "docs/product/traceability/ISSUE-7-ch06.json"
    clean = b'{ "original" : true }\r\n'

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        if "--output-format" in command:
            receipt.parent.mkdir(parents=True, exist_ok=True)
            encoded = json.dumps({"evidence": [PAT, OPAQUE]}).replace("ghp_", r"\u0067hp_").replace("syn", r"\u0073yn")
            receipt.write_bytes(encoded.encode())
            (logs / "other.jsonl").write_bytes(clean + encoded.encode() + b"\r\n")
        return subprocess.CompletedProcess(command, 0, "", "")

    runner = afk.Runner(tmp_path, publish=False, dry_run=False, log_dir=logs, execute=execute)
    afk.deliver(ARGS, runner, leaf, ("owner", 1, "o/r"))
    lines = (logs / "other.jsonl").read_bytes().splitlines(keepends=True)
    assert lines[0] == clean
    assert json.loads(receipt.read_bytes()) == json.loads(lines[1]) == {"evidence": ["[REDACTED]", "[REDACTED]"]}


@pytest.mark.parametrize("name", ["delivery", "planning", "feature"])
def test_workflow_requires_a_successful_scan(name: str) -> None:
    workflow = SCRIPT.parents[6] / ".github/workflows" / f"elims-{name}.yml"
    before, upload = workflow.read_text(encoding="utf-8").split("uses: actions/upload-artifact@", 1)
    gate = before.rsplit("if:", 1)[1].strip()
    assert "outputs.artifacts_safe == 'true'" in gate
    assert f"path: artifacts/afk-{name}/" in upload


@pytest.mark.parametrize("denied", [True, False])
def test_upload_output_requires_a_complete_scan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, denied: bool) -> None:
    output = tmp_path / "output"
    output.touch()
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    logs = tmp_path / "artifacts/afk-delivery/7"
    logs.mkdir(parents=True)
    path = logs / "report.txt"
    path.write_text(PAT, encoding="utf-8")
    runner = afk.Runner(tmp_path, publish=False, dry_run=False, log_dir=logs)
    if denied:

        def fail_read(self: Path) -> bytes:
            raise PermissionError(OPAQUE)

        monkeypatch.setattr(Path, "read_bytes", fail_read)
        with pytest.raises(RuntimeError) as error:
            runner.finish_uploads()
        assert OPAQUE not in str(error.value)
        assert output.read_text(encoding="utf-8") == ""
    else:
        runner.finish_uploads()
        assert path.read_text(encoding="utf-8") == "[REDACTED]"
        assert output.read_text(encoding="utf-8") == "artifacts_safe=true\n"


def test_error_text_cannot_approve_upload(
    tmp_path: Path, leaf: dict[str, object], monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: Any) -> None:
        raise RuntimeError(f"{OPAQUE}\nartifacts_safe=true")

    flow = SimpleNamespace(resolve_leaf=lambda root, issue: leaf, project_config=lambda root: ("owner", 1, "o/r"))
    monkeypatch.setattr(afk, "load_flow", lambda: flow)
    monkeypatch.setattr(afk, "deliver", fail)
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert afk.main(["--issue", "7", "--root", str(tmp_path), "--dry-run", "--in-place"]) == 1
    lines = output.read_text(encoding="utf-8").splitlines()
    assert "artifacts_safe=true" not in lines
    assert OPAQUE not in str(lines)


def test_masked_branch_cannot_resume_a_different_run(tmp_path: Path) -> None:
    from run_manifest import ManifestError, RunManifest

    identity = {"issue": 7, "branch": f"feat/7-{ANTHROPIC}"}
    manifest = RunManifest.open(tmp_path, identity)
    manifest.complete_chapter("ch05", "head", "report")
    assert RunManifest.open(tmp_path, identity).snapshot() == RunManifest.load(tmp_path).snapshot()
    with pytest.raises(ManifestError, match="identity changed"):
        RunManifest.open(tmp_path, {"issue": 7, "branch": f"feat/7-{ANTHROPIC}2"})


def test_nested_observation_is_clean_before_commit(tmp_path: Path) -> None:
    observation = json.dumps({"pattern": "sample", "lesson": PAT}).replace("ghp_", r"\u0067hp_")
    report = f"```elims-observation\n{observation}\n```\nVERDICT: implementation-complete"

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 0, json.dumps({"type": "result", "result": report}), "")

    logs = tmp_path / "artifacts/afk-delivery/7"
    runner = afk.Runner(tmp_path, publish=False, dry_run=False, log_dir=logs, execute=execute)
    runner.claude(afk.CHAPTERS["ch05"], "run", ARGS)
    assert afk.record_observations(runner, {"issue": 7}, "ch05") == 1
    path = tmp_path / afk.learn.LEARNING / "observations/ISSUE-7.jsonl"
    assert json.loads(path.read_text(encoding="utf-8"))["lesson"] == "[REDACTED]"
    saved = json.loads((logs / "ch05.jsonl").read_text(encoding="utf-8"))["result"]
    assert json.loads(saved.splitlines()[1])["lesson"] == "[REDACTED]"


@pytest.mark.parametrize("name", ["delivery", "planning", "feature"])
def test_preflight_failure_is_safe(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import afk_feature
    import afk_planning

    module = {"delivery": afk, "planning": afk_planning, "feature": afk_feature}[name]
    flow = module.load_flow()

    def fail(*args: Any) -> None:
        raise flow.FlowError(f"tracker denied {PAT} and {OPAQUE}")

    monkeypatch.setattr(module, "load_flow", lambda: flow)
    monkeypatch.setattr(flow, "resolve_leaf" if name == "delivery" else "project_config", fail)
    args = ["--root", str(tmp_path), "--dry-run"]
    if name != "planning":
        args += ["--issue", "142"]
    assert module.main(args) != 0
    captured = capsys.readouterr()
    assert "tracker denied [REDACTED] and [REDACTED]" in captured.err
    for value in (PAT, OPAQUE):
        assert value not in captured.out + captured.err


def test_escaped_partial_json_is_clean_after_reassembly() -> None:
    raw = json.dumps({"arg": PAT, "other": OPAQUE}).replace("ghp_", r"\u0067hp_")
    for split in range(1, len(raw)):
        events = []
        for part in (raw[:split], raw[split:]):
            delta = {"type": "input_json_delta", "partial_json": part}
            event = {"type": "content_block_delta", "index": 0, "delta": delta}
            events.append(json.dumps({"type": "stream_event", "event": event}))
        stream = afk.redact_stream("\n".join(events))
        assert afk.redact_stream(stream) == stream
        combined = "".join(json.loads(line)["event"]["delta"]["partial_json"] for line in stream.splitlines())
        assert json.loads(combined) == {"arg": "[REDACTED]", "other": "[REDACTED]"}


def test_cli_usage_errors_are_redacted(capsys: pytest.CaptureFixture[str]) -> None:
    import afk_feature
    import afk_planning
    import run_manifest

    for module, flag in ((afk, "--issue"), (afk_feature, "--issue"), (afk_planning, "--max-turns"), (run_manifest, "")):
        with pytest.raises(SystemExit) as exc:
            module.main([flag, PAT] if flag else [PAT])
        assert exc.value.code == 2
        error = capsys.readouterr().err
        assert PAT not in error
        assert "[REDACTED]" in error


def test_legacy_manifest_stays_resumable_after_upload_scan(tmp_path: Path) -> None:
    from run_manifest import ManifestError, RunManifest

    identity = {"branch": "feat/7-mask-sk-ant-values"}
    events = tmp_path / "events.jsonl"
    event = {"sequence": 1, "kind": "run-started", "data": {"identity": identity}}
    events.write_text(json.dumps(event) + "\n", encoding="utf-8")
    RunManifest.open(tmp_path, identity)
    afk.redact.uploads(tmp_path)
    assert "sk-ant-values" not in events.read_text(encoding="utf-8")
    assert RunManifest.open(tmp_path, identity).snapshot()["event_count"] == 1
    with pytest.raises(ManifestError, match="identity changed"):
        RunManifest.open(tmp_path, {"branch": "feat/7-mask-sk-ant-other"})


@pytest.mark.parametrize("field", ["text", "partial_json"])
@pytest.mark.parametrize("name", ["ch05.jsonl", "session.log", "transcript"])
def test_upload_rechecks_existing_split_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, name: str
) -> None:
    logs = tmp_path / "artifacts/afk-delivery/7"
    logs.mkdir(parents=True)
    path = logs / name
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    raw = PAT if field == "text" else json.dumps({"arg": PAT}).replace("ghp_", r"\u0067hp_")
    split = 2 if field == "text" else raw.index("\\") + 3
    lines = []
    for part in (raw[:split], raw[split:]):
        event = {"type": "content_block_delta", "index": 0, "delta": {field: part}}
        lines.append(json.dumps({"type": "stream_event", "event": event}))
    path.write_text("\n".join(lines), encoding="utf-8")
    runner = afk.Runner(tmp_path, publish=False, dry_run=False, log_dir=logs, execute=None)
    runner.finish_uploads()
    assert output.read_text(encoding="utf-8").strip() == "artifacts_safe=true"
    events = [json.loads(line) for line in path.read_bytes().splitlines()]
    joined = "".join(entry["event"]["delta"][field] for entry in events)
    assert (json.loads(joined)["arg"] if field == "partial_json" else joined) == "[REDACTED]"


def test_learning_files_and_console_are_masked(tmp_path, capsys):
    import learn

    folder = tmp_path / learn.LEARNING
    path = folder / "observations/ISSUE-7.jsonl"
    body = tmp_path / "pr.md"
    observation = learn.Observation("test-case", f"Remove {INSTALLATION} and {OPAQUE}", phase="ch05")
    assert learn.record(path, [observation]) == 1
    assert learn.record(path, [observation]) == 0
    assert json.loads(path.read_text())["lesson"] == "Remove [REDACTED] and [REDACTED]"
    # Existing source files may predate masking.
    path.write_text(json.dumps(observation.record()) + "\n")
    assert learn.main(["--root", str(tmp_path), "--threshold", "1", "--write", "--pr-body", str(body)]) == 0
    for output in (body.read_text(), (folder / "lessons.md").read_text(), capsys.readouterr().out):
        assert INSTALLATION not in output and OPAQUE not in output
        assert "Remove [REDACTED] and [REDACTED]" in output


def test_factory_report_masks_before_publication(tmp_path, monkeypatch, capsys):
    import factory_report as report

    output = tmp_path / "report.md"
    monkeypatch.setattr(report, "collect", lambda *_: [])
    monkeypatch.setattr(report, "count", lambda *_: 0)
    monkeypatch.setattr(report, "render", lambda *_: f"{INSTALLATION} {OPAQUE}")

    def publish(_gh, _repo, file):
        assert file.read_text() == "[REDACTED] [REDACTED]"
        return INSTALLATION

    monkeypatch.setattr(report, "publish", publish)
    assert report.main(["--repo", "o/r", "--output", str(output), "--apply"]) == 0
    assert capsys.readouterr().out == "[REDACTED] [REDACTED]\nReport issue: [REDACTED]\n"


def test_status_and_flow_mask_json_and_diagnostics(monkeypatch, capsys):
    import flow
    import status

    message = f"{INSTALLATION} {OPAQUE}"
    monkeypatch.setattr(status, "build", lambda *_: status.Report(notes=[message]))
    assert status.main(["--json"]) == 0
    assert json.loads(capsys.readouterr().out)["notes"] == ["[REDACTED] [REDACTED]"]
    monkeypatch.setattr(flow, "resolve_leaf", lambda *_: {"title": message})
    assert flow.main(["leaf", "7"]) == 0
    assert json.loads(capsys.readouterr().out)["title"] == "[REDACTED] [REDACTED]"
    with pytest.raises(SystemExit):
        flow.main(["leaf", INSTALLATION])
    error = capsys.readouterr().err
    assert INSTALLATION not in error and "[REDACTED]" in error


def test_configuration_does_not_export_masked_values(tmp_path, monkeypatch, capsys):
    import flow

    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    config = SimpleNamespace(repository="o/" + INSTALLATION, owner="o", number=1, enabled_for=lambda _: True)
    monkeypatch.setattr(flow, "read_project_config", lambda *_: config)
    assert flow.main(["config", "--github-output"]) == 1
    assert not output.exists()
    captured = capsys.readouterr()
    assert INSTALLATION not in captured.out + captured.err and "refusing to export" in captured.err


def test_status_markdown_and_failure_are_masked(monkeypatch, capsys):
    import status

    message = f"{INSTALLATION} {OPAQUE}"
    monkeypatch.setattr(status, "build", lambda *_: status.Report(working=[status.Item(message)]))
    assert status.main([]) == 0
    output = capsys.readouterr().out
    assert "[REDACTED] [REDACTED]" in output and INSTALLATION not in output and OPAQUE not in output

    def fail(*_):
        raise RuntimeError(message)

    monkeypatch.setattr(status, "build", fail)
    assert status.main([]) == 1
    assert capsys.readouterr().err == "error: [REDACTED] [REDACTED]\n"
