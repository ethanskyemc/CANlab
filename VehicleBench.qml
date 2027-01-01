import QtQuick
import QtWebEngine
import QtWebChannel

WebEngineView {
    id: view
    required property var host
    url: Qt.resolvedUrl("vehiclelab/data/index.html")
    backgroundColor: "#17171e"
    settings.localContentCanAccessRemoteUrls: false
    settings.javascriptCanOpenWindows: false
    webChannel: WebChannel {
        registeredObjects: [bridge]
    }
    QtObject {
        id: bridge
        WebChannel.id: "bench"
        function request(path, payload) {
            return api.benchRequest(path, payload)
        }
        function manage() { view.host.manager() }
        function exportDbc() { return api.exportBenchDbc() }
    }
    function applyTheme() {
        view.runJavaScript("document.documentElement.style.setProperty('--violet','" + theme.highlight + "')")
    }
    Connections { target: theme; function onChanged() { view.applyTheme() } }
    onLoadingChanged: info => { if (info.status === WebEngineView.LoadSucceededStatus) applyTheme() }
    onNavigationRequested: request => {
        if (request.url.toString().split("#")[0] !== Qt.resolvedUrl("vehiclelab/data/index.html").toString())
            request.action = WebEngineNavigationRequest.IgnoreRequest
    }
}
