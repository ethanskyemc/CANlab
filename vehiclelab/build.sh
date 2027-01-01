#!/bin/sh
set -eu
cd "$(dirname "$0")"
c++ -std=c++17 -O2 -fPIC -shared desktop.cpp simulation/VehicleModel.cpp \
    can/SignalEncoder.cpp can/MessageScheduler.cpp -o "$1"
