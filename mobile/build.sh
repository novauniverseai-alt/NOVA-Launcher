#!/bin/bash
set -eu
cd "$(dirname "$0")"
: "${BUILD_TOOLS:?Android SDK build-tools/35.0.0}"
: "${ANDROID_JAR:?platforms/android-35/android.jar}"
: "${PAD_KEYSTORE:?Path to private signing keystore}"
: "${PAD_PASS:?Keystore password}"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
mkdir "$out/classes"
"$BUILD_TOOLS/aapt2" compile --dir res -o "$out/res.zip"
"$BUILD_TOOLS/aapt2" link -I "$ANDROID_JAR" --manifest AndroidManifest.xml -A assets -o "$out/app.apk" "$out/res.zip"
java -m jdk.compiler/com.sun.tools.javac.Main -encoding UTF-8 -source 8 -target 8 -bootclasspath "$ANDROID_JAR:$BUILD_TOOLS/core-lambda-stubs.jar" -d "$out/classes" src/*.java
"$BUILD_TOOLS/d8" --min-api 24 --lib "$ANDROID_JAR" --output "$out" "$out"/classes/app/nova/pad/*.class
(cd "$out"; zip -q app.apk classes.dex)
"$BUILD_TOOLS/zipalign" -f 4 "$out/app.apk" "$out/aligned.apk"
apk=${APK:-NOVA-Pad-1.2.0.apk}
"$BUILD_TOOLS/apksigner" sign --ks "$PAD_KEYSTORE" --ks-pass env:PAD_PASS --out "$apk" "$out/aligned.apk"
"$BUILD_TOOLS/apksigner" verify --verbose "$apk"
