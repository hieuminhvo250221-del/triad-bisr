#!/usr/bin/env bash
# Install LibreLane 3.0.17 (PyPI 2026-10-26) into its own venv and smoke-test the bundled
# "spm" example in Docker mode.  LibreLane/ciel uses a dedicated PDK root:
# ~/.ciel is never touched.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../env.sh"

python3 -m venv "$LIBRELANE_VENV"
"$LIBRELANE_VENV/bin/pip" install -q --upgrade pip
"$LIBRELANE_VENV/bin/pip" install librelane==3.0.17
"$LIBRELANE_VENV/bin/librelane" --version

docker pull "$LIBRELANE_IMAGE"
# expected digest: sha256:24640bd645ae992fa22d4a3e18fde10d728763c78fb140184f9975aa6c7d3e5e
docker inspect "$LIBRELANE_IMAGE" --format '{{.RepoDigests}}'

smoke="$TRIAD_BUILD/ll_smoke"; mkdir -p "$smoke"; cd "$smoke"
"$LIBRELANE_VENV/bin/librelane" --docker-no-tty --dockerized \
    --pdk-root "$LIBRELANE_PDK_ROOT" --run-example spm > "$smoke/smoke.log" 2>&1
tail -8 "$smoke/smoke.log"
echo "smoke test OK (log: $smoke/smoke.log)"
