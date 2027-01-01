import QtQuick
import QtQuick.Controls

Item {
    id: page
    required property var host
    required property var navigation
    readonly property var options: theme.options
    property string message: ""
    function save(key, value) {
        message = theme.setOption(key, JSON.stringify(value))
    }
    function move(index, offset) {
        let order = options.order.slice()
        let item = order.splice(index, 1)[0]
        order.splice(index + offset, 0, item)
        save("order", order)
    }
    component Header: UiText { font.bold: true; font.pixelSize: 18; height: 30 }
    component Hint: UiText { color: "#aaa9ba"; font.pixelSize: 13; height: 24 }
    component Card: Rectangle { color: "#212229"; radius: 10; border.color: "#31323d" }
    component Option: Row {
        id: choice
        property string title
        property string key
        spacing: 12
        width: parent.width
        UiText { width: parent.width - 100; height: 32; text: choice.title }
        UiChip {
            width: 88
            checked: page.options[choice.key]
            text: checked ? "On" : "Off"
            onClicked: page.save(choice.key, !checked)
        }
    }
    component SizeOption: Column {
        id: sizeOption
        property string key
        property string title
        property int low
        property int high
        property string unit
        width: parent.width
        UiText { text: sizeOption.title + "  ·  " + Math.round(widthControl.value) + sizeOption.unit }
        UiGauge {
            id: widthControl
            width: parent.width
            from: sizeOption.low
            to: sizeOption.high
            stepSize: 1
            value: page.options[sizeOption.key]
            onPressedChanged: if (!pressed) page.save(sizeOption.key, Math.round(value))
            Keys.onReleased: page.save(sizeOption.key, Math.round(value))
        }
    }
    Column {
        x: 22
        y: 16
        width: parent.width - 44
        spacing: 14
        Row {
            width: parent.width
            Header { text: "Settings"; font.pixelSize: 26; width: 160 }
            Hint { text: page.message; color: "#ff9ca9"; width: parent.width - 160 }
        }
        Row {
            width: parent.width
            spacing: 16
            Card {
                width: (parent.width - 16) * .53
                height: page.height - 84
                Column {
                    x: 18
                    y: 16
                    width: parent.width - 36
                    spacing: 10
                    Header { text: "Theme" }
                    Row {
                        spacing: 10
                        Rectangle { width: 38; height: 38; radius: 8; color: theme.accent; border.color: "#727482" }
                        UiButton { text: "Choose color"; onClicked: page.message = theme.pickColor() }
                        UiField {
                            width: 104; height: 38; text: theme.accent.toString()
                            onAccepted: page.save("accent", text)
                            onEditingFinished: text = Qt.binding(() => theme.accent.toString())
                        }
                        UiButton { text: "Reset"; onClicked: page.save("accent", theme.highlight) }
                    }
                    Rectangle { width: parent.width; height: 1; color: "#373842" }
                    Header { text: "Startup" }
                    Option { title: "Play Demo on startup"; key: "demo" }
                    Hint { text: page.options.demo ? "Open with simulated traffic." : "Open disconnected. Choose an interface in Connections." }
                    Rectangle { width: parent.width; height: 1; color: "#373842" }
                    Header { text: "Workspace layout" }
                    Option { title: "Show sidebar"; key: "sidebar" }
                    Option { title: "Show frame history graph"; key: "graph" }
                    Option { title: "Compact frame rows"; key: "compact" }
                    SizeOption { title: "Bit inspector width"; key: "inspector"; low: 35; high: 60; unit: "%" }
                    SizeOption { title: "DBC tree width"; key: "tree"; low: 180; high: 350; unit: " px" }
                }
            }
            Card {
                width: (parent.width - 16) * .47
                height: page.height - 84
                Column {
                    x: 18; y: 16; width: parent.width - 36; spacing: 8
                    Row {
                        width: parent.width
                        Header { width: parent.width - 100; text: "Page order" }
                        UiChip { text: "Reset"; onClicked: page.save("order", [1,2,3,4,5,6,13,7,8,9,10,11]) }
                    }
                    ListView {
                        width: parent.width
                        height: page.height - 166
                        clip: true
                        model: page.options.order
                        ScrollBar.vertical: ScrollBar {}
                        delegate: Row {
                            id: row
                            required property int modelData
                            required property int index
                            width: ListView.view.width; height: 39; spacing: 6
                            UiText { width: parent.width - 98; height: 32; text: page.navigation[row.modelData - 1][0] }
                            UiChip { text: "↑"; enabled: row.index > 0; onClicked: page.move(row.index, -1) }
                            UiChip { text: "↓"; enabled: row.index < page.options.order.length - 1; onClicked: page.move(row.index, 1) }
                        }
                    }
                }
            }
        }
    }
}
