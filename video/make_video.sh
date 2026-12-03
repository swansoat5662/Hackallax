#!/usr/bin/env bash
# Rebuild the video from the nTop notebook: meshes -> USD scene -> frames -> MP4.
#
#   bash video/make_video.sh                  everything (about two hours)
#   bash video/make_video.sh meshes           mesh every part in nTop and export it (about 6 min)
#   bash video/make_video.sh scene            build the USD scene from the meshes, and check which way everything turns (about 4 min)
#   bash video/make_video.sh frames           render every frame in Omniverse Kit (about 90 min)
#   bash video/make_video.sh video            captions, read-out and encoding (about 5 min)
#
# The meshes stage needs nTop running with its Python Console open, like run_all.sh. It
# builds the meshes in a scratch section and reopens the saved notebook afterwards, so the
# notebook file is never changed. The frames stage needs Omniverse Kit in .venv-ov and the
# others need .venv-usd: video/README.md says how both were set up.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-C:/Users/andrewswanson/AppData/Local/Python/pythoncore-3.14-64/python.exe}"
USD=".venv-usd/Scripts/python.exe"
HERE="$(pwd -W 2>/dev/null || pwd)"
NOTEBOOK="$HERE/ntop/Hackallax_Air_Motor.ntop"
SCENE="$HERE/video/scene/hackallax_air_motor_video.usda"
STAGES="${*:-meshes scene frames video}"

ntc() { "$PY" -B tools/ntc.py "$@"; }
edit() { "$USD" -B -c "import sys; sys.path.insert(0, 'video'); import timeline as t; print($1)"; }

for stage in $STAGES; do
  echo "=== $stage"
  case "$stage" in
    meshes)
      ntc -l "notebook.open_notebook(r'$NOTEBOOK')" -f video/export_meshes.py -t 3600
      ntc -l "notebook.open_notebook(r'$NOTEBOOK')"       # drop the scratch meshes: back to the saved notebook
      ;;
    scene)
      "$USD" -B video/build_scene.py
      "$USD" -B video/check_motion.py               # every turning part, shot by shot: the right way, and slow enough to be seen going that way
      ;;
    frames)
      last="$(edit 't.END - 1')"; blur="$(edit 't.BLUR_SETTING')"
      [ "${RESUME:-0}" = 1 ] || rm -rf video/frames        # RESUME=1 keeps the frames already there and renders the rest
      # wherever nothing spins: one image a frame
      bash video/kit.sh video/render_frames.py "--/hackallax/stage=$SCENE" "--/hackallax/out=$HERE/video/frames" \
        --/hackallax/first=0 "--/hackallax/last=$last" --/hackallax/spp=40 "--/hackallax/blur=$blur" --/hackallax/only=single --/hackallax/skip=1
      # the cutaway and the run: several sub-frames a frame, averaged into motion blur by overlay.py
      bash video/kit.sh video/render_frames.py "--/hackallax/stage=$SCENE" "--/hackallax/out=$HERE/video/frames" \
        --/hackallax/first=0 "--/hackallax/last=$last" --/hackallax/spp=20 --/hackallax/settle=2 "--/hackallax/blur=$blur" --/hackallax/only=blur --/hackallax/skip=1
      ;;
    video)
      "$USD" -B video/overlay.py
      ;;
    *)
      echo "unknown stage: $stage (use meshes, scene, frames or video)" >&2
      exit 1
      ;;
  esac
done
