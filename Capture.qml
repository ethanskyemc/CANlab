// CANlab 0.6.4 | Log details, trigger coach, recordings and vehicle pages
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
 property bool running:coach.running
 property color accent:"#bf9aff"
 MouseArea {anchors.fill:parent}
 component T: Text {color:"#edeafa";font.pixelSize:16;height:42;verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight}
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
 function stopRun(){coach.stopRun()}
 function openTab(n){if(tabs.currentIndex!==n)message="";tabs.currentIndex=n;if(n===0)details.refresh();if(n===2)reload()}
 function reload(){recordings.reload()}
 onLiveChanged:if(!live){attributes={};details.undo=null;details.refresh()}
 onVisibleChanged:if(visible){message="";if(tabs.currentIndex===2)reload()}
 Column{
  x:20;y:14;width:parent.width-40;spacing:10
  QtObject{id:tabs;property int currentIndex:0}
  Row{spacing:18
   T{text:["Log details","Trigger coach","Recordings","Vehicle"][tabs.currentIndex];font.pixelSize:25;font.bold:true}
   UiButton{visible:tabs.currentIndex===0||tabs.currentIndex===3;text:attributes.VIN?"Vehicle details · •••• "+attributes.VIN.value.slice(-4):"VIN decoder";onClicked:root.editVehicle()}
  }
  T{width:parent.width;height:26;color:live?"#ff91a9":"#8ddac5";text:host.active+"    /    "+(live?"REC   "+host.snap.total+" frames":"Standby")+"      "+message}
  Item{width:parent.width;height:root.height-134
   LogDetails{id:details;cap:root;anchors.fill:parent;visible:tabs.currentIndex===0}
   CoachPage{id:coach;cap:root;anchors.fill:parent;visible:tabs.currentIndex===1}
   RecordingsPage{id:recordings;cap:root;anchors.fill:parent;visible:tabs.currentIndex===2}
   VehiclePage{cap:root;anchors.fill:parent;visible:tabs.currentIndex===3}
  }
 }
}
