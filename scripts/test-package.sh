#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
archive="${1:?Usage: bash scripts/test-package.sh path/to/kostal-version.zip}"
archive="$(realpath -- "$archive")"
if [[ ! -f "$archive" ]]; then
    printf 'Package not found: %s\n' "$archive" >&2
    exit 1
fi
if [[ "$(podman ps --filter 'name=^piko-kostal-dev$' --format '{{.Names}}')" != piko-kostal-dev ]]; then
    printf 'Start HA and the simulator before running package tests.\n' >&2
    exit 1
fi
legacy_archive="$project_dir/.local/dist/kostal-legacy-1.4.0.zip"
git -C "$project_dir" archive --format=zip \
    --output="$legacy_archive" 0352657 custom_components/kostal

for version in 2026.3.0 2026.10.2; do
    podman run --rm \
        --name "ha-kostal-package-${version//./-}" \
        --network container:ha-kostal-dev \
        --tmpfs /config \
        --volume "$project_dir/dev:/tests:ro,z" \
        --volume "$archive:/artifacts/kostal.zip:ro,z" \
        --volume "$legacy_archive:/artifacts/legacy.zip:ro,z" \
        --entrypoint /bin/sh \
        "ghcr.io/home-assistant/home-assistant:$version" -ec '
            python -m zipfile -e /artifacts/kostal.zip /config/custom_components
            cd /config
            export PYTHONPATH=/config
            hass --version
            python -c "import importlib.util; assert importlib.util.find_spec(\"kostalpiko\") is None; print(\"PASS: kostalpiko is not installed\")"
            python -m compileall -q /config/custom_components/kostal
            python /tests/test_piko_client.py
            python /tests/check_piko_homeassistant.py
            python -m zipfile -e /artifacts/legacy.zip /legacy
            python -m pip install --target /legacy-deps --no-deps kostalpiko==0.6
            PYTHONPATH=/legacy-deps:/legacy python /tests/check_upgrade.py legacy
            python /tests/check_upgrade.py current
        '
done
