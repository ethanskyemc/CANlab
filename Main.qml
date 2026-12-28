// CANlab 0.2 - purple touch monitor, byte history and DBC readout
import QtQuick
import QtQuick.Controls
ApplicationWindow {
 id: win
 visible: true
 width: 1100; height: 720
 visibility: Window.Maximized
 color: "#0e0e16"; title: "Circuit Canyon | CANlab"
 property var snap: ({ids:[],data:{},points:[],rec:false,total:0,status:"",decoded:""})
 property var keys: []
 property string selected: ""
 property int col: 1
 property string note: ""
 property string active: "Demo"
 property color purple: "#bb95ff"
 component Txt: Text { color: "#e9e8f5"; font.pixelSize: 16; verticalAlignment: Text.AlignVCenter }
 component Btn: Button {
  id: btn
  property bool accent: false
  height: 48
  opacity: enabled ? 1 : .45
  contentItem: Txt { text: btn.text; horizontalAlignment: Text.AlignHCenter; color: btn.accent?"#120c1e":"white" }
  background: Rectangle { radius: 8; color: btn.down?"#7652b2":btn.accent?win.purple:"#272634" }
 }
 function refreshView() {
  snap=api.poll(selected,col)
  if (keys.join()!==snap.ids.join()) keys=snap.ids
  if (!selected && snap.ids.length) selected=snap.ids[0]
  graph.requestPaint()
 }
 Component.onCompleted: { api.connectBus("Demo"); refreshView() }
 Timer { interval: 125; running:true; repeat:true; onTriggered: win.refreshView() }
 Column {
  x:20; y:18; width:parent.width-40; spacing:12
  Row {
   spacing:10
   Txt { text:"◢ CANlab"; color:purple; font.bold:true; font.pixelSize:24; width:145; height:48 }
   ComboBox { id: devices; model:api.scan(); width:145; height:48; enabled:!snap.rec }
   Btn { text:"Scan"; enabled:!snap.rec; onClicked:devices.model=api.scan() }
   Btn { text:"Connect"; enabled:!snap.rec; onClicked:{active=devices.currentText;selected="";note="";api.connectBus(active);win.refreshView()} }
   Btn { text:"Reload DBC"; onClicked:api.reload() }
   Btn { text:snap.rec?"■ Stop":"● Record"; accent:true; onClicked:{note=api.record();win.refreshView()} }
  }
  Txt { width:parent.width; elide:Text.ElideRight; text:(active==="Demo"?"SIMULATED":active)+"     /     "+snap.total+" frames     /     "+snap.status+"     "+note; color:"#84e0d3" }
  Rectangle {
   width:parent.width; height:Math.max(130,win.height-365); color:"#171721"; radius:10
   ListView {
    id: list; anchors.fill:parent; clip:true; model:win.keys
    ScrollBar.vertical: ScrollBar {}
    delegate: Rectangle {
     required property string modelData
     width:list.width; height:52
     color:selected===modelData?"#33264e":"transparent"
     Txt { x:14; height:52; text:modelData; color:purple; font.family:"monospace" }
     Flickable {
      x:112; width:parent.width-124; height:52; clip:true; contentWidth:bytes.width
      Row {
       id:bytes
       property var values:(win.snap.data[key]||"").split(" ").filter(function(x){return x.length})
       Repeater {
        model:bytes.values.length
        delegate: Rectangle {
         required property int index
         width:Math.max(52,Math.min(88,(list.width-124)/8)); height:52
         color:selected===frameId && col===index?"#8053c8":"transparent"
         property string frameId: bytes.key
         Txt { anchors.centerIn:parent; text:bytes.values[index]||""; font.family:"monospace"; font.pixelSize:18 }
         TapHandler { onTapped:{selected=frameId;col=index;win.refreshView()} }
        }
       }
       property string key: modelData
      }
     }
    }
   }
  }
  Txt { text:(selected?"0x"+selected+"    /    B"+col+"    /    "+(snap.points.length?snap.points[snap.points.length-1]:"—"):"Waiting for frames")+"     ·     Last 180 samples"; color:purple }
  Canvas {
   id:graph; width:parent.width; height:130
   onPaint:{
    let g=getContext("2d"); g.fillStyle="#171721"; g.fillRect(0,0,width,height)
    g.fillStyle="#302c40"
    for(let j=1;j<12;j++)g.fillRect(j*width/12,0,1,height)
    g.beginPath(); g.lineWidth=2; g.strokeStyle="#bd94ff"
    for(let i=0;i<snap.points.length;i++)g.lineTo(width*(180-snap.points.length+i)/180,height-4-snap.points[i]*(height-8)/255)
    g.stroke()
   }
  }
  Txt { width:parent.width; wrapMode:Text.Wrap; text:snap.decoded||"Tap a byte to chart it.   •   Logs and active.dbc live in ~/CANlabData" }
 }
}
