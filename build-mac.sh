#!/bin/bash
# CANlab 0.7.0 | Build the standalone Apple Silicon application
set -eu
cd "$(dirname "$0")"
export PYINSTALLER_CONFIG_DIR="$PWD/build/cache"
"${PY:-python3}" -c 'import PyQt6.QtWebEngineQuick'
mkdir -p build
sh vehiclelab/build.sh "$PWD/build/vehiclelab.dylib"
"${PY:-python3}" -m PyInstaller --add-binary 'build/vehiclelab.dylib:.' --add-data 'vehiclelab/vehicle.dbc:vehiclelab' --add-data 'vehiclelab/data:vehiclelab/data' --noconfirm --windowed --name CANlab --target-arch arm64 \
  --osx-bundle-identifier com.circuitcanyon.canlab --icon CANlab.icns \
  --add-data 'vin_decoder/LICENSE:vin_decoder' --add-data 'vin_decoder/NOTICE:vin_decoder' --add-data '*.qml:.' --add-data 'examples:examples' --add-data 'maccan/*.txt:maccan' --add-data 'maccan/LICENSE.BSD-2-Clause:maccan' \
  --add-binary 'maccan/libUVCANKVL.dylib:maccan' --hidden-import PyQt6.QtQuick \
  --exclude-module numpy --exclude-module pandas --exclude-module matplotlib --exclude-module scipy \
  --exclude-module IPython --exclude-module pytest --exclude-module tkinter app.py
info=dist/CANlab.app/Contents/Info.plist
for key in CFBundleShortVersionString CFBundleVersion; do
 /usr/libexec/PlistBuddy -c "Set :$key 0.7.0" "$info" || /usr/libexec/PlistBuddy -c "Add :$key string 0.7.0" "$info"
done
/usr/libexec/PlistBuddy -c 'Add :NSLocalNetworkUsageDescription string Connect to WiCAN Pro adapters on your local network.' "$info"
codesign --force --sign - dist/CANlab.app
codesign --verify --deep --strict dist/CANlab.app
