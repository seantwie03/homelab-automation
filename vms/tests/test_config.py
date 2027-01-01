"""Tests for reading the fleet, versions, and collections."""

import json
from pathlib import Path

import pytest

from vm_runner import (
    BadInputError,
    Collection,
    CollectionName,
    Paths,
    VmName,
    find_local_collections,
    load_vm_targets,
    read_ansible_version,
    read_required_collections,
)

POSIX = Collection(name=CollectionName("ansible.posix"), version="2.1.0")


def install(root: Path, name: str, version: str, **dependencies: str) -> None:
    manifest = root / name.replace(".", "/") / "MANIFEST.json"
    manifest.parent.mkdir(parents=True)
    names = {key.replace("_", "."): value for key, value in dependencies.items()}
    info = {"collection_info": {"version": version, "dependencies": names}}
    manifest.write_text(json.dumps(info), encoding="utf-8")


def test_a_vm_gets_its_host_and_playbook(paths: Paths) -> None:
    targets = load_vm_targets(paths.fleet_config)
    assert targets[VmName("host-vm")].playbook == "host.yml"
    assert targets[VmName("host-vm")].root_ssh_host == "host-vm-root"
    assert targets[VmName("other-vm")].playbook == "special.yml"


@pytest.mark.parametrize("text", ["not toml", "vms = 1", "[vms]\nx = 1"])
def test_a_wrong_fleet_file_is_bad_input(tmp_path: Path, text: str) -> None:
    config = tmp_path / "kslauncher.toml"
    config.write_text(text, encoding="utf-8")
    with pytest.raises(BadInputError):
        load_vm_targets(config)


def test_the_ansible_version_comes_from_the_role(paths: Paths) -> None:
    assert read_ansible_version(paths.repo) == "2.22.1"


def test_an_ansible_version_that_yaml_reads_as_a_number_is_refused(paths: Paths) -> None:
    defaults = paths.repo / "roles/system/ansible_pull/defaults/main.yml"
    defaults.write_text("ansible_pip_version: 2.20\n", encoding="utf-8")
    with pytest.raises(BadInputError, match="not a string"):
        read_ansible_version(paths.repo)


def test_pinned_collections_are_read(paths: Paths) -> None:
    assert read_required_collections(paths.repo) == [POSIX]


@pytest.mark.parametrize("entry", ["name: posix", "name: ansible.posix"])
def test_a_collection_without_full_name_or_version_is_refused(paths: Paths, entry: str) -> None:
    requirements = paths.repo / "collections/requirements.yml"
    requirements.write_text(f"collections:\n  - {entry}\n", encoding="utf-8")
    with pytest.raises(BadInputError):
        read_required_collections(paths.repo)


def test_local_collections_include_dependencies(paths: Paths) -> None:
    install(paths.collections, "ansible.posix", "2.1.0", community_base=">=1.0")
    install(paths.collections, "community.base", "1.2.0", ansible_posix="*")
    found = find_local_collections([POSIX], paths.collections)
    assert found == ["ansible/posix", "community/base"]


def test_a_missing_or_outdated_collection_means_none(paths: Paths) -> None:
    assert find_local_collections([POSIX], paths.collections) is None
    install(paths.collections, "ansible.posix", "2.0.0")
    assert find_local_collections([POSIX], paths.collections) is None


def test_a_missing_dependency_means_none(paths: Paths) -> None:
    install(paths.collections, "ansible.posix", "2.1.0", community_base=">=1.0")
    assert find_local_collections([POSIX], paths.collections) is None
