// Reverse engineering toolkit: heatmap, discovery, events, before/after, graphs and signal status
import QtQuick
import QtQuick.Controls

Rectangle {
    id: page
    required property var host
    color: "#18191f"

    readonly property var tabs: ["Bit heatmap", "Find signals", "Events", "Before / after", "Graph", "Tracked signals"]
    readonly property var colors: [theme.highlight, "#72dfc2", "#ffcd74", "#72bbff"]
    property int tab: 0
    property var logs: []
    property var chosen: []
    property string log: ""
    property var ids: []
    property string heatId: ""
    property var rows: []
    property var differences: []
    property var tracked: []
    property var picked: []
    property var plot: ({duration: 0, series: []})
    property string message: ""
    property bool failed: false
    property string job: ""
    property var heatRow: ids.find(r => r.ident === heatId) || null
    readonly property var help: [
        "How often each bit changes between frames. Brighter means busier. C marks a counter, Σ a checksum. Click a bit to graph it.",
        "Compare one or more recordings. Tick logs where you did something and logs where you did not: fields that move in only some rank first.",
        "Finds bits that change right after your marks. Press Mark while recording, use Trigger coach, or type the times.",
        "Take the first snapshot, do one action on the vehicle, then take the second. Bits that were already busy are ignored.",
        "Overlay up to four fields from one recording. Each line is scaled to its own range.",
        "Signals you are working on. Set each one to Unknown, Suspected or Confirmed."]

    function say(text, bad) { message = text; failed = !!bad }
    function refresh() {
        logs = toolkit.recordings()
        chosen = chosen.filter(n => logs.includes(n))
        if (!logs.includes(log)) log = logs[0] || ""
        if (!chosen.length && log) chosen = [log]
        tracked = toolkit.tracked()
    }
    function reset() {
        ids = []; heatId = ""; rows = []; differences = []; picked = []; log = ""; chosen = []
        plot = {duration: 0, series: []}
        say("")
        if (visible) { refresh(); show(0) }
    }
    function run(action, data) {
        let error = toolkit.start(action, JSON.stringify(data))
        if (error) return say(error, true)
        job = action
        say("Analysing…")
    }
    function show(n) {
        tab = n
        say("")
        rows = []
        refresh()
        if (n === 0 && log) run("heat", {name: log})
        if (n === 4) draw()
    }
    function chooseLog(name) {
        if (name === log) return
        log = name; ids = []; heatId = ""; rows = []; picked = []
        plot = {duration: 0, series: []}
        if (tab === 0) run("heat", {name: log})
    }
    function toggleLog(name) {
        chosen = chosen.includes(name) ? chosen.filter(n => n !== name) : chosen.concat(name)
    }
    function same(a, b) { return a.ident === b.ident && a.start === b.start && a.length === b.length && a.big === b.big }
    function graphField(item) {
        if (!log) return say("Choose a recording to graph this field.", true)
        if (!picked.some(p => same(p, item))) picked = picked.concat(item).slice(-4)
        show(4)
    }
    function draw() {
        if (log && picked.length) run("series", {name: log, specs: picked})
        else { plot = {duration: 0, series: []}; chart.requestPaint() }
    }
    function trackField(item, status) {
        let error = toolkit.track(JSON.stringify(Object.assign({}, item, {status: status})))
        if (error) return say(error, true)
        tracked = toolkit.tracked()
        say(status ? item.ident + " " + item.field + " saved as " + status + "." : "Removed.")
    }
    function draftField(item) {
        trackField(item, (tracked.find(s => same(s, item)) || {}).status || "Suspected")
        let shape = ids.find(r => r.ident === item.ident)
        host.draft({ident: item.ident, start: item.start, length: item.length, big: item.big, signed: !!item.signed,
                    dlc: item.dlc || (shape ? shape.rates.length / 8 : 8)})
    }
    onVisibleChanged: if (visible) { refresh(); if (tab === 0 && log && !ids.length) run("heat", {name: log}) }

    Connections {
        target: theme
        function onChanged() { chart.requestPaint() }
    }
    Timer {
        interval: 120
        repeat: true
        running: !!page.job
        onTriggered: {
            let result = toolkit.result()
            if (result.running) return
            let done = page.job
            page.job = ""
            if (result.error) return page.say(result.error, true)
            if (done === "heat") {
                page.ids = result.ids
                if (!page.ids.some(r => r.ident === page.heatId)) page.heatId = page.ids.length ? page.ids[0].ident : ""
                page.say(page.ids.length + " IDs in " + page.log)
            } else if (done === "series") {
                page.plot = result
                chart.requestPaint()
                page.say(result.duration.toFixed(1) + " s of " + page.log)
            } else {
                page.rows = result.rows
                page.say(result.rows.length + " results" + (done === "events" ? " from " + result.events + " events" : ""))
            }
        }
    }

    component Hint: UiText { color: "#aaa9ba"; font.pixelSize: 13 }
    component Panel: Rectangle { radius: 10; color: "#212229"; border.color: "#31323d" }
    component LogPicker: Selector {
        width: 260; height: 38
        model: page.logs
        currentIndex: page.logs.indexOf(page.log)
        displayText: page.log || "No recordings"
        onActivated: page.chooseLog(currentText)
    }
    component Results: ListView {
        id: results
        clip: true
        spacing: 2
        ScrollBar.vertical: ScrollBar {}
        delegate: Rectangle {
            id: line
            required property var modelData
            width: results.width - 10; height: 42; radius: 6; color: "#262733"
            Row {
                x: 10; anchors.verticalCenter: parent.verticalCenter; spacing: 10
                UiText { width: 100; height: 30; text: line.modelData.ident; color: theme.highlight; font.family: "monospace" }
                UiText { width: 96; height: 30; text: line.modelData.field }
                UiText { width: 140; height: 30; text: line.modelData.kind }
                Hint { width: Math.max(80, line.width - 696); height: 38; y: -4; font.pixelSize: 12; wrapMode: Text.Wrap; maximumLineCount: 2; text: line.modelData.detail }
                UiText { width: 46; height: 30; text: line.modelData.score + "%"; horizontalAlignment: Text.AlignRight }
            }
            Row {
                anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                visible: !["Constant", "New ID", "Stopped"].includes(line.modelData.kind)
                UiChip { text: "Graph"; onClicked: page.graphField(line.modelData) }
                UiChip { text: "Track"; onClicked: page.trackField(line.modelData, "Unknown") }
                UiChip { text: "DBC"; onClicked: page.draftField(line.modelData) }
            }
        }
    }

    Column {
        x: 20; y: 14; width: parent.width - 40; spacing: 10
        Row {
            spacing: 16
            UiText { text: "Toolkit"; font.pixelSize: 25; font.bold: true; height: 34 }
            Row {
                spacing: 5
                Repeater {
                    model: page.tabs
                    delegate: UiChip {
                        required property string modelData
                        required property int index
                        text: modelData; checked: page.tab === index
                        enabled: !page.job
                        onClicked: page.show(index)
                    }
                }
            }
        }
        Hint { width: parent.width; height: 22; text: page.help[page.tab] }
        UiText { width: parent.width; height: 20; font.pixelSize: 13; text: page.message; color: page.failed ? "#ff9ca9" : "#88dfc5" }

        Item {
            id: body
            width: parent.width
            height: page.height - y - 28

            // Bit heatmap
            Item {
                anchors.fill: parent
                visible: page.tab === 0
                LogPicker { id: heatPicker }
                Panel {
                    y: 46; width: 220; height: parent.height - y
                    ListView {
                        anchors.fill: parent; anchors.margins: 8; clip: true; model: page.ids
                        ScrollBar.vertical: ScrollBar {}
                        delegate: Rectangle {
                            required property var modelData
                            width: ListView.view.width; height: 30; radius: 5
                            color: page.heatId === modelData.ident ? Qt.darker(theme.highlight, 3.45) : "transparent"
                            UiText { x: 8; height: 30; text: parent.modelData.ident; font.family: "monospace" }
                            Hint { anchors.right: parent.right; anchors.rightMargin: 8; height: 30; text: parent.modelData.count }
                            MouseArea { anchors.fill: parent; onClicked: page.heatId = parent.modelData.ident }
                        }
                    }
                }
                Panel {
                    x: 232; y: 46; width: parent.width - x; height: parent.height - y
                    Row {
                        x: 60; y: 10
                        Repeater {
                            model: 8
                            Hint { required property int index; width: (parent.parent.width - 80) / 8; text: "bit " + (7 - index); horizontalAlignment: Text.AlignHCenter }
                        }
                    }
                    Flickable {
                        id: heatView
                        x: 10; y: 34; width: parent.width - 20; height: parent.height - 44; clip: true
                        contentHeight: grid.height
                        ScrollBar.vertical: ScrollBar {}
                        Column {
                            id: grid
                            Repeater {
                                model: page.heatRow ? page.heatRow.rates.length / 8 : 0
                                delegate: Row {
                                    id: byteRow
                                    required property int index
                                    UiText { width: 50; height: cellHeight; text: "B" + byteRow.index; color: theme.highlight }
                                    property real cellHeight: Math.max(30, Math.min(56, heatView.height / 8))
                                    Repeater {
                                        model: 8
                                        delegate: Rectangle {
                                            required property int index
                                            property int n: byteRow.index * 8 + 7 - index
                                            property real rate: page.heatRow ? page.heatRow.rates[n] || 0 : 0
                                            property string label: page.heatRow ? page.heatRow.labels[n] || "" : ""
                                            width: (heatView.width - 60) / 8; height: byteRow.cellHeight; color: "transparent"
                                            Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 5; color: "#30313c" }
                                            Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 5; color: theme.accent; opacity: parent.rate ? .15 + .75 * Math.sqrt(parent.rate) : 0 }
                                            UiText { anchors.centerIn: parent; font.pixelSize: 13; text: (parent.label ? parent.label + "  " : "") + (parent.rate ? (parent.rate * 100 < 1 ? "<1%" : Math.round(parent.rate * 100) + "%") : "–") }
                                            MouseArea {
                                                anchors.fill: parent
                                                onClicked: page.graphField({ident: page.heatId, start: parent.n, length: 1, big: false, field: "B" + byteRow.index + "." + parent.n % 8})
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Find signals
            Item {
                anchors.fill: parent
                visible: page.tab === 1
                Panel {
                    width: 260; height: parent.height
                    Hint { x: 12; y: 8; height: 24; text: "Recordings to include" }
                    ListView {
                        x: 8; y: 36; width: parent.width - 16; height: parent.height - 132; clip: true; model: page.logs; spacing: 3
                        ScrollBar.vertical: ScrollBar {}
                        delegate: UiChip {
                            required property string modelData
                            width: ListView.view.width - 8
                            text: modelData; checked: page.chosen.includes(modelData)
                            onClicked: page.toggleLog(modelData)
                        }
                    }
                    Column {
                        x: 12; anchors.bottom: parent.bottom; anchors.bottomMargin: 12; spacing: 8
                        UiButton { width: 236; primary: true; text: "Find signals"; enabled: !page.job && page.chosen.length > 0; onClicked: page.run("discover", {names: page.chosen}) }
                        UiButton { width: 236; text: "Counters and checksums"; enabled: !page.job && page.chosen.length > 0; onClicked: page.run("identify", {names: page.chosen}) }
                    }
                }
                Results { x: 272; width: parent.width - x; height: parent.height; model: page.tab === 1 ? page.rows : [] }
            }

            // Events
            Item {
                anchors.fill: parent
                visible: page.tab === 2
                Row {
                    spacing: 8
                    LogPicker {}
                    Hint { text: "Times (s)"; height: 38 }
                    UiField { id: times; width: 230; height: 38; placeholderText: "Blank uses marks, or 2.5 8 14" }
                    Hint { text: "Window (s)"; height: 38 }
                    UiField { id: window_; width: 60; height: 38; text: "1" }
                    UiButton { text: "Find matches"; primary: true; enabled: !page.job && !!page.log; onClicked: page.run("events", {name: page.log, times: times.text, window: window_.text}) }
                }
                Results { y: 48; width: parent.width; height: parent.height - y; model: page.tab === 2 ? page.rows : [] }
            }

            // Before and after
            Item {
                anchors.fill: parent
                visible: page.tab === 3
                Row {
                    spacing: 8
                    UiButton {
                        text: "1 · Snapshot before"
                        onClicked: {
                            let result = toolkit.snapshot("before")
                            page.differences = []
                            page.say(result.error || "Holding " + result.ids + " IDs. Do the action, then take the second snapshot.", !!result.error)
                        }
                    }
                    UiButton {
                        text: "2 · Snapshot after"; primary: true
                        onClicked: {
                            let result = toolkit.snapshot("after")
                            page.differences = result.rows || []
                            page.say(result.error || page.differences.length + " differences", !!result.error)
                        }
                    }
                    Hint { height: 38; text: "Source: " + page.host.active }
                }
                Results { y: 48; width: parent.width; height: parent.height - y; model: page.differences }
            }

            // Graph
            Item {
                anchors.fill: parent
                visible: page.tab === 4
                Row {
                    id: graphBar
                    spacing: 8
                    LogPicker {}
                    UiButton { text: "Update"; enabled: !page.job && page.picked.length > 0; onClicked: page.draw() }
                    UiButton { text: "Clear"; enabled: page.picked.length > 0; onClicked: { page.picked = []; page.draw() } }
                }
                Flow {
                    id: legend
                    y: 48; width: parent.width; spacing: 8
                    Repeater {
                        model: page.picked
                        delegate: UiChip {
                            id: key_
                            required property var modelData
                            required property int index
                            property var trace: page.plot.series[index]
                            text: modelData.ident + " " + modelData.field + (trace ? "  " + trace.low + "–" + trace.high : "") + "  ✕"
                            contentItem: UiText { text: key_.text; color: page.colors[key_.index]; font.pixelSize: 13; horizontalAlignment: Text.AlignHCenter }
                            onClicked: { page.picked = page.picked.filter((p, i) => i !== index); page.draw() }
                        }
                    }
                }
                Panel {
                    y: 90; width: parent.width; height: parent.height - y
                    Canvas {
                        id: chart
                        anchors.fill: parent; anchors.margins: 14
                        onWidthChanged: requestPaint()
                        onHeightChanged: requestPaint()
                        onPaint: {
                            let g = getContext("2d")
                            g.reset()
                            page.plot.series.forEach((trace, n) => {
                                g.beginPath()
                                g.strokeStyle = page.colors[n]
                                g.lineWidth = 1.6
                                let span = trace.high - trace.low || 1
                                trace.points.forEach((p, i) => {
                                    let x = width * p[0] / Math.max(.001, page.plot.duration)
                                    let y = height - 3 - (p[1] - trace.low) / span * (height - 6)
                                    if (i) g.lineTo(x, y)
                                    else g.moveTo(x, y)
                                })
                                g.stroke()
                            })
                        }
                    }
                    Hint { anchors.centerIn: parent; visible: !page.picked.length; text: "Choose Graph on any result, or click a bit in the heatmap." }
                }
            }

            // Tracked signals
            ListView {
                id: signalList
                anchors.fill: parent
                visible: page.tab === 5
                clip: true; spacing: 3; model: page.tracked
                ScrollBar.vertical: ScrollBar {}
                Hint { anchors.centerIn: parent; visible: !page.tracked.length; text: "Nothing tracked yet. Choose Track or DBC on a result." }
                delegate: Rectangle {
                    id: entry
                    required property var modelData
                    width: signalList.width - 10; height: 46; radius: 6; color: "#262733"
                    Row {
                        x: 10; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                        UiText { width: 100; height: 32; text: entry.modelData.ident; color: theme.highlight; font.family: "monospace" }
                        UiText { width: 100; height: 32; text: entry.modelData.field }
                        UiField {
                            width: Math.max(110, entry.width - 690); height: 32; placeholderText: "Name or note"; text: entry.modelData.name
                            onEditingFinished: if (text !== entry.modelData.name) page.trackField(Object.assign({}, entry.modelData, {name: text}), entry.modelData.status)
                        }
                        Repeater {
                            model: ["Unknown", "Suspected", "Confirmed"]
                            delegate: UiChip {
                                required property string modelData
                                text: modelData; checked: entry.modelData.status === modelData
                                onClicked: page.trackField(entry.modelData, modelData)
                            }
                        }
                        UiChip { text: "Graph"; onClicked: page.graphField(entry.modelData) }
                        UiChip { text: "DBC"; onClicked: page.draftField(entry.modelData) }
                        UiChip { text: "✕"; onClicked: page.trackField(entry.modelData, "") }
                    }
                }
            }
        }
    }
}
