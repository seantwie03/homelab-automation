"""Tests for finding, rendering, and checking shell scripts, with real git and shellcheck."""

import subprocess
from pathlib import Path

import pytest

from check_shell import check

pytestmark = pytest.mark.real_commands

CLEAN = '#!/bin/bash\necho "$HOME"\n'
# shellcheck warns about a variable that nothing uses.
UNUSED = "#!/bin/bash\nunused=1\n"
TEMPLATE = "roles/system/tool/templates/tool.sh.j2"


def write(repo: Path, name: str, text: str) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    write(tmp_path, "host.yml", "- hosts: localhost\n  vars:\n    user: sean\n")
    write(
        tmp_path, "roles/system/tool/defaults/main.yml", 'user: nobody\nhome: "/home/{{ user }}"\n'
    )
    write(tmp_path, "script.sh", CLEAN)
    return tmp_path


def test_clean_scripts_and_templates_pass(repo: Path, capfd: pytest.CaptureFixture[str]) -> None:
    write(repo, TEMPLATE, "#!/bin/bash\n{% if true %}\necho {{ home }}\n{% endif %}\n")
    assert check(repo)
    assert "Checked 1 scripts and 1 templates." in capfd.readouterr().out


@pytest.mark.parametrize("name", ["bad.sh", "no-suffix"])
def test_a_warning_in_a_script_fails(
    repo: Path, capfd: pytest.CaptureFixture[str], name: str
) -> None:
    write(repo, name, UNUSED)
    assert not check(repo)
    assert f"In {name} line 2" in capfd.readouterr().out


def test_a_warning_in_a_template_fails_even_if_the_scripts_pass(
    repo: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    # The value has the playbook's user, which overrides the role's default.
    write(repo, TEMPLATE, "#!/bin/bash\nunused={{ home }}\n")
    assert not check(repo)
    output = capfd.readouterr().out
    assert f"In {TEMPLATE.removesuffix('.j2')} line 2" in output
    assert "unused=/home/sean" in output


def test_an_undefined_variable_fails_and_is_named(
    repo: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    write(repo, TEMPLATE, "#!/bin/bash\necho {{ misspelled }}\n")
    assert not check(repo)
    error = capfd.readouterr().err
    assert TEMPLATE in error
    assert "misspelled" in error


def test_ignored_and_other_files_are_skipped(repo: Path, capfd: pytest.CaptureFixture[str]) -> None:
    write(repo, ".gitignore", "ignored.sh\n")
    write(repo, "ignored.sh", UNUSED)
    write(repo, "notes.txt", "unused=1\n")
    assert check(repo)
    assert "Checked 1 scripts and 0 templates." in capfd.readouterr().out
