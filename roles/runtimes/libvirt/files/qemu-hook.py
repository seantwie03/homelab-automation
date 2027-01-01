#!/usr/bin/python3
"""Refuses to start a VM that reaches into the host.

libvirt runs this as root, as /etc/libvirt/hooks/qemu, with the VM's whole
definition on standard input. If it fails before the VM starts, libvirt does
not start the VM, and reports what this wrote to standard error.
"""

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path

IMAGES_DIR = Path("/var/lib/libvirt/images")
# Where virt-install puts an installer's kernel, and where firmware is.
BOOT_DIRS = (
    IMAGES_DIR,
    Path("/var/lib/libvirt/boot"),
    Path("/var/lib/libvirt/qemu/nvram"),
    Path("/usr/share"),
)
# libvirt's own sockets, such as the one for the guest agent.
SOCKET_DIRS = (Path("/run/libvirt"), Path("/var/lib/libvirt/qemu"))
QEMU_NAMESPACE = "{http://libvirt.org/schemas/domain/qemu/1.0}"
VIRTIO_WIN_ISO = Path("/usr/share/virtio-win/virtio-win.iso")

# Devices that pass something of the host's to the VM.
HOST_DEVICES = {
    "./devices/filesystem": "a shared host directory",
    "./devices/hostdev": "a host device",
    "./devices/interface[@type='hostdev']": "a host network device",
    "./devices/input[@type='passthrough']": "a host input device",
    "./devices/input[@type='evdev']": "a host input device",
    "./devices/smartcard[@mode='host']": "a host smartcard reader",
    "./devices/tpm/backend[@type='passthrough']": "the host's TPM",
    "./devices/*[@type='dev']": "a host character device",
    "./devices/*[@type='file']/source[@path]": "a port that writes to a host file",
    "./devices/*[@type='pipe']": "a port that uses a host pipe",
    "./devices/*/log": "a log in a host file",
    "./devices/memory/source/path": "memory from a host file",
    f"./{QEMU_NAMESPACE}commandline": "raw QEMU options",
    f"./{QEMU_NAMESPACE}override": "raw QEMU options",
}


def is_inside(path: str, directories: tuple[Path, ...]) -> bool:
    """Whether PATH, with symlinks resolved, is in one of DIRECTORIES."""
    resolved = Path(path).resolve()
    return any(resolved.is_relative_to(directory) for directory in directories)


def is_allowed_image(path: str) -> bool:
    """Whether PATH, with symlinks resolved, is an image that VMs may use."""
    return is_inside(path, (IMAGES_DIR,)) or Path(path).resolve() == VIRTIO_WIN_ISO.resolve()


def backing_files(path: str, image_format: str) -> Iterator[str]:
    """Yields the other files that a qcow2 image at PATH reads from."""
    if image_format != "qcow2" or not Path(path).exists():
        return
    command = [
        "qemu-img",
        "info",
        "--force-share",
        "--backing-chain",
        "--output=json",
        "-f",
        image_format,
        path,
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        sys.exit(f"cannot tell which files {path} is based on: {result.stderr.strip()}")
    for image in json.loads(result.stdout):
        yield image["filename"]
        data_file = image.get("format-specific", {}).get("data", {}).get("data-file")
        if data_file:
            yield str(Path(image["filename"]).parent / data_file)


def disk_problems(disk: ET.Element) -> Iterator[str]:
    """Yields each source of DISK, or of an image it is based on, that is not allowed."""
    driver = disk.find("driver")
    image_format = "raw" if driver is None else driver.get("type", "raw")
    for source in disk.iter("source"):
        path = source.get("file")
        if path is None:
            yield f"a disk that is not an image file: {source.attrib}"
        elif not is_allowed_image(path):
            yield f"a disk outside {IMAGES_DIR}: {path}"
    top = disk.find("source")
    if top is not None and (path := top.get("file")) and is_allowed_image(path):
        for file in backing_files(path, image_format):
            if not is_allowed_image(file):
                yield f"a disk based on a file outside {IMAGES_DIR}: {file}"


def file_problems(domain: ET.Element) -> Iterator[str]:
    """Yields each program, boot file, or socket of DOMAIN that is not in its usual place."""
    for emulator in domain.iterfind("./devices/emulator"):
        path = Path(emulator.text or "")
        if path.parent != Path("/usr/bin") or not path.name.startswith("qemu-"):
            yield f"an unknown emulator: {path}"
    for tag in ("kernel", "initrd", "dtb", "loader", "nvram", "acpi/table"):
        for element in domain.iterfind(f"./os/{tag}"):
            files = [
                element.text,
                element.get("template"),
                *(source.get("file") for source in element.iter("source")),
            ]
            for file in files:
                if file and file.strip() and not is_inside(file.strip(), BOOT_DIRS):
                    yield f"a boot file in an unexpected place: {file.strip()}"
    for source in domain.iterfind("./devices/*[@type='unix']/source[@path]"):
        path = source.get("path", "")
        if not is_inside(path, SOCKET_DIRS):
            yield f"a host socket: {path}"


def find_problems(domain: ET.Element) -> list[str]:
    """Returns what in DOMAIN reaches into the host."""
    problems = [
        problem for disk in domain.iterfind("./devices/disk") for problem in disk_problems(disk)
    ]
    problems += [
        description for path, description in HOST_DEVICES.items() if domain.find(path) is not None
    ]
    problems += file_problems(domain)
    return problems


def main() -> int:
    # Only before a start. If the hook failed when virtqemud restarts and
    # reconnects to a running VM, libvirt would stop that VM.
    if sys.argv[2:4] != ["prepare", "begin"]:
        return 0
    problems = find_problems(ET.fromstring(sys.stdin.read()))
    if problems:
        print(
            f"{sys.argv[0]} refuses to start {sys.argv[1]}, which has {'; '.join(problems)}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
