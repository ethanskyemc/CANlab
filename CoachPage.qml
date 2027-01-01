// CANlab 0.6.4 | Trigger coach: timed, manual and analog experiments
import QtQuick
import QtQuick.Controls
Item {
 id:page
 required property var cap
 property var cfg:cap.cfg
 property bool running:false
 property var steps:[]
 property int stage:-1
 property double deadline:0
 property real remaining:0
 property var step:steps[stage]||["READY",1,0]
 property int mode:0
 property int shape:0
 property bool guided:mode===0
 property bool analog:mode===2
 property bool downNow:false
 property int prep:2
 property int rest:3
 property int hold:5
 property bool named:!!titleInput.text.trim()
 property var plan:guided&&visible?lab.preview(pattern.text,prep,rest,hold):({})
 property bool ready:cap.live&&named&&!plan.error
 property color violet:theme.highlight
 property color muted:"#aaa9ba"
 property color cueColor:!running?"#77758a":step[0]==="RELEASE"?"#ff8799":step[0]==="HOLD"?"#72bbff":step[0].startsWith("READY")?"#ffcd74":step[2]===0?"#ccc9df":"#64efd0"
 onRemainingChanged:ring.requestPaint()
 onCueColorChanged:ring.requestPaint()

 function send(kind,obj){
  let err=lab.mark(kind,JSON.stringify(obj))
  if(err){running=false;downNow=false;lab.finish();cap.message=err}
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
  cap.message=lab.finish()||"Experiment saved • recording continues"
  stage=-1
 }
 function advance(){
  stage++
  if(stage>=steps.length){stopRun();return}
  remaining=step[1];deadline=Date.now()+remaining*1000
  send("cue",{label:step[0],value:step[2]})
  if(sound.checked)Qt.callLater(function(){lab.beep()})
 }
 function analogValue(){return shape<2?axis.value:dial.value}
 function startRun(){
  let res=lab.begin(titleInput.text.trim(),["Guided","Manual","Analog"][mode],pattern.text,prep,rest,hold)
  if(res.error){cap.message=res.error;return}
  steps=res.steps;running=true;cap.message="";stage=-1
  if(guided)advance()
  if(analog)send("input",{value:analogValue()});else pad.forceActiveFocus()
 }
 function released(control){
  if(!control.pressed&&spring.checked){control.value=0;send("input",{value:0})}
 }
 Timer{interval:25;repeat:true;running:page.running&&page.guided;onTriggered:{
  page.remaining=Math.max(0,(page.deadline-Date.now())/1000)
  if(!page.remaining)page.advance()
 }}

 component T: UiText {}
 component Caption: UiText {color:page.muted;font.pixelSize:12;height:18}
 component Stepper: Column {
  id:st;property string title;property int value;property int max:60
  signal picked(int n)
  spacing:4
  Caption{text:st.title+" (s)"}
  Row{spacing:4
   UiChip{text:"−";width:28;enabled:st.value>1;Accessible.name:"Decrease "+st.title;onClicked:st.picked(st.value-1)}
   T{width:36;height:32;horizontalAlignment:Text.AlignHCenter;font.bold:true;text:st.value}
   UiChip{text:"+";width:28;enabled:st.value<st.max;Accessible.name:"Increase "+st.title;onClicked:st.picked(st.value+1)}
  }
 }

 Rectangle{id:setup;width:372;height:parent.height;radius:10;color:"#212229";border.color:"#31323d"
  Column{x:16;y:14;width:parent.width-32;spacing:10;enabled:!page.running
   UiField{id:titleInput;width:parent.width;height:38;placeholderText:"Action name, e.g. Wiper switch"}
   Row{spacing:4
    Repeater{model:["Guided","Manual","Analog"]
     delegate:UiChip{required property string modelData;required property int index;width:110;text:modelData;checked:page.mode===index;onClicked:page.mode=index}}
   }
   Caption{width:parent.width;text:["Follow timed cues and mark each real press.","Mark presses whenever you make them.","Move a control to match the real one."][page.mode]}
   Column{visible:page.guided;width:parent.width;spacing:10
    Selector{id:preset;width:parent.width;height:36
     model:["Signature"].concat(Object.keys(page.cfg.presets).filter(k=>k!=="Signature"))
     onActivated:pattern.text=page.cfg.presets[currentText]}
    UiField{id:pattern;width:parent.width;text:"1 2 3 H 3 2 1 H";placeholderText:"1 2 3 H …"}
    Row{spacing:16
     Stepper{title:"Ready";value:page.prep;max:30;onPicked:n=>page.prep=n}
     Stepper{title:"Rest";value:page.rest;onPicked:n=>page.rest=n}
     Stepper{title:"Hold";value:page.hold;onPicked:n=>page.hold=n}
    }
    Row{spacing:10
     UiChip{id:sound;checkable:true;text:checked?"Audio cues on":"Audio cues off"}
     T{height:32;font.pixelSize:13;color:page.plan.error?"#ff8799":page.muted
      text:page.plan.error||(page.plan.count?page.plan.count+" steps  •  "+Math.floor(page.plan.seconds/60)+"m "+Math.round(page.plan.seconds%60)+"s":"")}
    }
   }
   Column{visible:page.analog;width:parent.width;spacing:10
    Flow{width:parent.width;spacing:4
     Repeater{model:["Continuous","Stepped","Steering ±540°","Rotary"]
      delegate:UiChip{required property string modelData;required property int index;text:modelData;checked:page.shape===index;onClicked:page.shape=index}}
    }
    UiChip{id:spring;checkable:true;text:checked?"Spring return on":"Spring return off"}
   }
  }
  Column{x:16;anchors.bottom:parent.bottom;anchors.bottomMargin:16;width:parent.width-32;spacing:8
   Row{spacing:8;visible:!page.running
    T{height:32;width:setup.width-32-(record.visible?record.width+8:0);color:page.cap.live?"#86ddbb":"#ffcd74"
     text:page.cap.live?"✓  Recording":"1.  Start a recording"}
    UiChip{id:record;visible:!page.cap.live;text:"●  Record";enabled:page.cap.host.active!=="Replay"
     onClicked:{page.cap.host.toggleRecord();page.cap.message=page.cap.host.note}}
   }
   T{visible:!page.running;height:22;color:page.named?"#86ddbb":"#ffcd74";text:page.named?"✓  Action named":"2.  Name the action"}
   UiButton{width:parent.width;height:44;primary:true;text:page.running?"End experiment":"Start experiment"
    enabled:page.running||page.ready;onClicked:page.running?page.stopRun():page.startRun()}
  }
 }

 Rectangle{x:setup.width+12;width:parent.width-x;height:parent.height;radius:10;color:"#212229";border.color:page.running?page.cueColor:"#31323d"
  Item{id:live;visible:page.guided;width:parent.width;height:parent.height-pad.height-28
   Canvas{id:ring;anchors.centerIn:parent;width:Math.max(0,Math.min(parent.height-24,parent.width-40,360));height:width
    onWidthChanged:requestPaint()
    Connections{target:theme;function onChanged(){ring.requestPaint()}}
    onPaint:{let g=getContext("2d");g.reset()
     for(let i=0;i<2;i++){g.beginPath();g.strokeStyle=i?page.cueColor:Qt.darker(theme.highlight,3.45);g.lineWidth=10
     g.arc(width/2,height/2,Math.max(0,width/2-10),-Math.PI/2,Math.PI*2*(i?(page.running?page.remaining/page.step[1]:0):1)-Math.PI/2);g.stroke()}}}
   Column{anchors.centerIn:parent;width:ring.width-48;spacing:4
    T{width:parent.width;horizontalAlignment:Text.AlignHCenter;font.pixelSize:Math.max(18,ring.width/11);font.bold:true;color:page.cueColor
     text:page.running?page.step[0]:"Standby"}
    T{width:parent.width;horizontalAlignment:Text.AlignHCenter;font.pixelSize:24;visible:page.running;text:page.remaining.toFixed(1)+" s"}
    Caption{width:parent.width;horizontalAlignment:Text.AlignHCenter;visible:page.running;text:"Next: "+(page.steps[page.stage+1]||["Finish"])[0]}
    Caption{width:parent.width;horizontalAlignment:Text.AlignHCenter;visible:page.running;text:"Step "+(page.stage+1)+" of "+page.steps.length}
   }
  }
  UiButton{id:pad;visible:!page.analog;enabled:page.running;x:14;width:parent.width-28
   height:page.guided?110:parent.height-28;anchors.bottom:parent.bottom;anchors.bottomMargin:14
   primary:page.downNow;text:page.downNow?"PRESSED":"Hold to mark   /   Space";focusPolicy:Qt.StrongFocus
   onPressed:page.press(true);onReleased:page.press(false);onCanceled:page.press(false)
   Keys.onSpacePressed:event=>{if(!event.isAutoRepeat)page.press(true);event.accepted=true}
   Keys.onReleased:event=>{if(event.key===Qt.Key_Space){if(!event.isAutoRepeat)page.press(false);event.accepted=true}}}
  Row{visible:page.analog;enabled:page.running;opacity:enabled?1:.45;anchors.centerIn:parent;spacing:36;height:Math.min(320,parent.height-60)
   Slider{id:axis;orientation:Qt.Vertical;height:parent.height;width:100;visible:page.shape<2;from:0;to:page.shape===1?8:100;stepSize:1
    onMoved:page.send("input",{value:value});onPressedChanged:page.released(axis)}
   Dial{id:dial;visible:page.shape>=2;height:parent.height;width:height;from:page.shape===2?-540:0;to:page.shape===2?540:100;stepSize:1
    onMoved:page.send("input",{value:value});onPressedChanged:page.released(dial)}
   T{anchors.verticalCenter:parent.verticalCenter;width:90;text:Math.round(page.shape<2?axis.value:dial.value);font.pixelSize:36;color:page.violet}
  }
 }
}
