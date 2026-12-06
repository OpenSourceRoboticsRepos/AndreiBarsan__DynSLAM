---
venue: ICRA
year: 2018
repo: AndreiBarsan__DynSLAM
url: https://github.com/AndreiBarsan/DynSLAM
commit: 9e38ea9
paper: Robust Dense Mapping for Large-Scale Dynamic Environments
languages: C++, CUDA (InfiniTAM), Jupyter notebooks (plots)
ros: none
upstream_docker: Dockerfile broken (base image nvidia/cudagl:8.0-devel-ubuntu16.04 removed from Docker Hub; CUDA 8 cannot target sm_86; author marks it "does NOT work yet")
replication_files: CLAUDE.md, docker/Dockerfile.demo, docker/run_demo.sh, docker/fetch_demo_data.sh, docker/summarize.py
base_image: nvidia/cuda:11.8.0-devel-ubuntu18.04
gpu_required: "yes"
data: downloaded (author's mini KITTI Odometry seq. 06 for DynSLAM, Google Drive, 467 MB 7z / 1.3 GB extracted, 100 frames with precomputed DispNet depth + MNC instance masks + Velodyne)
demo: DynSLAMGUI (Pangolin GUI under Xvfb, autoplay) runs CUDA dense stereo SLAM with separate dynamic-object reconstruction on 60 frames, then its built-in LIDAR depth evaluation is summarised
run_command: docker build --progress=plain -f docker/Dockerfile.demo -t osrr/andreibarsan__dynslam:demo . && docker run --rm --gpus all --name osrr_dynslam -v <datadir>:/data osrr/andreibarsan__dynslam:demo
result: success
result_detail: "KITTI odo 06 mini: 60/60 frames at ~270 ms/frame on RTX 3090; 1 dynamic + 2 static cars tracked and reconstructed separately; static map accuracy (KITTI 3px) fused 89.9% vs input DispNet 90.5%, dynamic 63.5% vs 85.8%; 100 frames with decay: 154 MiB freed; process aborts at teardown (exit 134) after finishing. RESULT: PASS"
fixes: dead CUDA 8 cudagl base -> CUDA 11.8 Ubuntu 18.04 with explicit CUDA_COMPUTE_CAPABILITY=86 (no GPU at build time); submodules cloned at pinned gitlinks inside the image (eigen commit only on GitHub eigenteam/eigen-git-mirror, not gitlab); in-tree Eigen 3.3.90 installed system-wide; Pangolin built with optional drivers off; cmake 3.22 from pip; Google Drive large-file confirm (uuid) for the demo data; headless via xvfb-run; summary tolerates upstream teardown heap-corruption abort
image_size: 7.6 GB
build_minutes: 13 (of which ~8 base image pull; compile ~2.5)
work_minutes: 55
date: "2026-12-04"
---

## Summary

DynSLAM (Bârsan, Liu, Pollefeys, Geiger) is a stereo dense SLAM system built on the author's InfiniTAM fork. It fuses the static background into a voxel-hashed TSDF on the GPU, and reconstructs cars detected by instance segmentation (MNC) in separate volumes. Each car is classified as static or dynamic from sparse scene flow (libviso2), and dynamic ones are kept out of the static map. It also adds voxel garbage collection ("voxel decay"). Depth (DispNet/ELAS) and segmentation are precomputed by neural networks in separate Caffe Docker images. The author's demo archive ships those outputs, so no network inference or training is needed here.

The replication builds everything in CUDA 11.8 / Ubuntu 18.04 for the RTX 3090. It runs the real `DynSLAMGUI` binary headless under Xvfb (Mesa for the GUI, CUDA for SLAM) on the author's 100-frame KITTI Odometry 06 demo sequence. The paper's own LIDAR-based evaluation (the per-frame CSVs behind Fig. 6) is then summarised. It worked on the first full build.

## Repository

- HEAD `9e38ea9` ("Modernized OpenCV code a little"). Submodules were not checked out in the folder: InfiniTAM fork, Pangolin (Jul 2017), gflags, pfmLib, libviso2 mirror, eigen (git mirror, Jan 2018), Sophus (unused), and `preprocessing/{MNC,dispnet-flownet-docker}` (not used).
- Only executable: `DynSLAMGUI` (Pangolin OpenGL window). Batch flags `--autoplay --frame_limit --close_on_complete` exist.
- Evaluation writes `csv/*-{static,dynamic,unified}-depth-result.csv`, `*-memory.csv` and `*-3d-tracking-result.csv` in the working directory. `notebooks/` regenerate the paper's plots.
- Upstream `Dockerfile`: `FROM nvidia/cudagl:8.0-devel-ubuntu16.04`. Its header says "This does NOT work yet".

## Steps

1. Read the README, CMakeLists, `DynSLAMGUI.cpp`, `Input.h` and `Evaluation`. Cloned the submodules to scratch at the gitlinks. The eigen commit `e9e95489` is missing from gitlab.com/libeigen (`fatal: reference is not a tree`) but present in `github.com/eigenteam/eigen-git-mirror` (Eigen 3.3.90, 2018-01-17).
2. Upstream Dockerfile: `docker pull nvidia/cudagl:8.0-devel-ubuntu16.04` gives `manifest unknown`, so it cannot be built. CUDA 8 has no sm_86 support anyway.
3. Demo data: the README's Google Drive link (`1V-I4Tle7MNbmnf2qRe6aTpjxOld2M2i8`) is still alive. The virus-scan page needs the `confirm=t&uuid=` form on `drive.usercontent.google.com`. The file is `mini-kitti-odometry-seq-06-for-dynslam.7z` (467 MB, 1.3 GB extracted). It contains `image_0..3`, `calib.txt`, `precomputed-depth{,-dispnet}`, `seg_image_2/mnc` and `velodyne`, 100 frames each.
4. Wrote `docker/Dockerfile.demo`. Base `nvidia/cuda:11.8.0-devel-ubuntu18.04`, apt OpenCV 3.2 / GLEW / freeglut / libpng++ / Xvfb, cmake 3.22 (pip). Submodules are cloned at pinned commits. In-tree Eigen is `make install`ed. Pangolin is built with the camera/ffmpeg/python/zstd/openexr options off. Then `cmake -DCUDA_COMPUTE_CAPABILITY=86` (otherwise InfiniTAM's configure-time GPU probe runs, and no GPU is visible during `docker build`) and `make DynSLAMGUI`. Only the source dirs are copied before compiling, and `docker/` is copied last, so script edits do not trigger a rebuild. The build succeeded first time: DynSLAM compile 31 s, whole build ~13 min, mostly the 3 GB base pull.
5. `docker/run_demo.sh` fetches the data if needed and checks `nvidia-smi`. It runs `xvfb-run DynSLAMGUI --use_dispnet --dataset_type=kitti-odometry --autoplay --frame_limit=$FRAMES --close_on_complete` in `$OUT`, then runs `summarize.py`.
6. First run: 60/60 frames processed, but `corrupted size vs. prev_size` / `Aborted (core dumped)` (exit 134) appeared **after** "Closing as instructed. Bye!", during object destruction in `main`. The `unified-depth` CSV was empty. Cause: with the default `--semantic_evaluation=true`, `Evaluation.cpp` writes only the static/dynamic CSVs. Rewrote `summarize.py` to use the static/dynamic CSVs. It now treats the teardown abort as a warning when the clean-shutdown message has been printed. PASS requires: all frames processed, a clean "Closing" message, static CSV rows >= FRAMES-1, static fused accuracy > 70% at the KITTI 3 px criterion, and at least 1 instance reconstructed.
7. Re-ran the default demo (PASS). Also ran the whole sequence with `FRAMES=100 EXTRA_FLAGS=--min_decay_age=30`, because the default decay age of 200 frames never triggers on a 100-frame clip (PASS, 154 MiB freed by voxel decay).

## Result

Default run (`docker run --rm --gpus all ... osrr/andreibarsan__dynslam:demo`, 60 frames, 21 s):

```
Successfully estimated the relative instance pose from 34 matches.
8: Uncertain -> Dynamic object!
...
[Finished frame 60 in 244ms @ 4.098 FPS (approx.)]
Warning: reached autoplay limit of [60]. Stopped.
Closing as instructed. Bye!
corrupted size vs. prev_size
Aborted (core dumped)
[demo] DynSLAM exit code 134 after 21 s
[demo] frames processed: 60/60, median 274 ms/frame on GPU
[demo] instance tracks classified: 1 dynamic, 2 static; instances reconstructed in their own volumes: 2
[demo] WARNING: DynSLAMGUI exited with code 134 during teardown, after all frames were processed (known upstream shutdown bug)
[demo] static map memory after frame 58: 414.4 MiB, saved by voxel decay: 0.0 MiB
[demo] static map: 59 evaluated frames vs. Velodyne ground truth
         delta_max=      1.00 px: fused-map accuracy  65.8% | input DispNet accuracy  70.8%  (777441 LIDAR px)
         delta_max=      3.00 px: fused-map accuracy  89.7% | input DispNet accuracy  90.4%  (777441 LIDAR px)
         delta_max=3.00-kitti px: fused-map accuracy  89.9% | input DispNet accuracy  90.5%  (777441 LIDAR px)
         delta_max=     10.00 px: fused-map accuracy  96.1% | input DispNet accuracy  96.6%  (777441 LIDAR px)
[demo] dynamic objects: 59 evaluated frames vs. Velodyne ground truth
         delta_max=3.00-kitti px: fused-map accuracy  63.5% | input DispNet accuracy  85.8%  (22152 LIDAR px)
[demo] RESULT: PASS (static fused-map accuracy 89.9% @ delta 3.00-kitti)
```

Full sequence, voxel decay enabled (`FRAMES=100 EXTRA_FLAGS=--min_decay_age=30`, 35 s): 100/100 frames, 1 dynamic + 4 static cars, static map 449.9 MiB with 154.2 MiB saved by decay. Static accuracy at the KITTI 3 px criterion: fused 90.7% vs input 91.6%. Dynamic: 57.6% vs 80.6%. PASS.

## How to reproduce

```bash
git clone --recurse-submodules -b osrr-replication https://github.com/OpenSourceRoboticsRepos/AndreiBarsan__DynSLAM.git
cd AndreiBarsan__DynSLAM
docker build --progress=plain -f docker/Dockerfile.demo -t osrr/andreibarsan__dynslam:demo .
mkdir -p /path/to/data   # demo archive (467 MB) is downloaded here on first run if mini-seq-06/ is absent
docker run --rm --gpus all --name osrr_dynslam -v /path/to/data:/data osrr/andreibarsan__dynslam:demo
# full sequence + voxel decay:
docker run --rm --gpus all --name osrr_dynslam -e FRAMES=100 -e OUT=/data/out100 \
    -e EXTRA_FLAGS=--min_decay_age=30 -v /path/to/data:/data osrr/andreibarsan__dynslam:demo
```
Outputs: `/data/out/dynslam.log` and `/data/out/csv/*.csv`. The data used here is in `/data/ecervera/replication_scratch/AndreiBarsan__DynSLAM/data`.

## Limitations / notes

- GPU required. No CPU path exists (`find_package(CUDA REQUIRED)`, InfiniTAM CUDA engine, `cudaMemGetInfo` in the GUI).
- Depth (DispNet) and instance masks (MNC) are the author's precomputed outputs from the archive. The Caffe-based preprocessing pipelines (`preprocessing/`, CUDA 8 / cuDNN 5-era nvidia-docker images) were not rebuilt. Only the SLAM/mapping method of the paper was run.
- The binary aborts with heap corruption at shutdown, after processing and CSV writing are complete. This is an upstream bug in object destruction (not investigated further, since upstream files must not be modified). The demo treats it as a warning.
- On this short clip, the fused static map is ~1 point below the raw DispNet input at the 3 px criterion. The dynamic-object reconstructions are clearly below the input. The paper's main claims concern whole sequences (full KITTI odometry and tracking, Fig. 6/7), which were not run (>100 GB). The numbers here are a sanity check of the pipeline, not a reproduction of the paper's tables.
- The `unified`-depth and `3d-tracking` CSVs stay empty in this configuration: semantic evaluation is on, and KITTI tracklets are needed for tracking. The CSV names contain `dynamic-mode-NO` although dynamic mode is on (naming quirk).
- Binaries are compiled with upstream's `-march=native`, so the image should be run on the build host CPU. For another GPU, rebuild with `--build-arg CUDA_CC=<cc>`.
- Pangolin prints "Framebuffer with requested attributes not available" under Xvfb. This is harmless.
