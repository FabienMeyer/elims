"""Offline Git fixtures for the delivery job boundary."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SHARED = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SHARED / "scripts"), str(SHARED)]


def git(root, *args):
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=root,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def pair(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-q", "-b", "main")
    git(source, "config", "user.name", "Fixture")
    git(source, "config", "user.email", "fixture@example.invalid")
    (source / "sample").write_text("before\n")
    git(source, "add", ".")
    git(source, "commit", "-qm", "base")
    base = git(source, "rev-parse", "HEAD")
    trusted = tmp_path / "trusted"
    git(tmp_path, "clone", "-q", str(source), str(trusted))
    test = source / "test_red.py"
    test.write_text("assert False\n")
    git(source, "add", "test_red.py")
    tree = git(source, "write-tree")
    red = git(source, "commit-tree", tree, "-p", base, "-m", "untrusted description")
    git(source, "update-ref", "refs/elims/red/ISSUE-42", red)
    git(source, "restore", "--staged", "test_red.py")
    test.unlink()
    (source / "sample").write_text("after\n")
    (source / "receipt.json").write_text('{"result":"ok"}')
    return source, trusted, tmp_path / "artifact", base


def send(pair):
    from runner_session import export_chapter

    source, _, target, base = pair
    export_chapter(
        source,
        target,
        base,
        42,
        "ch05",
        "implementation-complete",
        '{"message":"ghp_fakeSecret123"}\n',
        "VERDICT: implementation-complete\n",
    )


def receive(pair):
    from runner_publication import inspect_chapter

    _, trusted, target, base = pair
    return inspect_chapter(trusted, target, base, 42, "ch05")


def test_round_trip_preserves_trusted_checkout(pair):
    source, trusted, _, base = pair
    send(pair)
    result = receive(pair)
    assert result.verdict == "implementation-complete"
    assert b"after" in result.patch and b"receipt.json" in result.patch
    assert "fakeSecret" not in result.stream
    assert git(trusted, "rev-parse", "HEAD") == base
    assert git(trusted, "status", "--porcelain") == ""
    assert git(source, "diff", "--cached", "--name-only") == ""
    assert not (trusted / "receipt.json").exists()


@pytest.mark.parametrize(
    "field,value",
    [
        ("issue", 43),
        ("chapter", "ch06"),
        ("base", "0" * 40),
        ("head", "0" * 40),
        ("verdict", "unknown"),
        ("version", True),
    ],
)
def test_wrong_identity(pair, field, value):
    send(pair)
    outcome = pair[2] / "outcome.json"
    data = json.loads(outcome.read_text())
    data[field] = value
    outcome.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        receive(pair)


@pytest.mark.parametrize("name", ["candidate.bundle", "session.jsonl", "report.md", "extra"])
def test_artifact_change(pair, name):
    send(pair)
    path = pair[2] / name
    with path.open("ab") as handle:
        handle.write(b"altered")
    with pytest.raises(ValueError):
        receive(pair)


def test_link_is_not_an_artifact(pair):
    send(pair)
    report = pair[2] / "report.md"
    copy = report.rename(pair[2].parent / "outside")
    report.symlink_to(copy)
    with pytest.raises(ValueError):
        receive(pair)


@pytest.mark.parametrize(
    "name,value",
    [
        ("config", "ghp_fixtureKey"),
        ("config", "fixture-private-value"),
        (".github/workflows/test.yml", "name: forbidden"),
        ("link", None),
    ],
)
def test_unsafe_candidate_never_released(pair, monkeypatch, name, value):
    monkeypatch.setenv("FAKE_API_KEY", "fixture-private-value")
    path = pair[0] / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if value is None:
        path.symlink_to("../outside")
    else:
        path.write_text(value)
    with pytest.raises(ValueError):
        send(pair)
    assert not pair[2].exists()


def test_second_scan_uses_publishers_own_values(pair, monkeypatch):
    (pair[0] / "sample").write_text("fixture-private-value")
    send(pair)
    monkeypatch.setenv("FAKE_API_KEY", "fixture-private-value")
    with pytest.raises(ValueError):
        receive(pair)


def test_no_intermediate_history_in_bundle(pair):
    source, _, _, _ = pair
    git(source, "add", ".")
    git(source, "commit", "-qm", "ghp_notForPublication")
    send(pair)
    result = receive(pair)
    assert b"ghp_notForPublication" not in result.patch


def test_encoded_secret_in_receipt(pair):
    (pair[0] / "receipt.json").write_text(r'{"key":"gh\u0070_fixtureKey"}')
    with pytest.raises(ValueError):
        send(pair)
    assert not pair[2].exists()


def test_duplicate_record_fields(pair):
    send(pair)
    path = pair[2] / "outcome.json"
    path.write_text('{"issue":99,' + path.read_text()[1:])
    with pytest.raises(ValueError):
        receive(pair)


def test_valid_digest_cannot_override_report(pair):
    import hashlib

    send(pair)
    report = pair[2] / "report.md"
    report.write_text("VERDICT: implementation-blocked")
    path = pair[2] / "outcome.json"
    data = json.loads(path.read_text())
    data["sha256"]["report.md"] = hashlib.sha256(report.read_bytes()).hexdigest()
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        receive(pair)


def test_publish_step_does_not_load_session_client(pair, monkeypatch):
    send(pair)
    monkeypatch.setitem(sys.modules, "runner_session", None)
    monkeypatch.setitem(sys.modules, "session_stream", None)
    assert receive(pair).verdict == "implementation-complete"


def test_candidate_applies_to_separate_worktree(pair, tmp_path):
    send(pair)
    result = receive(pair)
    candidate = tmp_path / "candidate"
    git(pair[1], "worktree", "add", "-q", "--detach", str(candidate), pair[3])
    subprocess.run(["git", "apply", "--index", "-"], cwd=candidate, input=result.patch, check=True)  # noqa: S607
    assert (candidate / "sample").read_text() == "after\n"
    assert json.loads((candidate / "receipt.json").read_text()) == {"result": "ok"}
    assert (pair[1] / "sample").read_text() == "before\n"


@pytest.mark.parametrize(
    "verdict",
    [
        "session-transient",
        "session-error",
        "session-max-turns",
        "session-timeout",
        "session-cancelled",
        "session-harness-error",
    ],
)
def test_session_failure_never_transfers_candidate(pair, verdict):
    from runner_session import export_chapter

    source, _, artifact, base = pair
    export_chapter(source, artifact, base, 42, "ch05", verdict, "ghp_fakeSecret", "")
    assert not (artifact / "candidate.bundle").exists()
    result = receive(pair)
    assert result.verdict == verdict
    assert result.patch == b""
    assert "fakeSecret" not in result.stream


def test_failure_summary_is_typed_and_contains_no_client_output(pair):
    from runner_session import SessionOutcome, export_chapter

    source, _, artifact, base = pair
    state = SessionOutcome(2, "missing", True, None, "sensitive", init_failed=True)
    export_chapter(source, artifact, base, 42, "ch05", "session-error", "sensitive", "", outcome=state)
    assert receive(pair).diagnostic == "init-failed"
    assert "sensitive" not in (artifact / "stop.json").read_text()


def test_red_rebuild_preserves_tree_only(pair):
    from runner_publication import rebuild_red

    source, trusted, _, base = pair
    send(pair)
    result = receive(pair)
    commit = rebuild_red(trusted, base, result)
    assert git(trusted, "rev-parse", commit + "^{tree}") == git(source, "rev-parse", "refs/elims/red/ISSUE-42^{tree}")
    assert git(trusted, "rev-parse", commit + "^") == base
    assert git(trusted, "status", "--porcelain") == ""
    assert "untrusted" not in git(trusted, "show", "-s", "--format=%s", commit)


@pytest.mark.parametrize("bad", ["missing", "production", "parent"])
def test_red_rejects_untrusted_snapshot(pair, bad):
    source, _, _, base = pair
    ref = "refs/elims/red/ISSUE-42"
    if bad == "missing":
        git(source, "update-ref", "-d", ref)
    elif bad == "parent":
        git(source, "update-ref", ref, base)
    else:
        git(source, "add", "sample")
        git(source, "update-ref", ref, git(source, "commit-tree", git(source, "write-tree"), "-p", base, "-m", "bad"))
    with pytest.raises(ValueError):
        send(pair)


@pytest.mark.parametrize(
    ("payload", "reason"),
    [
        (b"\x89PNG\x00\xff", "unsupported binary"),
        (b"\xff\x00private-fixture\x80", "unsafe"),
        (b"\xffghp_" + b"A" * 36, "unsafe"),
        (b'{"value":"private-fixtu\\u0072e"}', "unsafe"),
    ],
)
def test_rejection_names_only_the_checked_path(pair, monkeypatch, payload, reason):
    monkeypatch.setenv("TEST_SECRET", "private-fixture")
    (pair[0] / "asset.png").write_bytes(payload)
    with pytest.raises(ValueError, match=reason + r" delivery content in asset\.png") as error:
        send(pair)
    assert "private-fixture" not in str(error.value)
    assert not pair[2].exists()


def test_repository_lockfile_round_trip(pair):
    (pair[0] / "uv.lock").write_bytes((SHARED.parents[4] / "uv.lock").read_bytes())
    send(pair)
    assert b"ghp_import-" in receive(pair).patch


def png_fixture(rows, width=2, height=1, extra=b""):
    import struct
    import zlib

    def chunk(kind, value):
        return struct.pack(">I", len(value)) + kind + value + struct.pack(">I", zlib.crc32(kind + value))

    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + extra
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def test_png_survives_publication_patch(pair):
    raw = png_fixture(b"\0\xff\x80")
    (pair[0] / "icon.png").write_bytes(raw)
    send(pair)
    result = receive(pair)
    subprocess.run(["git", "apply", "--index", "-"], cwd=pair[1], input=result.patch, check=True)  # noqa: S607
    assert (pair[1] / "icon.png").read_bytes() == raw


@pytest.mark.parametrize(
    "raw",
    [
        b"not a PNG",
        png_fixture(b"\0ab") + b"extra",
        png_fixture(b"\0ab")[:-1] + b"x",
        png_fixture(b"\1ab"),
        png_fixture(b"\0ab", extra=b"metadata"),
        png_fixture(b"\0abc"),
        png_fixture(b"\0ab", 16384, 16384),
        png_fixture(b"\0ghp_" + b"A" * 36, 40),
    ],
)
def test_png_invalid_or_unsafe_never_released(pair, raw):
    (pair[0] / "icon.png").write_bytes(raw)
    with pytest.raises(ValueError, match=r"delivery content in icon\.png"):
        send(pair)
    assert not pair[2].exists()


def test_publisher_rescans_pixels_across_rows(pair, monkeypatch):
    (pair[0] / "icon.png").write_bytes(png_fixture(b"\0secret\0marker", 6, 2))
    send(pair)
    monkeypatch.setenv("TEST_SECRET", "secretmarker")
    with pytest.raises(ValueError, match=r"unsafe delivery content in icon\.png"):
        receive(pair)


@pytest.mark.parametrize(("name", "mode"), [("image.bin", 0o644), ("image.png", 0o755)])
def test_binary_exception_needs_png_path_and_regular_mode(pair, name, mode):
    path = pair[0] / name
    path.write_bytes(png_fixture(b"\0ab"))
    path.chmod(mode)
    with pytest.raises(ValueError, match="unsupported binary"):
        send(pair)
    assert not pair[2].exists()
