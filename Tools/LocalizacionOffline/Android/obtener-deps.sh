#!/bin/sh
# Descarga inicial para compilar. El APK no necesita estos servidores en ejecución.
set -eu
destino=${1:?Indica el directorio de dependencias de Android.}
mkdir -p "$destino"
maven=https://repo.maven.apache.org/maven2
curl -fLsS --retry 2 "$maven/org/opencv/opencv/4.12.0/opencv-4.12.0.aar" -o "$destino/opencv.aar"
curl -fLsS --retry 2 "$maven/com/microsoft/onnxruntime/onnxruntime-android/1.22.0/onnxruntime-android-1.22.0.aar" -o "$destino/onnxruntime-android.aar"
curl -fLsS --retry 2 https://raw.githubusercontent.com/opencv/opencv/4.12.0/LICENSE -o "$destino/OpenCV-LICENSE.txt"
curl -fLsS --retry 2 https://raw.githubusercontent.com/microsoft/onnxruntime/v1.22.0/LICENSE -o "$destino/ONNXRuntime-LICENSE.txt"
curl -fLsS --retry 2 https://raw.githubusercontent.com/microsoft/onnxruntime/v1.22.0/ThirdPartyNotices.txt -o "$destino/ONNXRuntime-ThirdParty-LICENSE.txt"
curl -fLsS --retry 2 https://raw.githubusercontent.com/verlab/accelerated_features/e92685f57f8318b18725c5c8c0bd28c7fe188d9a/LICENSE -o "$destino/XFeat-LICENSE.txt"
