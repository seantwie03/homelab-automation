"""Tests for the files that a sync sends, with real git and rsync on local directories."""

import stat
import subprocess
from pathlib import Path

import pytest

from vm_runner import SystemRunner, list_repo_files, sync_files

pytestmark = pytest.mark.real_commands


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "work"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    write(root, ".gitignore", "machine-specific.conf\n.logs/*\n")
    write(root, "tracked.yml", "tracked")
    write(root, "deleted.yml", "deleted")
    write(root, "forced/machine-specific.conf", "tracked although ignored")
    subprocess.run(["git", "add", "--force", "."], cwd=root, check=True)
    write(root, "new.yml", "new")
    write(root, "kitty/machine-specific.conf", "this workstation's")
    (root / "link").symlink_to("/nonexistent")
    (root / "deleted.yml").unlink()
    return root


@pytest.fixture
def vm(tmp_path: Path) -> Path:
    root = tmp_path / "vm"
    write(root, "deleted.yml", "old")
    write(root, "old-role/tasks/main.yml", "old")
    write(root, "kitty/machine-specific.conf", "the VM's")
    write(root, ".git/HEAD", "the VM's")
    return root


def test_only_what_a_pull_would_bring_is_listed(repo: Path) -> None:
    assert list_repo_files(SystemRunner(), repo) == [
        ".gitignore",
        "forced/machine-specific.conf",
        "link",
        "new.yml",
        "tracked.yml",
    ]


def test_files_are_sent_and_deleted_ones_removed(repo: Path, vm: Path) -> None:
    sync_files(SystemRunner(), repo, f"{vm}/")
    assert (vm / "new.yml").read_text() == "new"
    assert (vm / "forced/machine-specific.conf").exists()
    assert (vm / "link").is_symlink()
    assert not (vm / "deleted.yml").exists()
    assert not (vm / "old-role").exists()


def test_the_vm_keeps_its_ignored_files_and_history(repo: Path, vm: Path) -> None:
    sync_files(SystemRunner(), repo, f"{vm}/")
    assert (vm / "kitty/machine-specific.conf").read_text() == "the VM's"
    assert (vm / ".git/HEAD").read_text() == "the VM's"


def test_directories_get_the_repositorys_modes(repo: Path, vm: Path) -> None:
    repo.chmod(0o775)
    (repo / "forced").chmod(0o750)
    sync_files(SystemRunner(), repo, f"{vm}/")
    assert stat.S_IMODE(vm.stat().st_mode) == 0o775
    assert stat.S_IMODE((vm / "forced").stat().st_mode) == 0o750
