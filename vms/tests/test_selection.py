"""Tests for running only parts of a playbook."""

import pytest
import yaml

from vm_runner import (
    BadInputError,
    Paths,
    RoleName,
    Selection,
    as_list,
    as_mapping,
    select_from_playbook,
)


def select(paths: Paths, *roles: str, pre_tasks: bool = False) -> dict[str, object]:
    selection = Selection(roles=tuple(RoleName(role) for role in roles), pre_tasks=pre_tasks)
    parsed: object = yaml.safe_load(select_from_playbook(paths.repo, "host.yml", selection))
    return as_mapping(as_list(parsed, "playbook")[0], "play")


def test_a_role_runs_after_core_with_the_plays_settings(paths: Paths) -> None:
    play = select(paths, "dnf")
    assert play["roles"] == [{"role": "core"}, {"role": "dnf"}]
    assert play["vars"] == {"user": "sean"}
    assert play["become"] is True
    assert "pre_tasks" not in play


def test_a_role_keeps_its_own_variables(paths: Paths) -> None:
    roles = select(paths, "games")["roles"]
    assert roles == [{"role": "core"}, {"role": "games", "vars": {"user": "player"}}]


def test_roles_run_in_the_playbooks_order(paths: Paths) -> None:
    assert select(paths, "fonts", "dnf")["roles"] == [{"role": "core"}, {"role": "dnf"}, "fonts"]


def test_a_role_that_the_playbook_lacks_comes_last(paths: Paths) -> None:
    roles = select(paths, "extra", "dnf", "extra")["roles"]
    assert roles == [{"role": "core"}, {"role": "dnf"}, {"role": "extra"}]


def test_core_is_not_added_twice(paths: Paths) -> None:
    assert select(paths, "core")["roles"] == [{"role": "core"}]


def test_pre_tasks_run_alone(paths: Paths) -> None:
    play = select(paths, pre_tasks=True)
    assert len(as_list(play["pre_tasks"], "pre_tasks")) == 1
    assert "roles" not in play


def test_an_unknown_role_gets_a_suggestion(paths: Paths) -> None:
    with pytest.raises(BadInputError, match="no role font, did you mean fonts"):
        select(paths, "font")


def test_missing_pre_tasks_are_bad_input(paths: Paths) -> None:
    (paths.repo / "host.yml").write_text("- hosts: localhost\n", encoding="utf-8")
    with pytest.raises(BadInputError, match="no pre_tasks"):
        select(paths, pre_tasks=True)


def test_several_plays_are_refused(paths: Paths) -> None:
    (paths.repo / "host.yml").write_text("- hosts: a\n- hosts: b\n", encoding="utf-8")
    with pytest.raises(BadInputError, match="2 plays"):
        select(paths, "dnf")
