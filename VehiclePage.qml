// CANlab 0.6.4 | Vehicle: wheel positions around a top-down car
import QtQuick
import QtQuick.Controls
Item {
 id:page
 required property var cap
 property var corners:["FL","FR","RL","RR"]
 property var keys:["Hood","Trunk / tailgate","Steering °"].concat(...corners.map(c=>["Tire "+c+" psi","Door "+c,"Window "+c+" %"]))
 property int filled:keys.filter(k=>cap.attributes[k]!==undefined).length
 property color violet:theme.highlight
 property color muted:"#aaa9ba"
 property real side:Math.min(350,(width-270)/2)
 function value(k){return (cap.attributes[k]||{}).value}

 component T: UiText {}
 // Click the selected state again to return it to unknown.
 component OpenState: Row {
  id:pair;property string key;spacing:4
  Repeater{model:["Closed","Open"]
   delegate:UiChip{required property string modelData;text:modelData;width:66;checked:page.value(pair.key)===modelData
    Accessible.name:pair.key+" "+modelData
    onClicked:page.cap.put(pair.key,page.value(pair.key)===modelData?"":modelData)}}
 }

 Row{id:toolbar;width:parent.width;spacing:8
  UiButton{text:"Save profile";onClicked:{page.cap.saveProfile()}}
  UiButton{text:"DBC A";onClicked:page.cap.host.editChannel("A")}
  UiButton{text:"DBC B";onClicked:page.cap.host.editChannel("B")}
  UiButton{text:"Connections";enabled:!page.cap.live;onClicked:page.cap.host.manager()}
  T{height:38;leftPadding:6;color:page.muted;text:page.filled+" of "+page.keys.length+" set   •   blank means unknown"}
 }

 Item{id:stage;y:50;width:parent.width;height:parent.height-y
  Repeater{model:page.corners
   delegate:Rectangle{
    id:card;required property string modelData;required property int index
    property string tire:"Tire "+modelData+" psi"
    property string window_:"Window "+modelData+" %"
    x:index%2?stage.width-width:0;y:index<2?0:stage.height-height
    width:page.side;height:Math.min(210,(stage.height-12)/2);radius:10;color:"#212229";border.color:"#31323d"
    Column{x:16;anchors.verticalCenter:parent.verticalCenter;width:parent.width-32;spacing:10
     T{text:["Front left","Front right","Rear left","Rear right"][card.index];font.bold:true;font.pixelSize:16;color:page.violet}
     Row{spacing:8
      T{width:64;height:34;text:"Tire"}
      UiField{width:90;placeholderText:"—";Accessible.name:card.tire;text:String(page.value(card.tire)??"")
       validator:RegularExpressionValidator{regularExpression:/\d*\.?\d*/}
       onTextEdited:page.cap.put(card.tire,text)}
      T{height:34;text:"psi";color:page.muted}
     }
     Row{spacing:8
      T{width:64;height:32;text:"Door"}
      OpenState{key:"Door "+card.modelData}
     }
     Row{spacing:8
      T{width:64;height:32;text:"Window"}
      UiGauge{width:card.width-32-64-60;from:0;to:100;stepSize:1;Accessible.name:card.window_
       value:Number(page.value(card.window_)||0);onMoved:page.cap.put(card.window_,value,"Estimated")}
      T{width:42;height:32;color:page.muted;font.pixelSize:12;text:page.value(card.window_)===undefined?"—":Math.round(page.value(card.window_))+"%"}
     }
    }
   }
  }
  // Top-down car between the four wheel cards, nose up.
  Item{id:car;anchors.horizontalCenter:parent.horizontalCenter;width:Math.min(250,stage.width-2*page.side-24);height:stage.height
   Canvas{id:bodyCanvas;
     Connections{target:theme;function onChanged(){bodyCanvas.requestPaint()}}
anchors.fill:parent
    onWidthChanged:requestPaint()
    onHeightChanged:requestPaint()
    onPaint:{
     let g=getContext("2d");g.reset()
     let w=width,h=height,c=w/2
     function X(u){return c+u*(c-18)}
     function Y(v){return 1+v*(h-2)}
     function shape(fill,stroke){g.fillStyle=fill;g.fill();g.strokeStyle=stroke;g.lineWidth=1.5;g.stroke()}
     // Tires sit under the body and peek out at each corner.
     for(let v of [.14,.69])for(let x of [X(-1)-9,X(1)-11]){g.beginPath();g.roundedRect(x,Y(v),20,h*.17,8,8);shape("#0f1015","#55536c")}
     for(let d of [-1,1]){g.beginPath();g.moveTo(X(d*.9),Y(.33));g.lineTo(X(d)+d*16,Y(.35));g.lineTo(X(d)+d*15,Y(.385));g.lineTo(X(d*.9),Y(.375));g.closePath();shape(Qt.darker(theme.highlight,3.45),Qt.darker(theme.accent,1.45))}
     // Body: rounded nose, front fenders, waist, rear haunches, flat tail.
     g.beginPath();g.moveTo(X(0),Y(0))
     g.bezierCurveTo(X(.55),Y(0),X(.86),Y(.025),X(.91),Y(.09))
     g.bezierCurveTo(X(1.02),Y(.16),X(1.02),Y(.27),X(.93),Y(.36))
     g.bezierCurveTo(X(.9),Y(.45),X(.9),Y(.56),X(.93),Y(.64))
     g.bezierCurveTo(X(1.02),Y(.72),X(1.02),Y(.84),X(.93),Y(.93))
     g.bezierCurveTo(X(.88),Y(.99),X(.6),Y(1),X(0),Y(1))
     g.bezierCurveTo(X(-.6),Y(1),X(-.88),Y(.99),X(-.93),Y(.93))
     g.bezierCurveTo(X(-1.02),Y(.84),X(-1.02),Y(.72),X(-.93),Y(.64))
     g.bezierCurveTo(X(-.9),Y(.56),X(-.9),Y(.45),X(-.93),Y(.36))
     g.bezierCurveTo(X(-1.02),Y(.27),X(-1.02),Y(.16),X(-.91),Y(.09))
     g.bezierCurveTo(X(-.86),Y(.025),X(-.55),Y(0),X(0),Y(0))
     g.closePath();shape(Qt.darker(theme.highlight,3.45),Qt.darker(theme.accent,1.45))
     // Windshield and rear window.
     g.beginPath();g.moveTo(X(-.82),Y(.305));g.quadraticCurveTo(X(0),Y(.255),X(.82),Y(.305));g.lineTo(X(.7),Y(.37));g.quadraticCurveTo(X(0),Y(.345),X(-.7),Y(.37));g.closePath();shape("#171821",Qt.darker(theme.highlight,2.25))
     g.beginPath();g.moveTo(X(-.7),Y(.71));g.quadraticCurveTo(X(0),Y(.73),X(.7),Y(.71));g.lineTo(X(.8),Y(.765));g.quadraticCurveTo(X(0),Y(.8),X(-.8),Y(.765));g.closePath();shape("#171821",Qt.darker(theme.highlight,2.25))
     for(let d of [-1,1]){
      // Side windows, hood creases and lamps.
      g.beginPath();g.moveTo(X(d*.84),Y(.355));g.lineTo(X(d*.77),Y(.4));g.lineTo(X(d*.77),Y(.68));g.lineTo(X(d*.84),Y(.73));g.closePath();shape("#171821",Qt.darker(theme.highlight,2.25))
      g.beginPath();g.moveTo(X(d*.62),Y(.045));g.quadraticCurveTo(X(d*.76),Y(.15),X(d*.72),Y(.265));g.strokeStyle=Qt.darker(theme.highlight,2.25);g.stroke()
      g.beginPath();g.moveTo(X(d*.5),Y(.018));g.lineTo(X(d*.8),Y(.045));g.strokeStyle="#e8e2ff";g.lineWidth=4;g.lineCap="round";g.stroke()
      g.beginPath();g.moveTo(X(d*.5),Y(.982));g.lineTo(X(d*.8),Y(.962));g.strokeStyle="#ff7f98";g.stroke()
     }
    }
   }
   Column{anchors.horizontalCenter:parent.horizontalCenter;y:parent.height*.145-height/2;spacing:2
    T{anchors.horizontalCenter:parent.horizontalCenter;text:"Hood";color:page.muted}
    OpenState{key:"Hood"}
   }
   Column{anchors.horizontalCenter:parent.horizontalCenter;y:parent.height*.54-height/2;spacing:4
    Dial{id:wheel;width:Math.min(110,stage.height*.19);height:width;anchors.horizontalCenter:parent.horizontalCenter
     from:-540;to:540;stepSize:1;Accessible.name:"Steering angle"
     value:Number(page.value("Steering °")||0);onMoved:page.cap.put("Steering °",Math.round(value))}
    T{anchors.horizontalCenter:parent.horizontalCenter;font.bold:true
     text:"Steering  "+(page.value("Steering °")===undefined?"—":page.value("Steering °")+"°")}
    UiChip{anchors.horizontalCenter:parent.horizontalCenter;text:"Clear steering";height:24
     opacity:page.value("Steering °")===undefined?0:1;enabled:opacity>0;onClicked:page.cap.put("Steering °","")}
   }
   Column{anchors.horizontalCenter:parent.horizontalCenter;y:parent.height*.88-height/2;spacing:2
    OpenState{key:"Trunk / tailgate"}
    T{anchors.horizontalCenter:parent.horizontalCenter;text:"Trunk / tailgate";color:page.muted}
   }
  }
 }
}
