#!/usr/bin/env bash
# Rebuild the air motor from the model to the documents.
#
#   bash run_all.sh                    every stage, in order
#   bash run_all.sh study              Dakota: Latin hypercube, optimisation, robustness; the rotor's finite element check; the test plan (about 12 min)
#   bash run_all.sh notebook           build the nTop notebook, colour it, probe the clearances, weigh the prints (about an hour)
#   bash run_all.sh pictures           render the report and assembly pictures (about 5 min)
#   bash run_all.sh audit              intersect every pair of parts, prove the clearances and tool access (12 min in a fresh nTop, up to 50)
#   bash run_all.sh docs               drawings, bill of materials, instructions, report, testing guide, PDFs
#
# The notebook and pictures stages need nTop running with a notebook open and the Python
# Console panel open (Ctrl+` in nTop). They replace whatever notebook is open in nTop.
# Each stage stops at the first error.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-C:/Users/andrewswanson/AppData/Local/Python/pythoncore-3.14-64/python.exe}"
EDGE="${EDGE:-C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe}"
HERE="$(pwd -W 2>/dev/null || pwd)"
NOTEBOOK="$HERE/ntop/Hackallax_Air_Motor.ntop"
STAGES="${*:-study notebook pictures audit docs}"
ntc() { "$PY" -B tools/ntc.py "$@"; }

for stage in $STAGES; do
  echo "== $stage"
  case "$stage" in
    study)
      "$PY" -B dakota/run_study.py lhs moga free
      "$PY" -B model/make_design.py dakota/chosen_design.json   # round, polish on the makeable grid, check the rotor by finite elements, write design.json
      "$PY" -B -c "import json,sys; f=json.load(open('ntop/build/design.json'))['rotor_fe']; sys.exit(0 if f['ok'] else 'the rotor fails its finite element check: %s' % f['checks'])"
      "$PY" -B dakota/run_study.py robust                       # rig and physics unknowns, on the built design
      "$PY" -B model/test_plan.py                               # what each step of the testing guide should read, over the same unknowns
      ;;
    notebook)
      ntc -f ntop/build/nb.py -f ntop/build/build.py -t 6000
      ntc -f ntop/build/finalize.py -t 300                 # orthographic camera, save, let go of the file
      "$PY" -B tools/recolor.py ntop/Hackallax_Air_Motor.ntop
      ntc -l "notebook.open_notebook(r'$NOTEBOOK'); print('reopened', notebook.get_block_input('All Design Checks Pass', 'Input'))" -t 600
      ntc -f ntop/build/verify.py -t 2400                  # about 230 probes at 4 s each
      "$PY" -B -c "import json,sys; v=json.load(open('ntop/build/verify.json')); sys.exit(0 if v['all_clear'] else 'probes failed: see ntop/build/verify.json')"
      ntc -f ntop/build/measure.py -t 900                  # printed volume of each part, to ntop/build/material.json
      "$PY" -B model/check_liner.py                        # every facesheet hole against the lattice; real wall thickness
      ;;
    pictures)
      ntc -l "notebook.open_notebook(r'$NOTEBOOK')" -f ntop/build/views.py -f ntop/build/render.py -t 3000
      ;;
    audit)
      ntc -l "notebook.open_notebook(r'$NOTEBOOK')" -f ntop/build/audit.py -t 6000   # progress in ntop/build/audit.log
      ntc -l "notebook.open_notebook(r'$NOTEBOOK')"       # leave nTop on the saved notebook, without the audit's scratch blocks
      "$PY" -B -c "import json,sys; a=json.load(open('ntop/build/audit.json')); sys.exit(0 if a['ok'] else 'audit found problems: see ntop/build/audit.json')"
      ;;
    docs)
      "$PY" -B docs/make_drawing.py                          # the nozzle's toleranced drawing, and the flat on the shaft screw
      "$PY" -B docs/make_part_drawings.py                    # a check sheet for every purchased part
      "$PY" -B docs/make_docs.py
      "$PY" -B docs/make_readme.py                           # README.md, from the same numbers
      "$PY" -B docs/make_testing_guide.py                    # the testing guide, from ntop/build/test_plan.json
      if [ -x "$EDGE" ]; then
        for name in report assembly_instructions testing_guide; do
          "$EDGE" --headless=new --disable-gpu --no-pdf-header-footer \
            --print-to-pdf="$HERE/docs/${name}.pdf" "file:///$HERE/docs/${name}.html" >/dev/null 2>&1
          echo "docs/${name}.pdf"
        done
      fi
      ;;
    *)
      echo "unknown stage: $stage (use study, notebook, pictures, audit or docs)" >&2
      exit 1
      ;;
  esac
done
