#!/usr/bin/env bash
# Run a Python script inside Omniverse Kit, headless, with the RTX renderer.
#
#   bash video/kit.sh video/render_frames.py --/hackallax/stage=... --/hackallax/out=...
#
# Kit and its extensions live in .venv-ov (see video/README.md for how that was installed).
# The extensions are loaded from a plain copy in .venv-ov/kit-exts with the online registry
# off: on this machine Kit could not read them through the directory junctions its own
# downloader makes ("Failed to parse a config"), and a copy works.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd -W 2>/dev/null || pwd)"          # a Windows path where there is one: Kit is a Windows program
export OMNI_KIT_ACCEPT_EULA=YES
script="$1"
shift
case "$script" in
  /*|?:*) ;;
  *) script="$ROOT/$script" ;;
esac
exec "$ROOT/.venv-ov/Scripts/python.exe" -m omni.kit_app "$ROOT/video/render.kit" --no-window \
  --/app/extensions/registryEnabled=false --ext-folder "$ROOT/.venv-ov/kit-exts" --exec "$script" "$@"
