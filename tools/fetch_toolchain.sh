#!/bin/bash
set -e
R=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$R/android/assets/tools"
cp -L /usr/share/java/eclipse-jdt-core.jar "$R/android/assets/tools/ecj.jar"
cp /root/.tools/android/r8-8.5.35.jar "$R/android/assets/tools/r8.jar"
cp -L /usr/lib/android-sdk/build-tools/29.0.3/apksigner.jar "$R/android/assets/tools/apksig.jar"
cp -L /usr/lib/android-sdk/platforms/android-23/android.jar "$R/android/assets/tools/android.jar"
cp "$R/android/pymini-release.keystore" "$R/android/assets/tools/keystore.bin"
