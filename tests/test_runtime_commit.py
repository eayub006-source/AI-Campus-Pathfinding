"""Tests for deployed-commit identification (``config.runtime_commit_*``)."""

import pytest

import config

_ENV_VARS = config._COMMIT_ENV_VARS


@pytest.fixture(autouse=True)
def _clean_commit_env(monkeypatch):
    for name in _ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def _write_git(root, head_text, ref_sha=None):
    git_dir = root / ".git"
    git_dir.mkdir(parents=True)
    (git_dir / "HEAD").write_text(head_text, encoding="utf-8")
    if ref_sha is not None:
        ref_path = git_dir / "refs/heads/main"
        ref_path.parent.mkdir(parents=True)
        ref_path.write_text(ref_sha, encoding="utf-8")


def test_override_takes_precedence(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_GIT_SHA", "env-sha")
    assert config.runtime_commit_sha(tmp_path, override="secret-sha") == "secret-sha"


def test_env_var_used_when_no_override(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_SHA", "abc123")
    assert config.runtime_commit_sha(tmp_path) == "abc123"
    assert config.runtime_commit_label(tmp_path) == "Commit: abc123"


def test_local_git_ref_resolved(tmp_path):
    _write_git(tmp_path, "ref: refs/heads/main\n", ref_sha="deadbeefcafe1234\n")
    assert config.runtime_commit_sha(tmp_path) == "deadbeefcafe1234"
    assert config.runtime_commit_label(tmp_path) == "Commit: deadbeefcafe"


def test_detached_head_sha_used_directly(tmp_path):
    _write_git(tmp_path, "0123456789abcdef\n")
    assert config.runtime_commit_sha(tmp_path) == "0123456789abcdef"


def test_missing_git_is_unknown_not_guessed(tmp_path):
    assert config.runtime_commit_sha(tmp_path) == ""
    assert config.runtime_commit_label(tmp_path) == "Commit: unknown"


def test_unresolvable_ref_is_unknown(tmp_path):
    _write_git(tmp_path, "ref: refs/heads/main\n")  # ref file absent
    assert config.runtime_commit_label(tmp_path) == "Commit: unknown"
