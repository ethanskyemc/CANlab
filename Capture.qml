// CANlab 0.5.1 | Log setup, timed experiments and signal review
import QtQuick
import QtQuick.Controls
Rectangle {
 id: root
 required property var host
 color:"#18191f"
 property var cfg:lab?lab.setup():({fields:{},profiles:{},presets:{}})
 property var attributes:({})
 property string message:""
 property bool live:host.snap.rec
 property bool running:false
 property var steps:[]
 property int stage:-1
 property double deadline:0
 property real remaining:0
 property var step:steps[stage]||["READY",1,0]
 property bool guided:mode.currentIndex===0
 property bool analog:mode.currentIndex===2
 property bool downNow:false
 property var report:({runs:{},lines:[]})
 property var hits:[]
 property bool hideChurn:true
 property bool busy:false
 property string contextRun:""
 property string contextLog:""
 property color accent:"#bf9aff"
 MouseArea {anchors.fill:parent}
 component T: Text {color:"#edeafa";font.pixelSize:16;height:42;verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight}
 component B: Button {
  id:b;height:44;implicitWidth:Math.max(80,label.implicitWidth+28);opacity:enabled?1:.4
  contentItem:T{id:label;font.pixelSize:14;text:b.text;horizontalAlignment:Text.AlignHCenter}
  background:Rectangle{radius:8;border.color:b.checked?"#a77cd9":"#41414f";color:b.down?"#976ad4":b.checked?"#67469a":"#302b42"}
 }
 component C: Selector {height:44;width:170}
 component F: TextField {
  id:input;height:44;width:165;selectByMouse:true;leftPadding:12;font.pixelSize:14
  color:"#f2edf9";placeholderTextColor:"#aaa7b8"
  background:Rectangle{color:"#191a21";radius:7;border.color:input.activeFocus?"#c39afa":"#40404d"}
 }
 component RangeControl: Slider {
  id:sl
  background:Rectangle{x:sl.leftPadding;y:sl.topPadding+sl.availableHeight/2-2;width:sl.availableWidth;height:4;radius:2;color:"#474657"
   Rectangle{width:sl.visualPosition*parent.width;height:4;radius:2;color:"#c59fff"}}
  handle:Rectangle{x:sl.leftPadding+sl.visualPosition*(sl.availableWidth-width);y:sl.topPadding+(sl.availableHeight-height)/2;width:17;height:17;radius:9;color:"#cfafff";border.color:"#a681d7"}
 }
 function cycle(key){
  let v=(attributes[key]||{}).value
  put(key,v==="Open"?"Closed":v==="Closed"?"":"Open")
 }
 function editVehicle(){
  let result=lab.vehicle(JSON.stringify(attributes))
  if(result.Vehicle){attributes=result;message="Vehicle updated. Save profile in Log details to keep it.";details.refresh()}
 }
 function stageFields(){return lab.snapshot(JSON.stringify(attributes))}
 function put(key,v,source="Manual"){
  let copy=Object.assign({},attributes)
  if(v===""||v===undefined)delete copy[key]
  else copy[key]={value:v,source:source}
  attributes=copy
 }
 function send(kind,obj){
  let err=lab.mark(kind,JSON.stringify(obj))
  if(err){running=false;downNow=false;lab.finish();message=err}
 }
 function press(state){
  if(!running||downNow===state)return
  downNow=state
  send("input",{value:state?1:0})
 }
 function stopRun(){
  if(!running)return
  press(false)
  running=false
  message=lab.finish()||"Experiment saved • recording continues"
  stage=-1
 }
 function advance(){
  stage++
  if(stage>=steps.length){stopRun();return}
  remaining=step[1];deadline=Date.now()+remaining*1000
  send("cue",{label:step[0],value:step[2]})
  if(sound.checked)Qt.callLater(function(){lab.beep()})
  ring.requestPaint()
 }
 function startRun(){
  let res=lab.begin(titleInput.text.trim(),mode.currentText,pattern.text,prep.value,rest.value,hold.value)
  if(res.error){message=res.error;return}
  steps=res.steps;running=true;message="";stage=-1
  if(guided)advance()
  if(analog)send("input",{value:shape.currentIndex<2?axis.value:dial.value});else pad.forceActiveFocus()
 }
 function openTab(n){tabs.currentIndex=n;if(n===0)details.refresh();if(n===2)reload()}
 function reload(){
  logs.model=lab.logs()
  readLog()
 }
 function readLog(){
  report=logs.currentText?lab.review(logs.currentText):{runs:{},lines:[]}
  hits=[]
 }
 function searchLogs(cross){
  contextRun=cross?"":Object.keys(report.runs)[runs.currentIndex]||""
  contextLog=logs.currentText
  lab.analyze(contextLog,contextRun,source.currentIndex?"cue":"input",cross?attribute.currentText:"",vehicle.text,activity.currentIndex?activity.currentText:"",phase.currentText)
  hits=[];busy=true
 }
 Timer{interval:25;repeat:true;running:root.running&&root.guided;onTriggered:{
  remaining=Math.max(0,(deadline-Date.now())/1000);ring.requestPaint()
  if(!remaining)advance()
 }}
 Timer{interval:200;repeat:true;running:busy;onTriggered:{let result=lab.results();if(result.length){hits=result;busy=false}}}
 onLiveChanged:if(!live){attributes={};details.undo=null;details.refresh()}
 onVisibleChanged:if(visible){message="";if(tabs.currentIndex===2)reload()}
 Column{
  x:20;y:14;width:parent.width-40;spacing:10
  QtObject{id:tabs;property int currentIndex:0}
  Row{spacing:18
   T{text:["Log details","Trigger coach","Recordings","Vehicle"][tabs.currentIndex];font.pixelSize:25;font.bold:true}
   B{visible:tabs.currentIndex===0||tabs.currentIndex===3;text:attributes.VIN?"Vehicle details · •••• "+attributes.VIN.value.slice(-4):"VIN decoder";onClicked:root.editVehicle()}
  }
  T{width:parent.width;height:26;color:live?"#ff91a9":"#8ddac5";text:host.active+"    /    "+(live?"REC   "+host.snap.total+" frames":"Standby")+"      "+message}
  Item{width:parent.width;height:root.height-120
   LogDetails{id:details;cap:root;anchors.fill:parent;visible:tabs.currentIndex===0}
   Column{anchors.fill:parent;visible:tabs.currentIndex===1;spacing:8
    Row{spacing:8;enabled:!running
     F{id:titleInput;placeholderText:"Action name";width:205}
     C{id:mode;model:["Guided","Manual","Analog"]}
     C{id:preset;visible:guided;model:["Signature"].concat(Object.keys(cfg.presets).filter(k=>k!=="Signature"));onActivated:pattern.text=cfg.presets[currentText]}
     F{id:pattern;width:260;visible:guided;text:"1 2 3 H 3 2 1 H";placeholderText:"1 2 3 H …"}
     C{id:shape;visible:analog;model:["Continuous","Stepped","Steering ±540°","Rotary"]}
     CheckBox{id:spring;visible:analog;text:"Spring return";palette.windowText:"white"}
    }
    Row{spacing:8;enabled:!running;visible:guided
     T{text:"Ready (s)"} SpinBox{id:prep;from:1;to:30;value:2}
     T{text:"Rest"} SpinBox{id:rest;from:1;to:60;value:3}
     T{text:"Hold"} SpinBox{id:hold;from:1;to:60;value:5}
     CheckBox{id:sound;text:"Audio";palette.windowText:"white"}
    }
    Item{width:parent.width;height:parent.height-(guided?164:112)
     Item{visible:guided;width:parent.width*.55;height:parent.height
      Canvas{id:ring;anchors.centerIn:parent;width:Math.min(parent.height,parent.width);height:width
       onPaint:{let g=getContext("2d");g.clearRect(0,0,width,height)
        for(let i=0;i<2;i++){g.beginPath();g.strokeStyle=i?cue.color:"#302c42";g.lineWidth=10
        g.arc(width/2,height/2,width/2-10,-Math.PI/2,Math.PI*2*(i?remaining/step[1]:1)-Math.PI/2);g.stroke()}}}
      Column{anchors.centerIn:parent
       T{id:cue;text:step[0];font.pixelSize:Math.min(30,ring.width/10);font.bold:true;anchors.horizontalCenter:parent.horizontalCenter;color:text==="RELEASE"?"#ff8799":text==="HOLD"?"#72bbff":text.startsWith("READY")?"#ffcd74":step[2]===0?"#ccc9df":"#64efd0"}
       T{anchors.horizontalCenter:parent.horizontalCenter;text:running?remaining.toFixed(1)+" s":"Standby";font.pixelSize:24}
       T{anchors.horizontalCenter:parent.horizontalCenter;text:running?"Next   "+(steps[stage+1]||["Finish"])[0]:"";font.pixelSize:13}
      }
     }
     B{id:pad;visible:!analog;enabled:running;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter;width:guided?parent.width*.42:parent.width;height:parent.height*.75
      text:downNow?"PRESSED":"Hold to mark   /   Space";checked:downNow;focusPolicy:Qt.StrongFocus
      onPressed:root.press(true);onReleased:root.press(false);onCanceled:root.press(false)
      Keys.onSpacePressed:event=>{if(!event.isAutoRepeat)root.press(true);event.accepted=true}
      Keys.onReleased:event=>{if(event.key===Qt.Key_Space){if(!event.isAutoRepeat)root.press(false);event.accepted=true}}}
     Row{visible:analog;enabled:running;anchors.centerIn:parent;spacing:36;height:parent.height
      Slider{id:axis;orientation:Qt.Vertical;height:parent.height;width:100;visible:shape.currentIndex<2;from:0;to:shape.currentIndex===1?8:100;stepSize:1
       onMoved:send("input",{value:value})
       onPressedChanged:if(!pressed&&spring.checked){value=0;send("input",{value:0})}}
      Dial{id:dial;visible:shape.currentIndex>=2;height:parent.height;width:height;from:shape.currentIndex===2?-540:0;to:shape.currentIndex===2?540:100;stepSize:1
       onMoved:send("input",{value:value})
       onPressedChanged:if(!pressed&&spring.checked){value=0;send("input",{value:0})}}
      T{anchors.verticalCenter:parent.verticalCenter;text:Math.round(axis.visible?axis.value:dial.value);font.pixelSize:36;color:accent}
     }
    }
    Row{spacing:16
     B{text:running?"End experiment":"Start experiment";checked:true;enabled:live&&!!titleInput.text.trim();onClicked:if(running)stopRun();else startRun()}
     T{text:!live?"Start recording first":!titleInput.text.trim()?"Name the action":guided?"Follow the cues. Mark actual presses separately.":"Input changes are timestamped.";color:accent}
    }
   }
   Item{anchors.fill:parent;visible:tabs.currentIndex===3
    Rectangle{width:236;height:parent.height-36;anchors.centerIn:parent;radius:72;color:"#2b243d";border.color:accent
     Column{anchors.centerIn:parent;spacing:8
      B{anchors.horizontalCenter:parent.horizontalCenter;text:"Hood  "+((attributes.Hood||{}).value||"—");onClicked:cycle("Hood")}
      Dial{id:wheel;width:150;height:150;anchors.horizontalCenter:parent.horizontalCenter;from:-540;to:540;stepSize:1
       value:Number((attributes["Steering °"]||{}).value||0)
       onMoved:put("Steering °",Math.round(value))}
      T{anchors.horizontalCenter:parent.horizontalCenter;text:"Steering   "+((attributes["Steering °"]||{}).value??"—")+"°"}
      B{anchors.horizontalCenter:parent.horizontalCenter;text:"Rear  "+((attributes["Trunk / tailgate"]||{}).value||"—");onClicked:cycle("Trunk / tailgate")}
     }
    }
    Repeater{model:["FL","FR","RL","RR"]
     delegate:Column{required property string modelData;required property int index
      x:parent.width/2+(index%2?150:-415);y:parent.height*(index<2?.22:.74)-68;spacing:5
      property string tire:"Tire "+modelData+" psi"
      property string door:"Door "+modelData
      T{text:modelData+"   /   "+tire;color:accent}
      Row{spacing:8
       F{width:90;placeholderText:"psi";text:String((attributes[tire]||{}).value??"");onTextEdited:put(tire,text)}
       B{width:160;text:"Door   "+((attributes[door]||{}).value||"—");onClicked:cycle(door)}
      }
      Row{T{text:"Window";width:86}
       RangeControl{width:170;from:0;to:100;stepSize:1;property string key:"Window "+modelData+" %"
        value:Number((attributes[key]||{}).value||0);onMoved:put(key,value,"Estimated")}}
     }
    }
   }
   Column{anchors.fill:parent;visible:tabs.currentIndex===2;spacing:8
    Row{spacing:8;enabled:!busy
     C{id:logs;width:270;onActivated:readLog()}
     C{id:runs;width:260;model:Object.values(report.runs);onActivated:hits=[]}
     C{id:source;model:["Actual input","Coach cues"]}
     B{text:"Rank signals";enabled:runs.count>0;onClicked:searchLogs(false)}
     B{text:"Timeline";onClicked:readLog()}
    }
    Row{spacing:8;enabled:!busy
     C{id:attribute;model:Object.keys(cfg.fields).filter(k=>typeof cfg.fields[k]==="number"||k==="Cold start")}
     F{id:vehicle;placeholderText:"Vehicle or all"}
     C{id:activity;model:["All activity","Static","Drive","Hybrid"]}
     C{id:phase;width:102;model:["First","Last"]}
     B{text:"Compare logs";onClicked:searchLogs(true)}
     B{text:"Hide high churn";checked:hideChurn;onClicked:hideChurn=!hideChurn}
    }
    T{font.pixelSize:14;text:!logs.count?"No completed captures yet. Stop a recording to review it here.":busy?"Analyzing…":hits.length?"Candidates   /   signed correlation   •   approximate delay   •   select a row to review":"Capture timeline   /   local time";color:accent}
    ListView{id:history;width:parent.width;height:parent.height-160;clip:true;spacing:4;model:hits.length?(hideChurn?hits.filter(h=>!h.includes("high churn")):hits):report.lines
     ScrollBar.vertical:ScrollBar{}
     delegate:Rectangle{required property string modelData;width:history.width-14;height:Math.max(48,desc.implicitHeight+18);color:"#211f30";radius:6
      T{id:desc;x:12;anchors.verticalCenter:parent.verticalCenter;width:parent.width-(actions.visible?340:24);height:implicitHeight;wrapMode:Text.Wrap;text:modelData;elide:Text.ElideNone}
      Row{id:actions;anchors.right:parent.right;visible:hits.length>0&&modelData.includes("n=");spacing:6
       B{text:"DBC";onClicked:host.draft(modelData)}
       B{visible:!!contextRun;text:"Confirm";onClicked:message=lab.verify(contextLog,contextRun,modelData,"Confirmed")}
       B{visible:!!contextRun;text:"Reject";onClicked:message=lab.verify(contextLog,contextRun,modelData,"Rejected")}
      }
     }
    }
   }
  }
 }
}
