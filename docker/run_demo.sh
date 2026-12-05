#!/usr/bin/env bash
# Headless DynSLAM demo on the author's mini KITTI Odometry sequence 06.
# Runs the (Pangolin) GUI binary under Xvfb with autoplay, processes FRAMES
# frames on the GPU (InfiniTAM CUDA fusion + instance reconstruction from the
# precomputed MNC masks + precomputed DispNet depth), then summarises the
# LIDAR-based depth evaluation CSVs that DynSLAM writes, and prints
# "[demo] RESULT: PASS|FAIL".
set -u
DATA=${DATA:-/data}
SEQ=${SEQ:-$DATA/mini-seq-06}
FRAMES=${FRAMES:-60}
OUT=${OUT:-$DATA/out}
EXTRA_FLAGS=${EXTRA_FLAGS:-}
BIN=/opt/DynSLAM/build/DynSLAM/DynSLAMGUI

if [ "${1:-}" = "bash" ]; then exec bash; fi

if [ ! -d "$SEQ/image_2" ]; then
  /opt/DynSLAM/docker/fetch_demo_data.sh "$DATA" || { echo "[demo] RESULT: FAIL (no data)"; exit 1; }
fi

nvidia-smi --query-gpu=name,driver_version,memory.used --format=csv,noheader || {
  echo "[demo] no GPU visible: run with --gpus all"; echo "[demo] RESULT: FAIL (no GPU)"; exit 1; }

mkdir -p "$OUT/csv" && cd "$OUT" && rm -f csv/*.csv
echo "[demo] running DynSLAM on $SEQ for $FRAMES frames (output in $OUT)"
start=$(date +%s)
# Pangolin needs an X display; Mesa (llvmpipe) renders the GUI, CUDA does the SLAM work.
xvfb-run -a -s "-screen 0 1920x1080x24" \
  "$BIN" --use_dispnet --dataset_type=kitti-odometry --dataset_root="$SEQ" \
         --autoplay --frame_limit="$FRAMES" --close_on_complete $EXTRA_FLAGS \
  > "$OUT/dynslam.log" 2>&1
rc=$?
end=$(date +%s)
grep -E "^\[Finished frame" "$OUT/dynslam.log" | sed -n '1,3p;$p'
tail -n 5 "$OUT/dynslam.log"
echo "[demo] DynSLAM exit code $rc after $((end-start)) s"

python3 /opt/DynSLAM/docker/summarize.py "$OUT/dynslam.log" "$OUT/csv" "$FRAMES" "$rc"
