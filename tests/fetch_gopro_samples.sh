#!/bin/sh
# Downloads GoPro's official sample files (a few MB each, with real sensor data) for tests/test_gopro.py.
# They are GoPro's files, so they are not kept in this repository.
#
#   sh tests/fetch_gopro_samples.sh /some/folder
#   MOMENTCAM_SAMPLES=/some/folder python3 tests/test_gopro.py
set -e
dir="${1:?usage: fetch_gopro_samples.sh FOLDER}"
mkdir -p "$dir"
base="https://raw.githubusercontent.com/gopro/gpmf-parser/main/samples"
for name in hero5.mp4 hero6.mp4 hero6+ble.mp4 hero7.mp4 hero8.mp4 Fusion.mp4 karma.mp4 max-360mode.mp4 max-heromode.mp4; do
  if [ ! -s "$dir/$name" ]; then
    echo "downloading $name"
    curl -fsSL --retry 3 -o "$dir/$name" "$base/$name"
  fi
done
echo "done: $dir"
