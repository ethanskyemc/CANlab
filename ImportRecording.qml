import QtQuick
import QtQuick.Controls

Popup {
    id: dialog
    anchors.centerIn: parent
    width: Math.min(620, parent.width - 32)
    height: content.implicitHeight + 44
    padding: 22
    modal: true
    focus: true
    closePolicy: busy ? Popup.NoAutoClose : Popup.CloseOnEscape
    signal imported(string name, string status)
    property bool paired: false
    property bool busy: false
    property bool align: false
    property string first: ""
    property string second: ""
    property string message: ""
    background: Rectangle { color: "#202129"; radius: 14; border.color: theme.highlight }
    onOpened: {
        paired = false
        first = ""
        second = ""
        message = ""
        align = false
        offset.text = "0"
    }
    component InputRow: Row {
        id: row
        property string title
        property string path
        signal picked(string file)
        width: parent.width
        spacing: 10
        UiButton {
            width: 148
            text: row.title
            onClicked: {
                let file = projects.chooseRecording(row.title)
                if (file) row.picked(file)
            }
        }
        UiText {
            width: parent.width - 158
            height: 38
            elide: Text.ElideMiddle
            text: row.path || "Choose a file"
            color: row.path ? "#edeafa" : "#aaa9ba"
        }
    }
    Column {
        id: content
        width: parent.width
        spacing: 14
        UiText { text: "Import recording"; font.bold: true; font.pixelSize: 22 }
        Row {
            spacing: 6
            enabled: !dialog.busy
            UiChip { text: "Single recording"; checked: !dialog.paired; onClicked: dialog.paired = false }
            UiChip { text: "HSCAN + SWCAN"; checked: dialog.paired; onClicked: dialog.paired = true }
        }
        UiText { text: "LOG, TXT, CSV or BLF  ·  CSV columns: timestamp, ID, data"; color: "#aaa9ba" }
        InputRow {
            title: dialog.paired ? "A · HSCAN" : "Browse"
            enabled: !dialog.busy
            path: dialog.first
            onPicked: file => dialog.first = file
        }
        InputRow {
            title: "B · SWCAN"
            visible: dialog.paired
            enabled: !dialog.busy
            path: dialog.second
            onPicked: file => dialog.second = file
        }
        Row {
            visible: dialog.paired
            enabled: !dialog.busy
            spacing: 10
            UiText { text: "Line up by"; height: 34 }
            UiChip { text: "Timestamps"; checked: !dialog.align; onClicked: dialog.align = false }
            UiChip { text: "Starting together"; checked: dialog.align; onClicked: dialog.align = true }
            UiText { text: "SWCAN offset (s)"; height: 34 }
            UiField { id: offset; width: 95; text: "0" }
        }
        UiText {
            width: parent.width
            wrapMode: Text.Wrap
            elide: Text.ElideNone
            color: dialog.busy ? theme.highlight : "#ff9ca9"
            text: dialog.busy ? "Importing frames into the current project…" : dialog.message
            visible: !!text
        }
        Row {
            anchors.right: parent.right
            spacing: 8
            UiButton { text: "Cancel"; enabled: !dialog.busy; onClicked: dialog.close() }
            UiButton {
                text: "Import"
                primary: true
                enabled: !dialog.busy && !!dialog.first && (!dialog.paired || !!dialog.second)
                onClicked: {
                    dialog.message = projects.importRecording(dialog.first, dialog.paired ? dialog.second : "",
                                                              dialog.paired && dialog.align, dialog.paired ? offset.text : "0")
                    dialog.busy = !dialog.message
                }
            }
        }
    }
    Timer {
        interval: 150
        repeat: true
        running: dialog.busy
        onTriggered: {
            let result = projects.importResult()
            if (result.running) return
            dialog.busy = false
            if (result.error) dialog.message = result.error
            else {
                dialog.close()
                dialog.imported(result.name, result.status)
            }
        }
    }
}
