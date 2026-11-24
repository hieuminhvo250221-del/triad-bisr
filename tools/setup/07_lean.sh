#!/usr/bin/env bash
# Lean 4 (elan + pinned toolchain) and the Mathlib build cache for lean/.  User-level.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../env.sh"
ELAN_VER="${ELAN_VER:-v4.2.4}"
TGZ="elan-x86_64-unknown-linux-gnu.tar.gz"
export ELAN_HOME="${ELAN_HOME:-$EDA_TOOLS/elan}"
mkdir -p "$EDA_TOOLS/dl/elan-$ELAN_VER"
if [ ! -x "$ELAN_HOME/bin/elan" ]; then
  curl -fsSL --retry 3 -m 600 -o "$EDA_TOOLS/dl/elan-$ELAN_VER/$TGZ" \
    "https://github.com/leanprover/elan/releases/download/$ELAN_VER/$TGZ"
  sha256sum "$EDA_TOOLS/dl/elan-$ELAN_VER/$TGZ"
  tar -xzf "$EDA_TOOLS/dl/elan-$ELAN_VER/$TGZ" -C "$EDA_TOOLS/dl/elan-$ELAN_VER"
  "$EDA_TOOLS/dl/elan-$ELAN_VER/elan-init" -y --no-modify-path --default-toolchain none </dev/null
fi
export PATH="$ELAN_HOME/bin:$PATH"
cd "$TRIAD_ROOT/lean"
elan toolchain install "$(cat lean-toolchain)" </dev/null || true   # version pinned in lean/lean-toolchain
lean --version </dev/null
lake exe cache get </dev/null      # prebuilt Mathlib for the pinned tag (lean/lakefile.toml)
lake build </dev/null
