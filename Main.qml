// CANlab 0.5.1 - global search, purple touch monitor, byte history and DBC readout
import QtQuick
import QtQuick.Controls
ApplicationWindow {
 id: win
 font.family:"Inter"
 palette.window:"#212229";palette.windowText:"#ededf6";palette.base:"#17181f";palette.text:"#efeff7";palette.button:"#302e3c";palette.buttonText:"#f1ebff";palette.highlight:Qt.darker(theme.accent,1.45);palette.highlightedText:"white";palette.placeholderText:"#9f9aae"
 visible: true
 width: 1366; height: 820
 visibility: Window.Maximized
 color: "#0e0e16"; title: "Circuit Canyon | CANlab"
 property var snap: ({hits:{},phase:"idle",cells:[],stats:{},ids:[],data:{},points:[],rec:false,total:0,status:"",decoded:""})
 property var keys: []
 property string selected: ""
 property int col: 1
 property string note: ""
 property string active: "Disconnected"
 property string vehicleName: ""
 property var simulation: api.simulator()
 function stopTx(){api.stopSimulator(); simulation=api.simulator()}
 Timer{interval:100;running:true;repeat:true;onTriggered:win.simulation=api.simulator()}
 property color purple: theme.highlight
 component Txt: Text { color: "#e9e8f5"; font.pixelSize: 16; verticalAlignment: Text.AlignVCenter }
 component Btn: Button {
  id: btn
  property bool accent: false
  height: 48
  opacity: enabled ? 1 : .45
  contentItem: Txt { text: btn.text;font.pixelSize:14; horizontalAlignment: Text.AlignHCenter; color: btn.accent?theme.ink:"white" }
  background: Rectangle { radius: 8; border.color:btn.accent?win.purple:"#393944";color: btn.down?Qt.darker(theme.accent,1.45):btn.accent?win.purple:"#272634" }
 }
 property string plotMode:"Byte"
 property var choices:["Byte","LE16","BE16","Bit 0","Bit 1","Bit 2","Bit 3","Bit 4","Bit 5","Bit 6","Bit 7"]
 property var filters:["","",""]
 property int channel:channelBox.currentIndex
 function draft(hit){
  if(studio.running)return
  desk.go(9)
  database.candidate(hit)
 }
 function selectVehicle(name) {
  let error=api.selectVehicle(name)
  if(error){note=error;studio.message=error;return false}
  vehicleName=name
  studio.attributes=name ? studio.cfg.profiles[name] : {}
  studio.message=""
  note=""
  refreshView()
  return true
 }
 function importRecording(){importer.open()}
 function playRecording(name) {
  let error=api.playRecording(name)
  if(error){studio.message=error;work.status=error;return}
  connected("Replay")
  desk.go(2)
 }
 function editChannel(channel){
  if(studio.running)return
  desk.go(9)
  database.changeChannel(channel)
 }
 function showDbc(){
  if(studio.running)return
  desk.go(9)
  database.locate(selected||channelBox.currentText+":")
 }
 function openDatabase(){database.open()}
 // Keep the window open until an unsaved DBC draft is saved or discarded.
 onClosing:close=>{
  win.stopTx()
  if(!dbc.unsaved())return
  close.accepted=false
  studio.stopRun();desk.go(9);database.confirmQuit()
 }
 property string projectName:work.inventory.current||"Default"
 onProjectNameChanged:tools.reset()
 // Bits picked by dragging across the inspector. Motorola counts in reading order, Intel from bit 0.
 property var dragFrom:null
 property var dragTo:null
 property bool intel:false
 property var selection:{
  if(!dragFrom||!dragTo||(dragFrom.byte===dragTo.byte&&dragFrom.bit===dragTo.bit))return null
  let little=intel||dragFrom.byte===dragTo.byte
  let key=t=>little?t.byte*8+t.bit:t.byte*8+7-t.bit
  let lo=Math.min(key(dragFrom),key(dragTo)),hi=Math.max(key(dragFrom),key(dragTo))
  return {little:little,lo:lo,hi:hi,start:little?lo:Math.floor(lo/8)*8+7-lo%8,length:hi-lo+1}
 }
 function picked_(b,n_){
  if(!selection)return false
  let n=selection.little?b*8+n_:b*8+7-n_
  return n>=selection.lo&&n<=selection.hi
 }
 function clearSelection(){dragFrom=null;dragTo=null}
 function createSignal(){
  let field={ident:selected,start:selection.start,length:selection.length,big:!selection.little,signed:false}
  let bytes=(snap.data[selected]||"").split(" ").length
  clearSelection()
  toolkit.track(JSON.stringify(Object.assign({status:"Unknown"},field)))
  draft(Object.assign({dlc:bytes},field))
 }
 function manager(){if(!snap.rec&&!simulation.active)connections.open()}
 function connected(kind){
  frozen=false;active=kind;selected="";col=0;note="";plotMode="Byte"
  channelBox.currentIndex=0;desk.resetRates();refreshView()
 }
 onSelectedChanged:{clearSelection();if(plotMode.startsWith("DBC "))plotMode="Byte"}
 function refreshView() {
  snap=api.poll(selected,col,plotMode)
  if (keys.join()!==snap.ids.join()) keys=snap.ids
  if (!selected && snap.ids.length) {
   selected=snap.ids.find(k=>!channel||k.startsWith(channelBox.currentText+":"))||""
   snap=api.poll(selected,col,plotMode)
  }
  if (plotMode.startsWith("DBC ") && !snap.signals.includes(plotMode)) {
   plotMode="Byte"
   snap=api.poll(selected,col,plotMode)
  }
  let names=Object.keys(snap.hits)
  if(names.join()!==results.join())results=names
  let next=["Byte","LE16","BE16","Bit 0","Bit 1","Bit 2","Bit 3","Bit 4","Bit 5","Bit 6","Bit 7"].concat(snap["signals"]||[])
  if(next.join()!==choices.join())choices=next
  graph.requestPaint()
 }
 Component.onCompleted: {
  if(theme.options.demo) active="Demo"
  api.connectBus(active)
  refreshView()
 }
 Timer { interval: 125; running:true; repeat:true; onTriggered: if(!win.frozen)win.refreshView() }
 property bool hunting:false
 property var results:[]
 function act(cmd){api.action(cmd);win.refreshView()}
 property bool frozen:false
 onFrozenChanged:api.freeze(frozen)
 property int bit:7
 property int page:Math.floor(col/8)
 property var cell:snap.cells[col*8+7-bit]||[]
 property string query:""
 property string filterMode:"All frames"
 property string valueFilter:""
 property var matchingKeys:keys.filter(k=>{
  if(channel>0&&!k.startsWith(channelBox.currentText+":"))return false
  if(!k.split(":").pop().includes(query))return false
  if(filterMode==="All frames")return true
  let data=snap.data[k].split(" ")
  if(!data[col])return false
  let value=parseInt(data[col],16)
  if(filterMode==="Bit set")return !!(value & (1<<bit))
  if(filterMode==="Bit clear")return !(value & (1<<bit))
  return !valueFilter || value===parseInt(valueFilter,16)
 })
 function inspectByte(key, index, position) {
  selected=key
  col=index
  if(position!==undefined){
   bit=position
   plotMode="Bit "+position
  }else if(plotMode.startsWith("DBC "))plotMode="Byte"
  refreshView()
 }
 minimumWidth:900; minimumHeight:540
 component LabelSmall: Text { font.pixelSize:13; color:"#a9a7be"; verticalAlignment:Text.AlignVCenter }
 function toggleRecord(){
  frozen=false;if(!snap.rec)studio.stageFields()
  note=api.record();refreshView()
 }
 Item {
 id:viewport
 transformOrigin:Item.TopLeft
 scale:Math.min(1,win.width/1220,win.height/710)
 width:win.width/scale;height:win.height/scale
 LinkManager{id:connections;host:win}
 ImportRecording{id:importer;onImported:(name,status)=>{
  work.refresh()
  work.status=status
  studio.showRecording(name)
  studio.message=status
 }}
 Workspace {id:desk;anchors.fill:parent;host:win;studio:studio}
 Column {
  visible:desk.page===2||desk.page===3
  x:desk.side+16;y:74;width:parent.width-x-16;spacing:8
  Row {
   width:parent.width;spacing:8
   Txt { text:hunting?"Find bits":"Frames";color:purple;font.bold:true;font.pixelSize:21;width:112;height:48 }
   Btn{text:"Connections";enabled:!snap.rec;onClicked:manager()}
   Selector{id:channelBox;width:120;height:48;model:["All","A","B"];onCurrentIndexChanged:if(currentIndex>=0){
    search.text=filters[currentIndex]
    if(currentIndex&&selected&&!selected.startsWith(currentText+":")){
     selected=keys.find(k=>k.startsWith(currentText+":"))||""
     col=0
     win.refreshView()
    }
   }}
   Btn{visible:active==="Replay"&&!frozen;text:snap.paused?"Play":"Pause";onClicked:{api.pauseReplay();win.refreshView()}}
   Btn{visible:active==="Replay";text:"Stop";onClicked:{api.stopPlayback();refreshView()}}
   Selector{width:148;height:48;model:choices;currentIndex:Math.max(0,choices.indexOf(plotMode));onActivated:{
    plotMode=currentText
    if(plotMode.startsWith("Bit "))bit=Number(plotMode.slice(4))
    win.refreshView()
   }}
   Btn{text:"DBC";onClicked:win.showDbc()}
   Btn{text:frozen?"Resume":"Freeze";accent:frozen;onClicked:{frozen=!frozen;win.refreshView()}}
   Btn{visible:parent.width>1050||active!=="Replay";text:visibility===Window.FullScreen?"Window":"Full screen";onClicked:win.visibility=win.visibility===Window.FullScreen?Window.Maximized:Window.FullScreen}
  }
  Txt{height:25;width:parent.width;elide:Text.ElideRight;color:snap.rec?"#ff8499":"#79e2cd";text:(snap.rec?"● REC    ":"")+(frozen?"FROZEN    ":"")+active+"    /    "+snap.total+" frames    /    "+snap.ids.length+" IDs    /    "+snap.status+"    "+note}
  Row {
   spacing:12;width:parent.width;height:Math.max(334,viewport.height-(theme.options.graph?326:230))
   Rectangle {
    id:monitor;width:parent.width-panel.width-12;height:parent.height;color:"#212229";radius:10
    Item {anchors.fill:parent;visible:!hunting
    TextField{id:search;width:parent.width-354;x:10;y:8;height:40;placeholderText:"Filter hex ID";color:"white";placeholderTextColor:"#a09ab5";background:Rectangle{color:"#262533";radius:6}
     onTextChanged:{query=text.trim().toUpperCase().replace(/^0X/,"");filters[channel]=text}}
    Row{anchors.right:parent.right;anchors.rightMargin:10;y:8;spacing:6
     Selector{width:150;height:40;model:["All frames","Byte equals","Bit set","Bit clear"]
      onActivated:win.filterMode=currentText}
     UiField{width:68;height:40;visible:filterMode==="Byte equals";placeholderText:"Hex";maximumLength:2
      validator:RegularExpressionValidator{regularExpression:/[a-fA-F0-9]{0,2}/}
      onTextChanged:win.valueFilter=text}
     LabelSmall{width:100;height:40;text:filterMode==="All frames"?matchingKeys.length+" IDs":
      "B"+col+(filterMode==="Byte equals"?"":" · bit "+bit)}
    }
    Row{x:12;y:55;LabelSmall{text:"CAN ID";width:116}LabelSmall{text:"Hz";width:48}LabelSmall{text:"COUNT";width:80}LabelSmall{text:"DATA   /   HEX"}}
    ListView {
     id:list;y:78;width:parent.width;height:parent.height-y;clip:true;model:matchingKeys
     ScrollBar.vertical:ScrollBar{}
     delegate:Rectangle {
      id:line;required property string modelData
      width:list.width;height:theme.options.compact?32:46;color:selected===modelData?Qt.darker(theme.highlight,3.45):(snap.changed||[]).includes(modelData)?"#263f43":"transparent"
      property var nums:snap.stats[modelData]||[0,0]
      Row{x:12;height:line.height
       Txt{text:line.modelData;font.pixelSize:14;color:line.modelData.startsWith("B:")?"#75e3c5":purple;width:116;height:line.height;font.family:"monospace"}
       Txt{text:line.nums[0];width:48;height:line.height}
       Txt{text:line.nums[1];width:80;height:line.height}
      }
      TapHandler{onTapped:win.inspectByte(line.modelData,0)}
      Flickable{
       x:256;width:parent.width-x-8;height:line.height;clip:true;contentWidth:bytes.width
       Row{id:bytes;property var vals:(snap.data[line.modelData]||"").split(" ")
        Repeater{model:bytes.vals.length
         delegate:Rectangle{required property int index;width:Math.max(37,(list.width-264)/8);height:line.height;color:selected===line.modelData&&col===index?Qt.darker(theme.accent,1.45):"transparent"
          Txt{anchors.centerIn:parent;text:bytes.vals[index]||"";font.family:"monospace"}
          MouseArea{anchors.fill:parent;onClicked:win.inspectByte(line.modelData,index)}
         }
        }
       }
      }
     }
    }
   }
    Column {
     visible:hunting;x:10;y:8;width:monitor.width-20;spacing:6
     Row{spacing:6;enabled:!frozen
      Btn{text:snap.phase==="idle"?"Learn":"Relearn";accent:snap.phase!=="learn";onClicked:win.act("learn")}
      Btn{text:"Watch";enabled:snap.phase==="learn"&&snap.eligible>0;accent:enabled;onClicked:win.act("watch")}
      Btn{text:"Clear";onClicked:win.act("reset")}
      Btn{text:"Demo switch";visible:active==="Demo";onClicked:win.act("demo")}
     }
     Txt{width:parent.width;height:45;wrapMode:Text.Wrap;color:purple;text:snap.phase==="idle"?"Leave inputs steady and tap Learn.":snap.phase==="learn"?"Learning  ·  "+snap.elapsed+" s  ·  "+snap.eligible+" IDs ready. Tap Watch after 5–10 s.":"Watching "+snap.eligible+" IDs  ·  "+results.length+" bits changed. Toggle one input."}
     LabelSmall{text:"ID                 BYTE / BIT           START → NOW           FLIPS"}
     ListView{
      width:parent.width;height:monitor.height-150;clip:true;model:results
      ScrollBar.vertical:ScrollBar{}
      delegate:Rectangle{
       required property string modelData
       property var hit:snap.hits[modelData]||["",0,0,0,0]
       width:ListView.view.width;height:46;color:hit[0]===selected&&hit[1]===col&&hit[2]===bit?Qt.darker(theme.highlight,3.45):"#20202d"
       Row{anchors.verticalCenter:parent.verticalCenter
        Txt{width:100;text:hit[0];color:purple}
        Txt{width:124;text:"B"+hit[1]+"  /  "+hit[2]}
        Txt{width:135;text:hit[3]+"  →  "+(hit[3]^(hit[4]%2));color:hit[4]%2?"#ffdc79":"#79e2cd"}
        Txt{text:hit[4]}
       }
       TapHandler{onTapped:win.inspectByte(hit[0],hit[1],hit[2])}
      }
     }
    }
   }
   Rectangle{
    id:panel;width:Math.max(390,Math.min(parent.width-405,parent.width*theme.options.inspector/100));height:parent.height;color:"#212229";radius:10
    Row{x:10;y:5;spacing:6
     Txt{text:selected;font.pixelSize:14;color:purple;width:111;height:44;font.bold:true}
     Btn{text:"Set baseline";enabled:!!selected&&!frozen;onClicked:{api.baseline(selected);win.refreshView()}}
     Btn{text:"‹";width:44;enabled:page>0;onClicked:{col=(page-1)*8;win.refreshView()}}
     Btn{text:"›";width:44;enabled:snap.cells.length>(page+1)*64;onClicked:{col=(page+1)*8;win.refreshView()}}
    }
    Row{x:48;y:55;Repeater{model:8;LabelSmall{required property int index;text:7-index;width:(panel.width-56)/8;horizontalAlignment:Text.AlignHCenter}}}
    Grid{id:bitGrid;x:8;y:76;columns:9
     Repeater{model:72
      delegate:Rectangle{
       id:tile;required property int index
       property int b:page*8+Math.floor(index/9)
       property int pos:8-index%9
       property var info:pos===8?[]:(snap.cells[b*8+7-pos]||[])
       width:pos===8?40:(panel.width-56)/8;height:(panel.height-128)/8;color:"transparent"
       Rectangle{anchors.fill:parent;anchors.margins:2;radius:5
        color:!tile.info.length?"transparent":tile.info[0]?Qt.darker(theme.highlight,2.25):"#30313c"
        property bool picked:tile.pos<8&&win.picked_(tile.b,tile.pos)
        border.width:picked||tile.info[3]?3:1;border.color:picked?"white":tile.info[3]?"#ffdc79":tile.b===col&&tile.pos===bit?"white":"transparent"
        Rectangle{anchors.fill:parent;anchors.margins:3;radius:3;color:["transparent","#16735e","#a33759","#235dae"][tile.info[2]||0];opacity:tile.info[4]||0}
        Txt{anchors.centerIn:parent;font.pixelSize:15;text:tile.pos===8?"B"+tile.b:tile.info.length?tile.info[0]:"";color:tile.pos===8?purple:"white"}
       }
      }
     }
    }
    MouseArea{
     x:bitGrid.x;y:bitGrid.y;width:bitGrid.width;height:bitGrid.height
     preventStealing:true
     // The first column is the byte label, the other eight are bits 7 down to 0.
     function tileAt(mouse){
      let w=(panel.width-56)/8,h=(panel.height-128)/8
      let column=Math.floor((mouse.x-40)/w),row=Math.max(0,Math.min(7,Math.floor(mouse.y/h)))
      let byte_=page*8+row,bit_=7-Math.max(0,Math.min(7,column))
      return {byte:byte_,bit:bit_,valid:!!snap.cells[byte_*8+7-bit_],label:mouse.x<40}
     }
     onPressed:mouse=>{let t=tileAt(mouse);win.clearSelection();if(t.valid&&!t.label){win.dragFrom=t;win.dragTo=t}}
     onPositionChanged:mouse=>{let t=tileAt(mouse);if(win.dragFrom&&t.valid)win.dragTo=t}
     onReleased:{
      let t=win.dragFrom
      if(t&&!win.selection){win.clearSelection();win.inspectByte(selected,t.byte,t.bit)}
     }
    }
    Row{visible:!!win.selection;x:12;y:parent.height-48;spacing:8
     LabelSmall{height:40;text:win.selection?win.selection.length+" bits":""}
     Btn{height:40;text:"Create signal";accent:true;onClicked:win.createSignal()}
     Btn{height:40;text:win.intel?"Intel":"Motorola";visible:!!win.dragFrom&&!!win.dragTo&&win.dragFrom.byte!==win.dragTo.byte;onClicked:win.intel=!win.intel}
     Btn{height:40;width:44;text:"✕";onClicked:win.clearSelection()}
    }
    Row{visible:!win.selection;x:12;y:parent.height-43;spacing:14
     LabelSmall{text:"↑ Rise";color:"#56e4b8"}LabelSmall{text:"↓ Fall";color:"#ff859f"}LabelSmall{text:"Rapid";color:"#78b4ff"}LabelSmall{text:"≠ Baseline";color:"#ffdc79"}LabelSmall{text:"High";color:purple}
    }
   }
  }
  Txt{color:purple;text:"B"+col+"  ·  bit "+bit+"     /     "+(cell.length?cell[1]+" flips":"—")+"     /     "+(snap.baseline?"Baseline set":"Since connect")+"          " + plotMode+"    /    "+(snap.points.length?snap.points[snap.points.length-1]:"—")+"   ·   "+snap.points.length+" samples"}
  Canvas{id:graph;
     Connections{target:theme;function onChanged(){graph.requestPaint()}}
     width:parent.width;height:88;visible:theme.options.graph
   onVisibleChanged:requestPaint()
   onPaint:{let g=getContext("2d");g.fillStyle="#212229";g.fillRect(0,0,width,height);g.beginPath();g.strokeStyle=theme.highlight;g.lineWidth=2
    let lo=Math.min(...snap.points),hi=Math.max(...snap.points)
    if(!snap.points.length)return
    if(hi===lo){g.moveTo(0,height/2);g.lineTo(width,height/2)}
    else for(let i=0;i<snap.points.length;i++)g.lineTo(width*i/Math.max(1,snap.points.length-1),height-4-(snap.points[i]-lo)*(height-8)/(hi-lo))
    g.stroke()}
  }
  Txt{width:parent.width;elide:Text.ElideRight;text:snap.decoded||"Tap a bit for its flip count, or drag across bits to create a signal. Set baseline resets counts."}
 }
 Toolkit{id:tools;visible:desk.page===13;x:desk.side;y:60;width:viewport.width-x;height:viewport.height-y;host:win}
 SettingsPage{visible:desk.page===12;x:desk.side;y:60;width:viewport.width-x;height:viewport.height-y;host:win;navigation:desk.nav}
 DbcPage{id:database;visible:desk.page===9;x:desk.side;y:60;width:viewport.width-x;height:viewport.height-y;host:win}
 Workbench{id:work;visible:desk.page===8||desk.page===10;x:desk.side;y:60;width:viewport.width-x;height:viewport.height-y;page:desk.page;host:win;studio:studio}
 Loader {
  id: bench
  visible: desk.page === 11
  x: desk.side
  y: 60
  width: viewport.width - x
  height: viewport.height - y
  onVisibleChanged: if (visible && source.toString() === "")
   setSource(webAvailable ? "VehicleBench.qml" : "SimulatorPage.qml", {host: win})
 }
 Capture { id:studio;x:desk.side;y:60;width:viewport.width-x;height:viewport.height-y;visible:false;host:win }
}
}