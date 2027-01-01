#!/bin/sh
set -eu
cd "$(dirname "$0")"
c++ -std=c++17 -O2 -fPIC -shared -Ivendor/ArduinoJson/src desktop.cpp \
    simulation/VehicleModel.cpp can/SignalEncoder.cpp can/MessageScheduler.cpp \
    diagnostics/Diagnostics.cpp diagnostics/IsoTp.cpp diagnostics/Obd2.cpp \
    web/SimulationApi.cpp web/DiagnosticApi.cpp -o "$1"
