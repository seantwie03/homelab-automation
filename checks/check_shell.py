"""Run shellcheck on every shell script, including those that are Ansible templates.

A template is rendered first, with the variables of the playbooks and of its
role, into a temporary directory. No playbook runs.
"""

import re
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path

from ansible.errors import AnsibleError
from ansible.parsing.dataloader import DataLoader
from ansible.plugins.loader import init_plugin_loader
from ansible.template import Templar, trust_as_template

SHELL_SUFFIXES = (".sh", ".bash")
SHELL_SHEBANG = re.compile(rb"#!.*\b(ba)?sh\b")
# Stands in for the facts that Ansible gathers on a host.
FACTS = {"hostname": "host"}


def list_repo_files(repo: Path) -> list[Path]:
    """List the files that are tracked, or new and not ignored by Git."""
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    listed = subprocess.run(command, cwd=repo, check=True, capture_output=True, text=True)
    names = sorted({name for name in listed.stdout.split("\0") if name})
    # Git still lists a tracked file that was deleted but not committed.
    return [Path(name) for name in names if (repo / name).is_file()]


def is_shell(repo: Path, file: Path) -> bool:
    """Whether a file, or what a template renders to, is a shell script."""
    if file.name.removesuffix(".j2").endswith(SHELL_SUFFIXES):
        return True
    with (repo / file).open("rb") as script:
        return SHELL_SHEBANG.match(script.readline(200)) is not None


def load_yaml(path: Path) -> object:
    """Read a YAML file whose strings may be templates. A missing file is None."""
    if not path.is_file():
        return None
    return DataLoader().load_from_file(str(path), trusted_as_template=True)


def as_variables(value: object) -> dict[str, object]:
    """Return a mapping of variables, or an empty one for anything else."""
    return {str(key): item for key, item in value.items()} if isinstance(value, Mapping) else {}


def read_play_variables(repo: Path) -> dict[str, object]:
    """Return the variables of all hosts' playbooks together."""
    variables: dict[str, object] = {}
    for playbook in sorted(repo.glob("[!.]*.yml")):
        plays = load_yaml(playbook)
        for play in plays if isinstance(plays, list) else []:
            variables |= as_variables(as_variables(play).get("vars"))
    return variables


def role_variables(
    repo: Path, role: Path, play_variables: Mapping[str, object]
) -> dict[str, object]:
    """Return what a role's templates can use, in Ansible's order of precedence."""
    roles = (repo / "roles/system/core", repo / role)
    variables: dict[str, object] = {"ansible_facts": FACTS}
    for path in roles:
        variables |= as_variables(load_yaml(path / "defaults/main.yml"))
    variables |= play_variables
    for path in roles:
        variables |= as_variables(load_yaml(path / "vars/main.yml"))
    return variables | {"role_path": str(repo / role)}


def render(repo: Path, template: Path, play_variables: Mapping[str, object]) -> str:
    """Render a role's template. An undefined variable is an AnsibleError."""
    role = Path(*template.parts[:3])  # roles/CATEGORY/ROLE
    templar = Templar(loader=DataLoader(), variables=role_variables(repo, role, play_variables))
    text = (repo / template).read_text(encoding="utf-8")
    return str(templar.template(trust_as_template(text))).rstrip("\n") + "\n"


def shellcheck(directory: Path, files: Iterable[Path]) -> bool:
    """Whether the scripts have no errors or warnings. shellcheck prints those."""
    names = [str(file) for file in files]
    if not names:
        return True
    command = ["shellcheck", "--severity=warning", "--", *names]
    return subprocess.run(command, cwd=directory, check=False).returncode == 0


def check(repo: Path) -> bool:
    """Check all scripts and templates, and return whether they passed."""
    scripts = [file for file in list_repo_files(repo) if is_shell(repo, file)]
    templates = [file for file in scripts if file.suffix == ".j2"]
    passed = shellcheck(repo, [file for file in scripts if file.suffix != ".j2"])

    play_variables = read_play_variables(repo)
    rendered: list[Path] = []
    with tempfile.TemporaryDirectory() as name:
        directory = Path(name)
        for template in templates:
            try:
                text = render(repo, template, play_variables)
            except AnsibleError as error:
                print(f"{template}: cannot render: {error}", file=sys.stderr)
                passed = False
                continue
            # shellcheck prints this path, so it is the template's without .j2.
            script = template.with_suffix("")
            (directory / script).parent.mkdir(parents=True, exist_ok=True)
            (directory / script).write_text(text, encoding="utf-8")
            rendered.append(script)
        passed = shellcheck(directory, rendered) and passed

    print(f"Checked {len(scripts) - len(templates)} scripts and {len(rendered)} templates.")
    return passed


def main() -> int:
    init_plugin_loader()
    return 0 if check(Path(__file__).resolve().parent.parent) else 1


if __name__ == "__main__":
    sys.exit(main())
