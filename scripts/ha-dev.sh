#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
config_dir="$project_dir/.local/ha"
container_name="ha-kostal-dev"
image="${HA_IMAGE:-ghcr.io/home-assistant/home-assistant:2026.10.2}"
simulator_name="piko-kostal-dev"

case "${1:-start}" in
    start)
        mkdir -p "$config_dir"
        if [[ ! -f "$config_dir/configuration.yaml" ]]; then
            cp "$project_dir/dev/configuration.yaml" "$config_dir/configuration.yaml"
        fi
        if podman container exists "$container_name"; then
            podman start "$container_name"
        else
            podman run --detach \
                --name "$container_name" \
                --publish 127.0.0.1:18123:8123 \
                --volume "$config_dir:/config:Z" \
                --volume "$project_dir/custom_components:/config/custom_components:ro,z" \
                "$image"
        fi
        printf 'Home Assistant: http://127.0.0.1:18123 (startup may take a minute)\n'
        ;;
    stop)
        if [[ "$(podman ps --filter "name=^${simulator_name}$" --format '{{.Names}}')" == "$simulator_name" ]]; then
            podman stop "$simulator_name"
        fi
        podman stop "$container_name"
        ;;
    restart)
        simulator_running=false
        if [[ "$(podman ps --filter "name=^${simulator_name}$" --format '{{.Names}}')" == "$simulator_name" ]]; then
            simulator_running=true
            podman stop "$simulator_name"
        fi
        podman restart "$container_name"
        if [[ "$simulator_running" == true ]]; then
            podman start "$simulator_name"
        fi
        ;;
    logs)
        podman logs --follow --tail 100 "$container_name"
        ;;
    check)
        podman exec "$container_name" python -m homeassistant \
            --script check_config --config /config
        ;;
    status)
        podman ps --all --filter "name=^${container_name}$"
        podman ps --all --filter "name=^${simulator_name}$"
        ;;
    remove)
        if podman container exists "$simulator_name"; then
            podman rm --force "$simulator_name"
        fi
        podman rm --force "$container_name"
        printf 'Container removed; test configuration remains in %s\n' "$config_dir"
        ;;
    simulator-start)
        if ! podman container exists "$container_name"; then
            printf 'Start Home Assistant first: bash scripts/ha-dev.sh start\n' >&2
            exit 1
        fi
        if podman container exists "$simulator_name"; then
            podman start "$simulator_name"
        else
            simulator_image="$(podman inspect --format '{{.Image}}' "$container_name")"
            podman run --detach \
                --name "$simulator_name" \
                --network "container:$container_name" \
                --volume "$project_dir/dev:/simulator:ro,z" \
                --entrypoint python \
                "$simulator_image" /simulator/piko_simulator.py
        fi
        printf 'Simulated inverter host in HA: http://127.0.0.1:8080\n'
        printf 'Development-only credentials: pvserver / simulator\n'
        ;;
    simulator-stop)
        podman stop "$simulator_name"
        ;;
    simulator-logs)
        podman logs --follow --tail 100 "$simulator_name"
        ;;
    simulator-check)
        podman exec "$simulator_name" python -m pip install \
            --requirement /simulator/requirements-test.txt
        podman exec "$simulator_name" python -m unittest discover \
            --start-directory /simulator --pattern 'test_*.py' --verbose
        podman exec -i "$container_name" python - \
            < "$project_dir/dev/check_piko_homeassistant.py"
        ;;
    *)
        printf 'Usage: bash scripts/ha-dev.sh {start|stop|restart|logs|check|status|remove|simulator-start|simulator-stop|simulator-logs|simulator-check}\n' >&2
        exit 2
        ;;
esac