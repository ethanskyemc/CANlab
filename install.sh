#!/bin/bash
# CANlab 0.5.0 - install native desktop dependencies and launcher
set -eu
cd "$(dirname "$0")"
. /etc/os-release
echo "$PRETTY_NAME $(uname -m)"
[ "$(id -u)" != 0 ] || { echo "Run as your desktop user"; exit 1; }
sudo apt-get update
sudo apt-get install -y python3-pyqt6.qtwebengine qml6-module-qtwebengine qml6-module-qtwebchannel g++ python3-serial python3-can python3-pyqt6.qtquick qml6-module-qtquick qml6-module-qtquick-window qml6-module-qtquick-controls qml6-module-qtquick-templates qml6-module-qtqml-workerscript can-utils iproute2 python3-venv
if apt-cache show python3-cantools >/dev/null 2>&1; then
 sudo apt-get install -y python3-cantools
else
 python3 -m venv --system-site-packages .venv
 .venv/bin/pip install cantools
fi
mkdir -p "$HOME/.local/share/applications"
chmod +x run.sh
printf '[Desktop Entry]\nType=Application\nName=CANlab\nExec="%s/run.sh"\nCategories=Development;\n' "$PWD" > "$HOME/.local/share/applications/canlab.desktop"
ip -details link show type can
./run.sh
