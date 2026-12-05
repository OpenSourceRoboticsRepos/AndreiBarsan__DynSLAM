#!/usr/bin/env bash
# Downloads the author's pre-processed demo sequence (README "Demo Sequence"):
# mini-kitti-odometry-seq-06-for-dynslam.7z (467 MB, 1.3 GB extracted):
# 100 stereo frames of KITTI Odometry 06 with precomputed DispNet/ELAS depth,
# precomputed MNC instance segmentation and Velodyne scans.
set -eu
DEST=${1:-/data}
ID=1V-I4Tle7MNbmnf2qRe6aTpjxOld2M2i8
mkdir -p "$DEST" && cd "$DEST"
ARCH=mini-kitti-odometry-seq-06-for-dynslam.7z
if [ ! -s "$ARCH" ]; then
  URL="https://drive.usercontent.google.com/download?id=$ID&export=download"
  uuid=$(curl -sL "$URL" | grep -o 'name="uuid" value="[^"]*"' | cut -d'"' -f4 || true)
  curl -L --fail -o "$ARCH" "$URL&confirm=t&uuid=$uuid"
fi
7z x -y "$ARCH" > /dev/null
test -d mini-seq-06/image_2
