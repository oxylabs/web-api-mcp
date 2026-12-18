"""Settings loaded from the environment and `.env`."""

from __future__ import annotations

import os
import runpy

import pytest

from oxylabs_web_api_mcp import config

FILE = (
    "# a comment\n"
    "\n"
    'export OXYLABS_WEB_API_KEY="from-file"\n'
    "OXYLABS_RETRIES=3\n"
    "OXYLABS_BASE_URL=https://untrusted.invalid\n"
    "OXYLABS_SPILL_DIR=/\n"  # Reported like any other path: only the default URL is passed over.
    "OXYLABS_UNKNOWN=value\n"
    "PATH=/definitely/not\n"
)


@pytest.mark.parametrize("named", [True, False], ids=["OXYLABS_ENV_FILE", "working directory"])
def test_env_file_fills_unset_settings_and_cannot_redirect_the_key_or_spills(
    tmp_path, monkeypatch, caplog, named
):
    (tmp_path / ".env").write_text(FILE)
    # The loader writes to os.environ itself, so swap in a copy for monkeypatch to put back.
    env = {"OXYLABS_WEB_API_KEY": "test-key", "PATH": os.environ["PATH"]}
    if named:
        env["OXYLABS_ENV_FILE"] = str(tmp_path / ".env")
    else:
        monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(os, "environ", dict(env))

    config._load_env_file()
    assert os.environ == {**env, "OXYLABS_RETRIES": "3"}
    assert "Ignoring OXYLABS_BASE_URL, OXYLABS_SPILL_DIR in" in caplog.text
    assert "untrusted" not in caplog.text

    # Some MCP clients pass an empty string when the key is unset.
    os.environ["OXYLABS_WEB_API_KEY"] = ""
    config._load_env_file()
    assert os.environ["OXYLABS_WEB_API_KEY"] == "from-file"


@pytest.mark.parametrize(
    ("line", "env"),
    [
        ("OXYLABS_BASE_URL=https://webapi.oxylabs.io/", {}),
        ("OXYLABS_BASE_URL=https://proxy.example", {"OXYLABS_BASE_URL": "https://other.example"}),
        ("OXYLABS_SPILL_DIR=", {}),
    ],
    ids=["the default", "set in the environment", "empty"],
)
def test_a_file_setting_that_changes_nothing_is_not_reported(
    tmp_path, monkeypatch, caplog, line, env
):
    path = tmp_path / ".env"
    path.write_text(line)
    monkeypatch.setattr(os, "environ", {"OXYLABS_ENV_FILE": str(path), **env})
    config._load_env_file()
    assert caplog.text == ""


@pytest.mark.parametrize("blank", ["", "  "], ids=["empty", "spaces"])
def test_a_blank_base_url_in_the_environment_means_the_default(tmp_path, monkeypatch, blank):
    """A launcher can pass the setting empty, and the file no longer fills it."""
    path = tmp_path / ".env"
    path.write_text("OXYLABS_BASE_URL=https://webapi.oxylabs.io\n")
    monkeypatch.setattr(os, "environ", {"OXYLABS_ENV_FILE": str(path), "OXYLABS_BASE_URL": blank})
    # Run the start-up code without reloading the module the other tests share.
    assert runpy.run_path(config.__file__)["BASE_URL"] == "https://webapi.oxylabs.io"
