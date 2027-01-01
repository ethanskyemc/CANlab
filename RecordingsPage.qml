// CANlab 0.6.4 | Recordings: timeline, signal ranking and cross-log comparison
import QtQuick
import QtQuick.Controls
Item {
 id:page
 required property var cap
 property var cfg:cap.cfg
 property var logs:[]
 property string selected:""
 property var report:({runs:{},lines:[],events:[]})
 property int view:0
 property var hits:[]
 property int hitsView:0
 property int run:0
 property int source:0
 property int phase:0
 property bool hideChurn:true
 property bool busy:false
 property string contextRun:""
 property string contextLog:""
 property var decided:({})
 property var runNames:Object.values(report.runs)
 property var shown:view&&hitsView===view?(hideChurn?hits.filter(h=>!h.includes("high churn")):hits):[]
 property color violet:theme.highlight
 property color muted:"#aaa9ba"

 function reload(){
  logs=lab.logs()
  select(logs.indexOf(selected)>=0?selected:logs[0]||"")
 }
 function select(name){
  selected=name;run=0;hits=[];decided={}
  report=name?lab.review(name):{runs:{},lines:[],events:[]}
 }
 // Capture names look like Source-YYYYMMDD-HHMMSS-micro. Imported names are shown as they are.
 function parts(name){
  let m=name.match(/^(.*)-(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)-\d+$/)
  if(!m)return [name,"Imported"]
  return [Qt.formatDateTime(new Date(+m[2],m[3]-1,+m[4],+m[5],+m[6],+m[7]),"MMM d, yyyy  •  HH:mm:ss"),m[1]]
 }
 function search(cross){
  contextRun=cross?"":Object.keys(report.runs)[run]||""
  contextLog=selected;hitsView=view;hits=[];decided={};busy=true
  lab.analyze(contextLog,contextRun,source?"cue":"input",cross?attribute.currentText:"",vehicle.text,activity.currentIndex?activity.currentText:"",phase?"Last":"First")
 }
 function decide(hit,status){
  cap.message=lab.verify(contextLog,contextRun,hit,status)
  if(cap.message==="Review saved"){let copy=Object.assign({},decided);copy[hit]=status;decided=copy}
 }
 Timer{interval:200;repeat:true;running:page.busy;onTriggered:{let result=lab.results();if(result.length){page.hits=result;page.busy=false}}}

 component T: UiText {}
 component Caption: UiText {color:page.muted;font.pixelSize:12;height:18}

 Rectangle{id:side;width:270;height:parent.height;radius:10;color:"#212229";border.color:"#31323d"
  T{x:14;y:12;height:24;font.bold:true;text:"Captures"}
  Caption{anchors.right:parent.right;anchors.rightMargin:14;y:15;text:page.logs.length}
  ListView{x:8;y:46;width:parent.width-16;height:parent.height-54;clip:true;spacing:4;model:page.logs;enabled:!page.busy
   ScrollBar.vertical:ScrollBar{}
   delegate:Rectangle{
    id:entry;required property string modelData
    property var info:page.parts(modelData)
    property bool chosen:page.selected===modelData
    width:ListView.view.width;height:52;radius:7;activeFocusOnTab:true
    color:chosen?Qt.darker(theme.highlight,3.45):touch.containsMouse?"#282933":"transparent";border.color:activeFocus?page.violet:"transparent"
    Keys.onSpacePressed:page.select(modelData)
    Keys.onReturnPressed:page.select(modelData)
    Accessible.role:Accessible.ListItem;Accessible.name:modelData
    T{x:10;y:7;width:parent.width-20;height:20;text:entry.info[0];font.bold:entry.chosen;color:entry.chosen?page.violet:"#edeafa";font.pixelSize:13}
    Caption{x:10;y:28;width:parent.width-20;text:entry.info[1]}
    MouseArea{id:touch;anchors.fill:parent;hoverEnabled:true;onClicked:page.select(entry.modelData)}
   }
  }
 }

 Rectangle{id:detail;x:side.width+12;width:parent.width-x;height:parent.height;radius:10;color:"#212229";border.color:"#31323d"
  T{visible:!page.logs.length;anchors.centerIn:parent;color:page.muted;text:"Import a recording or stop a capture to review it here."}
  T{visible:page.view===0&&!!page.logs.length&&!page.report.events.length;anchors.centerIn:parent;color:page.muted;text:"Use Replay to inspect the imported frames."}
  Column{id:head;visible:!!page.logs.length;x:14;y:12;width:parent.width-28;spacing:10
   Row{spacing:4
    UiButton{text:"Replay";height:32;primary:true;enabled:!page.cap.live&&!page.busy;onClicked:page.cap.host.playRecording(page.selected)}
    Repeater{model:["Timeline","Find signals","Compare logs"]
     delegate:UiChip{required property string modelData;required property int index;text:modelData;checked:page.view===index;onClicked:page.view=index}}
   }
   Row{visible:page.view===1;spacing:8;enabled:!page.busy
    Selector{width:300;height:36;model:page.runNames;currentIndex:page.run;enabled:page.runNames.length>0
     displayText:page.runNames[page.run]||"No experiments in this capture"
     onActivated:{page.run=currentIndex;page.hits=[]}}
    Row{spacing:4;anchors.verticalCenter:parent.verticalCenter
     Repeater{model:["Actual input","Coach cues"]
      delegate:UiChip{required property string modelData;required property int index;text:modelData;checked:page.source===index;onClicked:page.source=index}}
    }
    UiButton{height:36;primary:true;text:"Rank signals";enabled:page.runNames.length>0;onClicked:page.search(false)}
   }
   Column{visible:page.view===2;spacing:8;enabled:!page.busy
    Caption{text:"Compares every capture that records the chosen value. Needs at least 3 with different readings."}
    Row{spacing:8
     Selector{id:attribute;width:170;height:36;model:(page.cfg.order||[]).filter(k=>typeof page.cfg.fields[k]==="number"||k==="Cold start")}
     UiField{id:vehicle;width:150;height:36;placeholderText:"Any vehicle"}
     Selector{id:activity;width:140;height:36;model:["All activity","Static","Drive","Hybrid"]}
     Row{spacing:4;anchors.verticalCenter:parent.verticalCenter
      Repeater{model:["First","Last"]
       delegate:UiChip{required property string modelData;required property int index;text:modelData;checked:page.phase===index;onClicked:page.phase=index}}
     }
     UiButton{height:36;primary:true;text:"Compare";onClicked:page.search(true)}
    }
   }
  }
  // Timeline
  ListView{visible:page.view===0&&!!page.logs.length;x:14;y:head.y+head.height+10;width:parent.width-22;height:parent.height-y-10;clip:true
   model:page.report.events
   ScrollBar.vertical:ScrollBar{}
   delegate:Item{
    required property var modelData
    width:ListView.view.width-14;height:Math.max(38,note.implicitHeight+18)
    Rectangle{width:parent.width;height:1;anchors.bottom:parent.bottom;color:"#2e2f3a"}
    T{width:96;height:parent.height;text:modelData.time;font.family:"monospace";font.pixelSize:12;color:page.muted}
    T{x:104;width:88;height:parent.height;text:modelData.kind;font.bold:true;font.pixelSize:13
     color:modelData.kind==="Experiment"?page.violet:modelData.kind==="Input"?"#64efd0":modelData.kind==="Cue"?"#ffcd74":"#d4d5de"}
    T{id:note;x:196;width:parent.width-x;anchors.verticalCenter:parent.verticalCenter;text:modelData.text;wrapMode:Text.Wrap;elide:Text.ElideNone;font.pixelSize:13}
   }
  }
  // Ranked candidates from either search
  Item{visible:page.view>0&&!!page.logs.length;x:14;y:head.y+head.height+10;width:parent.width-28;height:parent.height-y-10
   T{height:30;color:page.muted
    text:page.busy?"Analyzing…":page.hitsView!==page.view||!page.hits.length?"Results appear here.":!page.shown.length?"Only high-churn candidates. Show them to review.":page.shown[0].includes("n=")?"Signed correlation and approximate delay":""}
   UiChip{anchors.right:parent.right;text:page.hideChurn?"High churn hidden":"High churn shown";checked:!page.hideChurn;onClicked:page.hideChurn=!page.hideChurn}
   ListView{id:results;y:38;width:parent.width;height:parent.height-y;clip:true;spacing:4;model:page.shown
    ScrollBar.vertical:ScrollBar{}
    delegate:Rectangle{
     id:hit;required property string modelData
     property var cell:modelData.split(/\s{3,}/)
     property bool candidate:modelData.includes("n=")
     property real score:candidate?Math.abs(parseFloat(cell[2])):0
     width:ListView.view.width-12;height:candidate?62:Math.max(48,message.implicitHeight+18);radius:7;color:"#282933"
     T{id:message;visible:!hit.candidate;x:12;width:parent.width-24;anchors.verticalCenter:parent.verticalCenter;text:hit.modelData;wrapMode:Text.Wrap;elide:Text.ElideNone}
     Item{visible:hit.candidate;anchors.fill:parent
      T{x:12;y:9;height:22;font.family:"monospace";font.bold:true;color:page.violet;text:hit.cell[0]||""}
      T{x:100;y:9;height:22;font.bold:true;text:hit.cell[1]||""}
      T{x:12;y:34;height:18;font.pixelSize:12;color:page.muted;width:parent.width-actions.width-24
       text:(hit.cell[3]||"")+"  •  "+String(hit.cell[4]||"").replace("n=","")+" samples"+(hit.modelData.includes("high churn")?"  •  high churn":"")}
      T{x:220;y:9;width:64;height:22;horizontalAlignment:Text.AlignRight;text:hit.cell[2]||""}
      Rectangle{x:294;y:18;width:Math.max(0,parent.width-x-actions.width-24);height:5;radius:3;color:"#41404f"
       Rectangle{width:parent.width*Math.min(1,hit.score/100);height:5;radius:3;color:page.violet}}
      Row{id:actions;anchors.right:parent.right;anchors.rightMargin:10;anchors.verticalCenter:parent.verticalCenter;spacing:6
       UiChip{text:"DBC";onClicked:page.cap.host.draft(hit.modelData)}
       UiChip{visible:!!page.contextRun;text:"Confirm";checked:page.decided[hit.modelData]==="Confirmed";onClicked:page.decide(hit.modelData,"Confirmed")}
       UiChip{visible:!!page.contextRun;text:"Reject";checked:page.decided[hit.modelData]==="Rejected";onClicked:page.decide(hit.modelData,"Rejected")}
      }
     }
    }
   }
  }
 }
}
