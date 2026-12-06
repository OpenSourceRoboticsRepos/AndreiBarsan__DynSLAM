# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

DynSLAM, the code for the ICRA 2018 paper "Robust Dense Mapping for Large-Scale Dynamic Environments" (Barsan, Liu, Pollefeys, Geiger). It is a dense stereo SLAM system in C++/CUDA built on InfiniTAM (voxel hashing + volumetric fusion). It adds stereo input, outdoor operation, voxel garbage collection ("voxel decay") and separate reconstruction of dynamic objects (cars). Depth (DispNet or ELAS) and instance segmentation (Multi-task Network Cascades) are **precomputed** offline (`preprocessing/`, separate Caffe/nvidia-docker submodules) and read from disk. DynSLAM itself has no neural network code.

There are no unit tests and no CI. The only executable is the Pangolin GUI `DynSLAMGUI` (OpenGL window). It can run in batch mode with `--autoplay --frame_limit=N --close_on_complete`.

## Build (README, Ubuntu 18.04)

```bash
git submodule update --init --recursive        # InfiniTAM fork, Pangolin, gflags, pfmLib, libviso2, eigen, Sophus (+ preprocessing/*)
cd src/Pangolin && mkdir build && cd build && cmake .. && make -j   # registers Pangolin in the CMake package registry
mkdir build && cd build && cmake .. && make -j DynSLAMGUI
mkdir -p csv && build/DynSLAMGUI --use_dispnet --dataset_root=<mini-seq-06> --dataset_type=kitti-odometry
```
- The README says CUDA 8 + OpenCV 2.4.9. The current HEAD also builds with CUDA 11.8 + OpenCV 3.2 (see Docker).
- InfiniTAM detects the GPU's compute capability at configure time (`src/InfiniTAM/InfiniTAM/cmake/CUDACheckCompute.cmake`). If no GPU is visible (e.g. `docker build`), pass `-DCUDA_COMPUTE_CAPABILITY=86`. Kernels are emitted as PTX only (`code=compute_XX`).
- `CMAKE_CXX_FLAGS` contains `-march=native` (top level and libviso2), so binaries are not portable across CPUs.
- `find_package(Eigen3 3.3)`: the in-tree `src/eigen` (3.3.90, Jan 2018) is installed system-wide in Docker.

## Data layout (`Input.h`, `KittiOdometryConfig` / `KittiOdometryDispnetConfig`)

KITTI odometry sequence folder: `image_0..3/%06d.png`, `calib.txt`, `precomputed-depth/Frames/%04d.xml` (ELAS) or `precomputed-depth-dispnet/%06d.pfm` (with `--use_dispnet`), `seg_image_2/mnc/` (MNC masks: `%06d.png.%04d.mask.txt` + `.result.txt`), `velodyne/%06d.bin` (used for evaluation). The author's demo archive `mini-kitti-odometry-seq-06-for-dynslam.7z` (Google Drive id `1V-I4Tle7MNbmnf2qRe6aTpjxOld2M2i8`, 467 MB) contains 100 frames in this layout. `--dataset_type=kitti-tracking --kitti_tracking_sequence_id=N` reads KITTI tracking instead.

## Architecture

- `src/DynSLAM/DynSLAMGUI.cpp`: gflags definitions, `main` -> `BuildDynSlamKittiOdometry` (reads calibration, creates `Input`, `PrecomputedDepthProvider`, `InfiniTamDriver`, `PrecomputedSegmentationProvider`, `VisoSparseSFProvider`, `Evaluation`, `DynSlam`) -> `PangolinGui::Run()` loop (`ProcessFrame` while autoplay).
- `DynSlam::ProcessFrame` (`DynSlam.cpp`): read the frame. In parallel (`std::async`), load the segmentation and run libviso2 sparse scene flow + stereo VO. The VO pose sets the static map pose (`external_odo = true`; InfiniTAM's ICP tracker is not used). Then `InstanceReconstructor::ProcessFrame` (InstRecLib: tracks instances, estimates per-object motion from scene flow, and fuses dynamic objects into their own InfiniTAM volumes, masking them out of the static map). Then static map `Integrate()` and `Decay()` (voxel GC), then LIDAR evaluation.
- `src/DynSLAM/InstRecLib/`: instance segmentation results, tracking (`InstanceTracker`, `Track`), per-instance reconstruction.
- `src/InfiniTAM` (author's fork): ITMLib CUDA fusion, raycasting, voxel decay. `InfiniTamDriver` wraps it with OpenCV <-> ITM image conversion.
- `src/DynSLAM/Evaluation/`: compares depth maps rendered from the map, and the input depth, against reprojected Velodyne points for several `delta_max` thresholds. It writes `csv/<dataset>-...-{unified,static,dynamic}-depth-result.csv`, `-3d-tracking-result.csv` and `-memory.csv` in the **current working directory's** `csv/` (which must exist). `notebooks/` regenerate the paper's figures from such CSVs (raw paper logs in `raw-data-archives/raw-logz.7z`).
- `scripts/*_exp.sh`: the author's batch experiment drivers (absolute paths to the author's datasets).

## Docker (replication)

The upstream `Dockerfile` (base `nvidia/cudagl:8.0-devel-ubuntu16.04`) cannot be built any more: that tag is gone from Docker Hub, and CUDA 8 cannot target an RTX 3090 anyway. It is left untouched. `docker/Dockerfile.demo` builds on `nvidia/cuda:11.8.0-devel-ubuntu18.04`. It clones the submodules at the pinned gitlinks (Eigen from the `eigenteam/eigen-git-mirror` GitHub archive) and builds Pangolin (minimal options) and `DynSLAMGUI` for sm_86.

```bash
docker build --progress=plain -f docker/Dockerfile.demo -t osrr/andreibarsan__dynslam:demo .
docker run --rm --gpus all --name osrr_dynslam -v /path/to/data:/data osrr/andreibarsan__dynslam:demo
# env: FRAMES=60 (max 100), OUT=/data/out, EXTRA_FLAGS="--dynamic_mode=false ..."; "bash" as argument for a shell
```
- `docker/run_demo.sh` downloads the demo sequence if `/data/mini-seq-06` is missing (`docker/fetch_demo_data.sh`). It runs `DynSLAMGUI` under `xvfb-run` (Mesa renders the GUI, CUDA does the SLAM). It then calls `docker/summarize.py`, which prints the frames processed and the fused-map vs input-depth accuracy from the evaluation CSVs, followed by `[demo] RESULT: PASS|FAIL`.
- Verified 2026-12-04 on an RTX 3090: 60 frames in ~21 s (~270 ms/frame). Static-map fused accuracy is 89.9% at the KITTI 3 px criterion (input DispNet: 90.5%). One dynamic car and two static cars are tracked, each reconstructed in its own volume. With `FRAMES=100 EXTRA_FLAGS=--min_decay_age=30`, voxel decay frees 154 MiB.
- `DynSLAMGUI` aborts with `corrupted size vs. prev_size` (exit 134) **after** "Closing as instructed. Bye!", while objects are being destroyed. All CSVs are already written by then. `summarize.py` reports this as a warning, not a failure.
- With the default `--semantic_evaluation=true`, only the `static`/`dynamic` depth CSVs are filled. The `unified` CSV and the `3d-tracking` CSV (needs KITTI tracklets) stay empty. The `dynamic-mode-NO` in the CSV names is a naming quirk: the log says "DYNAMIC MODE IS ON".
- A GPU is required: there is no CPU path (`find_package(CUDA REQUIRED)`; the GUI calls `cudaMemGetInfo`).

<!-- osrr-prebuilt-image -->
- Prebuilt image (instead of building): the fork's GitHub Actions workflow (`.github/workflows/osrr-docker.yml`)
  builds this Dockerfile on every push to `osrr-replication` and publishes it as a public package (linux/amd64):
  `docker pull ghcr.io/opensourceroboticsrepos/andreibarsan__dynslam:demo`
  `docker tag ghcr.io/opensourceroboticsrepos/andreibarsan__dynslam:demo osrr/andreibarsan__dynslam:demo`
  then use the same `docker run` command as above. The demo itself still runs locally (data/GPU as noted above).
