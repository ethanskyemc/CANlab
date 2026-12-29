// CANlab 0.6.0 | Project library, DBC drafting and GPS speed correlation
import QtQuick
import QtQuick.Controls
Rectangle {
 id:w
 required property int page
 required property var host
 required property var studio
 color:"#18191f"
 property var inventory:({projects:[],logs:[],tracks:[],current:"Default"})
 property var points:[]
 property var hits:[]
 property string status:""
 property bool error:false
 property bool working:false
 property string savedText:""
 property bool dirty:editor.text!==savedText
 property color accent:"#c79eff"
 component L:Text{color:"#ecebf6";font.pixelSize:15;verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight}
 component Hint:L{color:"#aaa8bf";font.pixelSize:13}
 component Tile:Rectangle{radius:10;color:"#22232c";border.color:"#363641"}
 component F:TextField{height:40;width:140;selectByMouse:true;color:"white";leftPadding:10;placeholderTextColor:"#9c9aae";background:Rectangle{radius:6;color:"#191a21";border.color:parent.activeFocus?"#bb93fa":"#454653"}}
 component B:Button{
  id:b;property bool primary:false;height:40;implicitWidth:label.implicitWidth+26;opacity:enabled?1:.4
  contentItem:L{id:label;text:b.text;color:b.primary?"#201532":"#f3f1fa";font.bold:true;font.pixelSize:14;horizontalAlignment:Text.AlignHCenter}
  background:Rectangle{radius:7;color:b.down?"#75589a":b.primary?w.accent:b.hovered?"#464054":"#343541"}
 }
 function refresh(){let next=projects.state();if(JSON.stringify(next)!==JSON.stringify(inventory))inventory=next}
 function call(action,value){
  let r=projects.execute(action,JSON.stringify(value))
  error=!!r.error
  if(r.error||r.status)status=r.error||r.status
  if(r.error)return r
  if(r.text!==undefined){
   editor.text=r.text
   if(action==="switch"||action==="read")savedText=editor.text
  }
  if(action==="save")savedText=editor.text
  if(action==="switch"){
   studio.attributes={};points=[];hits=[];studio.reload();host.note=""
  }
  if(action==="switch"||action==="import"||action==="example")refresh()
  if(r.points){points=r.points;hits=[];route.requestPaint()}
  if(r.hits)hits=r.hits
  if(r.running!==undefined)working=r.running
  return r
 }
 function fill(hit){
  let f=call("candidate",hit)
  if(f.error)return
  frame.text=f.ident;start.text=String(f.start);length.text=String(f.length)
  endian.currentIndex=f.big?1:0;sign.checked=f.signed
  signalName.text="";scaleValue.text="1";offset.text="0";unit.text=""
  status="Candidate   •   "+hit+"   •   Check DLC and scaling."
 }
 Component.onCompleted:{refresh();call("read","")}
 onPageChanged:if(page>=8&&projects){
  refresh()
  if(!working){error=false;status=page===8?"Recordings, GNSS tracks and DBC files are stored by project.":page===9?"Draft changes here. Save to use the database in the monitor.":"Choose a track and CAN recording from the same drive."}
  if(page===10)route.requestPaint()
 }
 Timer{repeat:true;running:w.working;interval:250;onTriggered:{let r=w.call("results","");if(r.error)w.working=false}}
 Column{
  x:24;y:16;width:parent.width-48;spacing:12
  Row{width:parent.width
   L{width:parent.width-300;font.pixelSize:26;font.bold:true;text:page===8?"Projects":page===9?"DBC editor":"GNSS review"}
   L{width:300;height:34;color:accent;horizontalAlignment:Text.AlignRight;text:inventory.current+(dirty?"    •   Unsaved DBC":"")}
  }
  L{width:parent.width;height:26;text:w.status;color:w.error?"#ff9ca9":"#88dfc5"}
  Item{width:parent.width;height:w.height-120
   Column{anchors.fill:parent;spacing:14;visible:page===8
    Tile{width:parent.width;height:154
     Column{x:18;y:16;spacing:12
      L{font.bold:true;text:"Capture workspace"}
      Row{spacing:10
       Selector{id:project;width:220;model:inventory.projects;currentIndex:Math.max(0,model.indexOf(inventory.current))}
       B{text:"Open";enabled:!dirty&&!working;onClicked:w.call("switch",project.currentText)}
       B{text:"Add demo pair";onClicked:w.call("example","")}
       F{id:projectName;width:185;placeholderText:"New project name"}
       B{text:"Create and open";primary:true;enabled:!dirty&&!working&&!!projectName.text.trim()&&!inventory.projects.includes(projectName.text.trim());onClicked:w.call("switch",projectName.text.trim())}
      }
      Hint{text:dirty?"Save or discard DBC changes before switching.":inventory.folder||""}
     }
    }
    Row{width:parent.width;spacing:14
     Repeater{model:[["Recordings","log",inventory.logs],["GNSS tracks","track",inventory.tracks]]
      delegate:Tile{required property var modelData;width:(parent.width-14)/2;height:w.height-300
       L{x:18;y:20;font.bold:true;text:modelData[0]+"   /   "+modelData[2].length}
       B{anchors.right:parent.right;anchors.rightMargin:14;y:10;text:"Import";onClicked:w.call("import",modelData[1])}
       Hint{x:18;y:75;visible:!modelData[2].length;text:modelData[1]==="log"?"Import a candump .log or start recording.":"Import a timestamped GPX or CSV file."}
       ListView{x:16;y:62;width:parent.width-32;height:parent.height-78;clip:true;model:modelData[2];ScrollBar.vertical:ScrollBar{}
        delegate:L{required property string modelData;width:ListView.view.width-16;height:38;text:modelData}
       }
      }
     }
    }
   }
   Column{anchors.fill:parent;visible:page===9;spacing:10
    Row{spacing:10
     B{text:"Import DBC";enabled:!dirty;onClicked:w.call("import","dbc")}
     B{text:dirty?"Discard draft":"Reload";onClicked:w.call("read","")}
     B{text:"Validate";onClicked:w.call("validate",editor.text)}
     B{text:"Save and activate";primary:true;enabled:dirty&&!!editor.text.trim();onClicked:w.call("save",editor.text)}
     Hint{height:40;text:"Saves a backup of the previous project DBC."}
    }
    Row{width:parent.width;spacing:14
     Tile{width:parent.width-356;height:w.height-180
      ScrollView{anchors.fill:parent;anchors.margins:12;clip:true
       TextArea{id:editor;selectByMouse:true;wrapMode:TextEdit.NoWrap;font.family:"monospace";font.pixelSize:14;color:"#e6e1f9";placeholderText:"Import a DBC or add your first signal.";background:null}
      }
     }
     Tile{width:342;height:w.height-180
      Column{x:16;y:16;spacing:9
       L{font.bold:true;text:"Signal definition"}
       Hint{text:"CAN ID (hex)                         New frame bytes"}
       Row{spacing:10
        F{id:frame;width:150;placeholderText:"123"}
        F{id:dlc;width:145;text:"8"}
       }
       F{id:signalName;width:305;placeholderText:"Signal name"}
       Hint{text:"Start bit                                  Length (bits)"}
       Row{spacing:10;F{id:start;width:150;text:"0"}F{id:length;width:145;text:"8"}}
       Row{spacing:6;Selector{id:endian;width:180;model:["Little endian","Big endian"]}CheckBox{id:sign;text:"Signed";palette.windowText:"white"}}
       Hint{text:"Scale                      Offset                     Unit"}
       Row{spacing:8;F{id:scaleValue;width:96;text:"1"}F{id:offset;width:96;text:"0"}F{id:unit;width:96;placeholderText:"km/h"}}
       B{text:"Add to draft";primary:true;onClicked:w.call("add",{text:editor.text,ident:frame.text,dlc:dlc.text,name:signalName.text,start:start.text,length:length.text,big:endian.currentIndex===1,signed:sign.checked,scale:scaleValue.text,offset:offset.text,unit:unit.text})}
       Hint{text:"Use 8 hex digits for extended IDs."}
      }
     }
    }
   }
   Column{anchors.fill:parent;visible:page===10;spacing:10
    Row{spacing:10;enabled:!working
     Selector{id:track;width:300;model:inventory.tracks;onCurrentTextChanged:{points=[];hits=[];route.requestPaint()}}
     B{text:"Load track";enabled:track.count>0;onClicked:w.call("track",track.currentText)}
     B{text:"Import GPX / CSV";onClicked:w.call("import","track")}
     Hint{height:40;text:"CSV   •   timestamp, lat, lon, speed_kmh"}
    }
    Row{spacing:14;width:parent.width
     Tile{width:parent.width*.42;height:w.height-174
      L{x:16;y:14;text:"Track   /   north up";font.bold:true}
      Canvas{id:route;x:12;y:46;width:parent.width-24;height:parent.height-110
       onPaint:{
        let ctx=getContext("2d");ctx.reset()
        if(!points.length)return
        let xs=points.map(p=>p[2]*Math.cos(points[0][1]*Math.PI/180)),ys=points.map(p=>p[1])
        let x0=Math.min(...xs),y0=Math.max(...ys),dx=Math.max(...xs)-x0,dy=y0-Math.min(...ys)
        let k=Math.min((width-32)/Math.max(dx,1e-8),(height-32)/Math.max(dy,1e-8))
        ctx.lineWidth=3;ctx.lineJoin="round";ctx.strokeStyle="#bf9bff";ctx.beginPath()
        for(let i=0;i<points.length;i++){
         let x=(xs[i]-x0)*k+(width-dx*k)/2,y=(y0-ys[i])*k+(height-dy*k)/2
         if(!i)ctx.moveTo(x,y);else ctx.lineTo(x,y)
        }
        ctx.stroke()
        let j=Math.min(points.length-1,Math.round(pos.value*(points.length-1)))
        ctx.beginPath();ctx.fillStyle="#72e6c7";ctx.arc((xs[j]-x0)*k+(width-dx*k)/2,(y0-ys[j])*k+(height-dy*k)/2,6,0,Math.PI*2);ctx.fill()
       }
      }
      Hint{anchors.centerIn:parent;visible:!points.length;text:"Load a track to see the route."}
      Slider{id:pos;width:parent.width-30;x:15;y:parent.height-62;onValueChanged:route.requestPaint()}
      L{x:16;y:parent.height-30;font.pixelSize:13;property var fix:points[Math.round(pos.value*(points.length-1))];text:fix?new Date(fix[0]*1000).toLocaleString()+"    •    "+(fix[3]*.621371).toFixed(1)+" mph":""}
     }
     Column{width:parent.width*.58-14;spacing:12
      L{text:"Find CAN signals that follow GNSS speed";font.bold:true}
      Selector{id:log;width:parent.width;model:inventory.logs;enabled:!working;onActivated:hits=[]}
      Row{spacing:10;enabled:!working
       Hint{text:"GNSS offset (s)";height:40}
       F{id:shift;width:88;text:"0"}
       B{text:"Rank signals";primary:true;enabled:!!points.length&&!!log.count;onClicked:{hits=[];w.call("match",{log:log.currentText,offset:shift.text})}}
      }
      Hint{text:"Select a candidate to draft a DBC signal. Verify scale and offset."}
      ListView{width:parent.width;height:w.height-340;clip:true;model:hits;spacing:5;ScrollBar.vertical:ScrollBar{}
       delegate:Tile{required property string modelData;width:ListView.view.width-12;height:42
        L{x:10;width:parent.width-20;height:42;text:modelData;font.pixelSize:14}
        TapHandler{onTapped:host.draft(modelData)}
       }
      }
     }
    }
   }
  }
 }
}
