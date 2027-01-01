"""What the user can do with Podman."""

from capabilities import run

IMAGE = "registry.fedoraproject.org/fedora-minimal"


def test_a_rootless_container_runs() -> None:
    # The first time, it downloads the image.
    output = run(f"podman run --rm --quiet {IMAGE} cat /etc/os-release", timeout=180)
    assert "ID=fedora" in output
    assert run("podman info --format '{{.Host.Security.Rootless}}'").strip() == "true"
