// CANlab 0.5.1 | Start workspace and bus overview adapted from CanLab.fig
import QtQuick
import QtQuick.Controls
Rectangle {
 id:w
 required property var host
 required property var studio
 property int page:0
 property var feed:host.snap
 property var rates:[]
 property int rate:0
 property string vehicle:((studio.attributes.Vehicle||{}).value||"")
 property color violet:theme.highlight
 property color muted:"#aaa9ba"
 property int side:page===0||!theme.options.sidebar?0:164
 color:"#18191f"
 function go(n){
  if(studio.running)return
    if(page===n&&n>0)return
  page=n;studio.visible=n>=4&&n<=7
  if(studio.visible){host.refreshView();studio.openTab(n-4)}
  host.hunting=n===3
  if(n===9)host.openDatabase()
 }
 function resetRates(){rates=[];rate=0}
 Timer{interval:1000;running:true;repeat:true;onTriggered:{
  if(host.frozen)return
  let count=0;for(let id of feed.ids)count+=feed.stats[id][0]
  rate=count;rates=rates.concat(count).slice(-60);chart.requestPaint()
 }}
 component L: Text {color:"#f5f4fa";font.pixelSize:14;verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight}
 component Sub: L {color:w.muted;font.pixelSize:13}
 component Tag: L {color:w.violet;font.pixelSize:11;font.bold:true;font.letterSpacing:1.3}
 component Card: Rectangle {color:"#212229";radius:10;border.color:"#31323d"}
 component Action: Button {
  id:a;property bool primary:false;height:40;implicitWidth:txt.implicitWidth+34
  contentItem:L{id:txt;text:a.text;font.bold:true;color:a.primary?theme.ink:"#f3edff";horizontalAlignment:Text.AlignHCenter}
  background:Rectangle{radius:7;color:a.down?Qt.darker(theme.accent,1.45):a.primary?(a.hovered?Qt.lighter(theme.accent,1.12):theme.accent):(a.hovered?"#39384a":"#2a2b35");border.color:a.primary?color:"#434353"}
 }
 Rectangle{width:parent.width;height:60;color:"#1c1d24"
  Row{x:20;anchors.verticalCenter:parent.verticalCenter;spacing:11
   Rectangle{width:34;height:34;radius:8;color:violet;Glyph{anchors.centerIn:parent;ink:theme.ink;width:26}}
   Column{spacing:1;L{text:"CAN LAB";font.pixelSize:17;font.bold:true;font.letterSpacing:1}
    Tag{text:"BUS ANALYZER";font.pixelSize:9;color:muted}}
  }
  MouseArea{width:155;height:60;enabled:!studio.running;onClicked:go(0)}
  Sub{x:190;anchors.verticalCenter:parent.verticalCenter;text:page===0?"Workspace    /    Start screen":"Workspace    /    "+nav[page-1][0]}
  Row{anchors.right:parent.right;anchors.rightMargin:22;anchors.verticalCenter:parent.verticalCenter;spacing:12
   L{height:40;color:feed.rec?"#ff92ac":"#86ddbb";text:(feed.rec?"●   REC   ":"●   ")+host.active}
   Action{visible:feed.rec;text:"Mark";onClicked:host.note=lab.flag()}
   Action{text:"Settings";onClicked:go(12)}
   Action{visible:!theme.options.sidebar&&page>0;text:"Pages";onClicked:pages.open()}
   Action{visible:host.simulation.active;text:"■  Stop TX · "+host.simulation.channel;primary:true;onClicked:host.stopTx()}
   Action{enabled:page===0||host.active!=="Replay"&&host.active!=="Disconnected";text:page===0?"Bus overview   →":feed.rec?"Stop recording":"●   Record";primary:true;onClicked:{
    if(page===0)go(1);else{studio.stopRun();host.toggleRecord();studio.message=host.note;if(page===6)studio.reload()}
   }}
  }
 }
 property var nav:[["Overview","grid"],["Frame monitor","list"],["Find bits","target"],["Log details","file"],["Trigger coach","pulse"],["Recordings","folder"],["Vehicle","car"],["Projects","folder"],["DBC editor","file"],["GNSS","bars"],["Simulator","car"],["Settings","grid"],["Toolkit","target"]]
 Popup {
  id:pages
  x:w.width-width-18;y:60
  width:220;height:menuItems.implicitHeight+20
  padding:10;focus:true;modal:true
  background:Rectangle{radius:10;color:"#212229";border.color:theme.highlight}
  Column{id:menuItems;width:parent.width;spacing:4
   Repeater{model:theme.options.order
    UiChip{required property int modelData;width:parent.width;text:w.nav[modelData-1][0]
     checked:w.page===modelData;onClicked:{pages.close();w.go(modelData)}}
   }
  }
 }
 Rectangle{visible:side>0;y:60;width:side;height:parent.height-60;color:"#1d1e25"
  Column{x:10;y:24;spacing:5
   Tag{x:11;text:"WORKSPACE";height:22;color:muted}
   Repeater{model:theme.options.order
    delegate:Rectangle{required property int modelData
     property var entry:w.nav[modelData-1]
     width:144;height:36;radius:7;property bool chosen:page===modelData
     color:chosen?Qt.darker(theme.highlight,3.45):hit.containsMouse?"#282933":"transparent"
     Glyph{x:10;anchors.verticalCenter:parent.verticalCenter;width:18;kind:parent.entry[1];ink:chosen?violet:muted}
     L{x:37;height:36;text:parent.entry[0];font.pixelSize:13;color:chosen?violet:"#d4d5de";font.bold:chosen}
     MouseArea{id:hit;anchors.fill:parent;hoverEnabled:true;onClicked:go(parent.modelData)}
    }
   }
  }
  Column{x:18;anchors.bottom:parent.bottom;anchors.bottomMargin:20;spacing:12
   Sub{width:135;text:host.projectName+" · "+(vehicle||"No vehicle")}
   Action{text:"Start screen";enabled:!studio.running;onClicked:go(0)}
  }
 }
 Item{visible:page===0;y:60;width:Math.min(1100,parent.width-100);height:parent.height-60;anchors.horizontalCenter:parent.horizontalCenter
  property real gap:Math.min(28,Math.max(10,(height-480)/7))
  id:start
  Column{width:parent.width;spacing:start.gap;anchors.verticalCenter:parent.verticalCenter
   Column{spacing:6
    Tag{text:"CAN BUS WORKSPACE"}
    L{text:"Start a session";font.pixelSize:32;font.bold:true}
    Sub{text:"Choose a vehicle to get started, or open a workspace tool below."}
   }
   Card{width:parent.width;height:Math.min(210,Math.max(154,start.height*.27));color:Qt.darker(theme.highlight,3.45);border.color:Qt.darker(theme.highlight,2.25);clip:true
    Canvas{id:art;
     Connections{target:theme;function onChanged(){art.requestPaint()}}
width:parent.width*.41;height:parent.height;anchors.right:parent.right
     onPaint:{let g=getContext("2d");g.reset()
      for(let i=0;i<width;i+=13)for(let j=0;j<height;j+=13){g.fillStyle=Qt.darker(theme.highlight,3.45);g.fillRect(i,j,1,1)}
      for(let i=0;i<3;i++){let x=width*(.17+i*.32),y=height*(i===1?.28:.48)
       g.strokeStyle=Qt.darker(theme.accent,1.45);g.lineWidth=1.5;g.beginPath();g.moveTo(x,y+16);g.lineTo(x,height*.76);g.stroke()
       g.fillStyle=Qt.darker(theme.highlight,3.45);g.fillRect(x-21,y-15,42,31);g.strokeRect(x-21,y-15,42,31)
       g.fillStyle=theme.highlight;for(let k=0;k<4;k++)g.fillRect(x-12+k*7,y-3,3,7)
      }
      for(let j=0;j<2;j++){g.fillStyle=Qt.darker(theme.accent,1.45);g.fillRect(width*.06,height*.76+j*6,width*.87,1.5)}
     }}
    Column{x:24;anchors.verticalCenter:parent.verticalCenter;spacing:9
     Row{spacing:9;Glyph{kind:"car"}Tag{height:22;text:"VEHICLE PROFILE"}}
     L{text:vehicle||"Select a vehicle";font.pixelSize:22;font.bold:true;width:start.width*.5}
     Sub{text:host.note||"Choose an existing profile or add a new vehicle."}
     Row{spacing:10
      Selector{width:start.width*.31;height:40;model:["Choose a vehicle"].concat(Object.keys(studio.cfg.profiles));displayText:vehicle||"Choose a vehicle"
       onActivated:{if(!currentIndex)return;if(host.selectVehicle(currentText))go(1);else currentIndex=0}}
      Action{text:"+   Add vehicle";primary:true;onClicked:{if(host.selectVehicle("")){go(4);studio.editVehicle()}}}
     }
    }
   }
   Row{spacing:18;L{text:"Workspace tools";font.bold:true;font.pixelSize:19}Sub{height:24;text:"Open a tool without selecting a vehicle first."}}
   Flow{spacing:12;width:parent.width
    Repeater{model:[["Frame monitor","Inspect live frames, bytes and bits.","list",2],["Manage connections","WiCAN Pro, USB, SocketCAN or replay.","plug",2],["Trigger coach","Run a guided experiment.","pulse",5],["Log details","Set up a capture profile.","file",4],["All recordings","Browse your saved captures.","folder",6],["Simulator","Send synthetic CAN frames on a bench.","car",11]]
     delegate:Card{required property var modelData;required property int index
      width:(start.width-(index<2?12:24))/(index<2?2:3);height:Math.min(116,Math.max(82,start.height*.15));color:touch.containsMouse?Qt.darker(theme.highlight,3.45):"#212229";border.color:touch.containsMouse?violet:"#33343f"
      Glyph{x:17;y:11;kind:modelData[2];width:20}
      Glyph{anchors.right:parent.right;anchors.rightMargin:17;y:13;kind:"arrow";width:17;ink:muted}
      L{x:17;y:parent.height-48;text:modelData[0];font.bold:true;font.pixelSize:15}
      Sub{x:17;y:parent.height-25;text:modelData[1];width:parent.width-26}
      MouseArea{id:touch;anchors.fill:parent;hoverEnabled:true;onClicked:{go(modelData[3]);if(index===1)host.manager()}}
     }
    }
   }
  }
 }
 Column{visible:page===1;x:side+24;y:78;width:parent.width-x-24;spacing:14
  Row{width:parent.width;spacing:10
   Column{width:parent.width-pause.width-open.width-20;spacing:5
    L{text:"Bus overview";font.pixelSize:26;font.bold:true}
    Sub{width:parent.width;text:host.frozen?"Display paused   •   capture continues":feed.links||host.note||"Monitor bus activity, message traffic and recent frames."}
   }
   Action{id:pause;text:host.frozen?"Resume":"Pause display";onClicked:{host.frozen=!host.frozen;host.refreshView()}}
   Action{id:open;text:"Open frame monitor   →";primary:true;onClicked:go(2)}
  }
  Row{width:parent.width;spacing:12
   Repeater{model:["Frames received","Frames / second","Active IDs","IDs observed"]
    delegate:Card{required property string modelData;required property int index;width:(parent.width-36)/4;height:79
     Sub{x:16;y:12;text:modelData}
     L{x:16;y:34;font.bold:true;font.pixelSize:24;text:[feed.total,rate,feed.ids.filter(k=>feed.stats[k][0]>0).length,feed.ids.length][index]}
     Glyph{anchors.right:parent.right;anchors.rightMargin:15;y:15;kind:["list","pulse","bars","grid"][index];width:18}
    }
   }
  }
  Row{width:parent.width;spacing:14;height:Math.max(180,(w.height-304)*.49)
   Card{width:parent.width-264;height:parent.height
    L{x:18;y:15;text:"Frame traffic";font.bold:true;font.pixelSize:16}
    Sub{anchors.right:parent.right;anchors.rightMargin:18;y:16;text:"Last 60 s"}
    Canvas{id:chart;
     Connections{target:theme;function onChanged(){chart.requestPaint()}}
     x:15;y:48;width:parent.width-32;height:parent.height-82
     onVisibleChanged:if(visible)requestPaint()
     onPaint:{let g=getContext("2d");g.reset();let max=Math.max(10,Math.ceil(Math.max(0,...rates)/10)*10)
      g.font="11px sans-serif";g.fillStyle="#a5a3b7"
      for(let j=0;j<=4;j++){let y=8+(height-16)*j/4;g.fillText(Math.round(max*(1-j/4)).toString(),0,y+3);g.fillRect(45,y,width-45,.35)}
      let dx=(width-45)/59;g.beginPath()
      for(let j=0;j<60;j++){let v=rates[j-60+rates.length]||0;let y=height-8-v/max*(height-16);if(j===0)g.moveTo(45,y);else g.lineTo(45+dx*j,y)}
      g.strokeStyle=theme.highlight;g.lineWidth=2;g.stroke();g.lineTo(width,height-8);g.lineTo(45,height-8);g.closePath()
      let grad=g.createLinearGradient(0,0,0,height);grad.addColorStop(0,Qt.darker(theme.accent,1.45));grad.addColorStop(1,"#24232f");g.fillStyle=grad;g.fill()
     }}
    Sub{x:18;y:parent.height-27;text:"━   Received frames / s";color:violet}
   }
   Card{width:250;height:parent.height
    L{x:16;y:14;text:"Channel";font.bold:true;font.pixelSize:16}
    Tag{anchors.right:parent.right;anchors.rightMargin:14;y:17;text:host.frozen?"PAUSED":rate?"RX ACTIVE":"IDLE";color:rate?"#81d9b5":muted}
    Column{x:16;y:50;width:parent.width-32
     Repeater{model:["Interface","Source","Mode","Recording"]
      delegate:Item{required property int index;required property string modelData;width:218;height:(parent.parent.height-60)/4
       Sub{text:modelData}
       L{anchors.right:parent.right;text:[host.active,host.active==="Demo"?"Simulator":host.active,"Receive only",feed.rec?"Active":"Off"][index]}
      }}
    }
   }
  }
  Card{width:parent.width;height:w.height-y-parent.y-16
   L{x:18;y:14;text:"Recent CAN frames";font.pixelSize:16;font.bold:true}
   Tag{anchors.right:parent.right;anchors.rightMargin:18;y:17;text:"LATEST 5"}
   Column{x:18;y:44;width:parent.width-36
    Repeater{model:6
     delegate:Item{required property int index;property var entry:index===0?["TIME","CAN ID","FORMAT","DATA  (HEX)"]:((feed.recent||[])[index-1]||[])
      width:parent.width;height:(parent.parent.height-48)/6
      Rectangle{width:parent.width;height:1;color:"#32333e"}
      Row{anchors.fill:parent
       Repeater{model:4
        delegate:L{required property int index;property var row:parent.parent
         width:[145,125,125,parent.width-395][index];height:parent.height
         text:row.entry[index]||"";font.pixelSize:row.index?13:11;font.family:row.index?"monospace":w.fontName;color:!row.index?muted:index===1?violet:"#e2e1ed"}
       }}
      MouseArea{anchors.fill:parent;enabled:index>0&&entry.length>0;onClicked:{host.selected=entry[1];host.col=0;host.frozen=false;host.refreshView();go(2)}}
     }}
   }
  }
 }
 property string fontName:host.font.family
}
