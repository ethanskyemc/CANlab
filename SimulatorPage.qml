// CANlab | VehicleLab bench controls
import QtQuick
import QtQuick.Controls

Item {
    id: page
    required property var host
    readonly property var state: host.simulation
    readonly property bool running: state.active
    readonly property bool dynamic: mode.currentIndex === 0
    property string message: ""
    onVisibleChanged: {
        if (!visible)
            confirm.checked = false
    }
    property color muted: "#aaa9ba"
    property color accent: theme.highlight

    function controls() {
        return [ignition.currentIndex, range.currentIndex, pedal.value, brake.value,
                steering.value, left.checked, right.checked, hazard.checked,
                door.checked, lights.checked, horn.down, parking.checked,
                speed.value, rpm.value, fuel.value]
    }

    function update() {
        if (running)
            api.updateSimulator(JSON.stringify(controls()))
    }

    function start() {
        message = api.startSimulator(endpoint.currentText.charAt(0), network.currentIndex + 1,
                                     dynamic, JSON.stringify(controls()))
        host.simulation = api.simulator()
    }

    component Caption: UiText {
        color: page.muted
        height: 22
        font.pixelSize: 13
    }
    component Panel: Rectangle {
        color: "#212229"
        radius: 10
        border.color: "#31323d"
    }
    component Control: Row {
        id: control
        property string title
        property string units: "%"
        property alias value: slider.value
        property alias from: slider.from
        property alias to: slider.to
        width: parent.width
        height: 36
        spacing: 8
        UiText { width: 108; height: 36; text: control.title }
        UiGauge {
            id: slider
            width: control.width - 220
            height: 36
            to: 100
            stepSize: 1
            Accessible.name: control.title
            onMoved: page.update()
        }
        UiText {
            width: 96
            height: 36
            horizontalAlignment: Text.AlignRight
            color: page.accent
            text: Math.round(slider.value) + " " + control.units
        }
    }
    component Toggle: UiChip {
        checkable: true
        onClicked: page.update()
    }
    component Metric: Column {
        property string title
        property string reading
        width: parent.width / 3
        Caption { text: parent.title }
        UiText { text: parent.reading; font.pixelSize: 25; font.bold: true }
    }

    Column {
        x: 20
        y: 16
        width: parent.width - 40
        spacing: 12
        Row {
            width: parent.width
            UiText { text: "CAN simulator"; font.bold: true; font.pixelSize: 25; width: 230; height: 38 }
            Caption { height: 38; text: "VehicleLab  ·  Generic ICE 1.1.0  ·  Synthetic" }
        }
        Panel {
            width: parent.width
            height: 122
            Column {
                x: 16
                y: 12
                width: parent.width - 32
                spacing: 8
                Row {
                    width: parent.width
                    spacing: 10
                    Selector {
                        id: endpoint
                        width: parent.width - 565
                        height: 38
                        enabled: !page.running
                        model: []
                        function refreshEndpoints() {
                            if (String(model) !== String(page.state.endpoints)) {
                                model = page.state.endpoints
                                confirm.checked = false
                            }
                        }
                        Component.onCompleted: refreshEndpoints()
                        Connections {
                            target: page.host
                            function onSimulationChanged() { endpoint.refreshEndpoints() }
                        }
                        displayText: count ? currentText : "Connect a CAN interface"
                        onActivated: confirm.checked = false
                    }
                    Selector {
                        id: network
                        width: 225
                        height: 38
                        enabled: !page.running
                        model: ["Powertrain · 500 kbit/s", "Body · 125 kbit/s"]
                        onActivated: confirm.checked = false
                    }
                    Selector {
                        id: mode
                        width: 120
                        height: 38
                        enabled: !page.running
                        model: ["Dynamic", "Manual"]
                    }
                    UiButton {
                        width: 170
                        text: page.running ? "Stop transmission" : "Start transmission"
                        primary: true
                        enabled: page.running || (endpoint.count > 0 && endpoint.currentIndex >= 0 && confirm.checked)
                        onClicked: {
                            if (page.running) host.stopTx()
                            else page.start()
                            confirm.checked = false
                        }
                    }
                }
                Row {
                    spacing: 12
                    UiChip {
                        id: confirm
                        visible: !page.running
                        checkable: true
                        text: "Isolated bench · bitrate matched"
                    }
                    UiChip {
                        visible: !page.running
                        enabled: !host.snap.rec
                        text: "Manage connections"
                        onClicked: host.manager()
                    }
                    UiText {
                        height: 32
                        color: page.running ? "#ff9aac" : page.muted
                        text: page.state.status + "  ·  " + page.state.count + " submitted"
                    }
                }
                Caption {
                    text: page.message || (page.dynamic ?
                        "Hold Start for 0.65 s in P or N, then select Run. Use D and the accelerator to drive." :
                        "Set speed, RPM and fuel directly. Other signals use the profile defaults.")
                    color: page.message ? "#ff9aac" : page.muted
                }
            }
        }
        Row {
            width: parent.width
            spacing: 12
            Panel {
                width: (parent.width - 12) * .49
                height: 350
                Column {
                    x: 16
                    y: 14
                    width: parent.width - 32
                    spacing: 8
                    UiText { text: "Drivetrain"; font.bold: true; font.pixelSize: 17 }
                    Row {
                        spacing: 8
                        Selector {
                            id: ignition
                            width: 142
                            height: 36
                            model: ["Off", "Accessory", "Run", "Start"]
                            onActivated: page.update()
                        }
                        Selector {
                            id: range
                            width: 108
                            height: 36
                            model: ["P", "R", "N", "D", "L"]
                            onActivated: page.update()
                        }
                        Toggle { id: parking; text: "Parking brake" }
                    }
                    Control { id: pedal; title: "Accelerator" }
                    Control { id: brake; title: "Brake" }
                    Control { id: steering; title: "Steering"; from: -720; to: 720; value: 0; units: "°" }
                    Control { id: speed; title: "Speed"; to: 255; units: "km/h"; visible: !page.dynamic }
                    Control { id: rpm; title: "Engine"; to: 12000; units: "rpm"; visible: !page.dynamic }
                    Control { id: fuel; title: "Fuel"; value: 70; visible: !page.dynamic }
                }
            }
            Panel {
                width: (parent.width - 12) * .51
                height: 350
                Column {
                    x: 16
                    y: 14
                    width: parent.width - 32
                    spacing: 14
                    UiText { text: "Vehicle state"; font.bold: true; font.pixelSize: 17 }
                    Row {
                        width: parent.width
                        Metric { title: "Speed"; reading: (page.state.readings[0] || 0).toFixed(1) + " km/h" }
                        Metric { title: "Engine"; reading: Math.round(page.state.readings[1] || 0) + " rpm" }
                        Metric { title: "Fuel"; reading: (page.state.readings[2] || 0).toFixed(1) + "%" }
                    }
                    Caption {
                        text: page.state.readings[4] ? "Cranking" : page.state.readings[3] ? "Engine running" :
                              page.running && page.dynamic && network.currentIndex === 0 && ignition.currentIndex < 2 ?
                              "Powertrain asleep · select Run or Start" : "Engine off"
                    }
                    Rectangle { width: parent.width; height: 1; color: "#41414f" }
                    UiText { text: "Body controls"; font.bold: true; font.pixelSize: 17 }
                    Flow {
                        width: parent.width
                        spacing: 6
                        Toggle { id: left; text: "Left turn" }
                        Toggle { id: right; text: "Right turn" }
                        Toggle { id: hazard; text: "Hazards" }
                        Toggle { id: door; text: "Driver door" }
                        Toggle { id: lights; text: "Headlights" }
                        UiChip { id: horn; text: "Hold horn"; onDownChanged: page.update() }
                    }
                    Caption { text: "Body signals use the 125 kbit/s network." }
                }
            }
        }
    }
}
