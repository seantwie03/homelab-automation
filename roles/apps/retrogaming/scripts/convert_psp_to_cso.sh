#!/usr/bin/env bash
set -euo pipefail

if [ $# -ne 1 ]; then
    echo "usage: $0 <psp_roms_directory>" >&2
    exit 1
fi

roms_dir="$1"

if [ ! -d "$roms_dir" ]; then
    echo "error: directory '$roms_dir' does not exist" >&2
    exit 1
fi

image="localhost/maxcso:latest"

if ! podman image exists "$image"; then
    echo "error: podman image '${image}' not found — build it first:" >&2
    echo "  podman build -t maxcso -f $(dirname "$0")/maxcso-Dockerfile" >&2
    exit 1
fi

for iso_file in "$roms_dir"/*.iso; do
    [ -e "$iso_file" ] || continue

    base="${iso_file%.iso}"
    cso_file="${base}.cso"

    if [ -f "$cso_file" ]; then
        echo "skipping: $(basename "$cso_file") already exists"
        continue
    fi

    echo "converting: $(basename "$iso_file")"
    # SELinux would keep the container from the ROMs, unless they were relabeled.
    nice -n 19 podman run --rm \
        --security-opt label=disable \
        -v "${roms_dir}:/roms" \
        "$image" \
        --block=2048 \
        --threads=4 \
        --quiet \
        "/roms/$(basename "$iso_file")" -o "/roms/$(basename "$cso_file")"
    echo "created: $(basename "$cso_file")"
done

echo "done"
