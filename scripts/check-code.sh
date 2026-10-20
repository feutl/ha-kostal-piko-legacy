#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
podman run --rm \
    --volume "$project_dir:/source:ro,z" \
    --workdir /source \
    --entrypoint /bin/sh \
    ghcr.io/home-assistant/home-assistant:2026.3.0 -ec '
        python -m pip install --target /tools -r /source/dev/requirements-dev.txt
        export PYTHONPATH=/tools:/source
        /tools/bin/ruff check --no-cache custom_components/kostal
        /tools/bin/ruff format --check --no-cache custom_components/kostal
        python -m pyright --pythonpath /usr/local/bin/python --project /source/pyproject.toml
    '
