// CANlab 0.6.3 | Log details: grouped capture profile editor
import QtQuick
import QtQuick.Controls
Item {
 id:page
 required property var cap
 property var sections:cap.cfg.sections||[]
 property int section:0
 property string query:""
 property bool onlyFilled:false
 property var names:[]
 property var undo:null
 property var corners:["FL","FR","RL","RR"]
 property bool cornerView:!query&&!onlyFilled&&!!sections[section]&&sections[section][1].indexOf("Door FL")>=0
 property int filled:count(cap.cfg.order||[])
 property color violet:"#c49aff"
 property color muted:"#aaa9ba"

 // Both oil readings would otherwise be labelled just "Oil".
 function label(k){return k==="Oil °F"?"Oil temp":k==="Oil psi"?"Oil pressure":k.replace(/ (%|mi|°F|psi|rpm|°|V|s|min)$/,"")}
 function isSet(k){return cap.attributes[k]!==undefined}
 function count(keys){return keys.filter(isSet).length}
 function isCorner(k){return /^(Tire|Door|Window) (FL|FR|RL|RR)/.test(k)}
 function refresh(){
  let all=cap.cfg.order||[]
  if(query)names=all.filter(k=>k.toLowerCase().indexOf(query)>=0)
  else if(onlyFilled)names=all.filter(isSet)
  else if(sections[section])names=sections[section][1].filter(k=>!(cornerView&&isCorner(k)))
 }
 function show(n,only){
  section=n;onlyFilled=only===true
  if(search.text)search.text=""
  query="";refresh();scroll.contentY=0
 }
 // Gauges store estimates as percent of full scale.
 function estimate(key,position,scale){cap.put(key,position*100/scale,"Estimated")}
 function load(data){cap.attributes=data;undo=null;refresh()}
 Component.onCompleted:refresh()
 onVisibleChanged:if(visible)refresh()

 component T: Text {color:"#edeafa";font.pixelSize:14;verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight}
 component B: Button {
  id:b;property bool primary:false;height:38;implicitWidth:label.implicitWidth+28;opacity:enabled?1:.4
  contentItem:T{id:label;text:b.text;font.bold:b.primary;color:b.primary?"#28183d":"#f3edff";horizontalAlignment:Text.AlignHCenter}
  background:Rectangle{radius:7;color:b.primary?(b.down?"#9269cc":"#c39afa"):(b.down?"#4d396d":b.hovered?"#39384a":"#2a2b35");border.color:b.primary||b.activeFocus?"#c39afa":"#434353"}
 }
 component Chip: Button {
  id:chip;height:32;implicitWidth:Math.max(38,word.implicitWidth+20)
  contentItem:T{id:word;text:chip.text;font.pixelSize:13;font.bold:chip.checked;color:chip.checked?"#28183d":"#d9d6e6";horizontalAlignment:Text.AlignHCenter}
  background:Rectangle{radius:6;color:chip.checked?"#c39afa":chip.hovered?"#353544":"#24252e";border.color:chip.checked||chip.activeFocus?"#c39afa":"#41414f"}
 }
 component F: TextField {
  id:input;height:34;leftPadding:11;font.pixelSize:14;selectByMouse:true
  color:"#f2edf9";placeholderTextColor:"#77758a"
  background:Rectangle{color:"#191a21";radius:6;border.color:input.activeFocus?"#c39afa":"#3b3c49"}
 }
 component Gauge: Slider {
  id:sl;height:32
  background:Rectangle{x:sl.leftPadding;y:sl.height/2-2;width:sl.availableWidth;height:4;radius:2;color:"#41404f"
   Rectangle{width:sl.visualPosition*parent.width;height:4;radius:2;color:"#c39afa"}}
  handle:Rectangle{x:sl.leftPadding+sl.visualPosition*(sl.availableWidth-width);y:(sl.height-height)/2;width:15;height:15;radius:8;color:"#d7b9ff";border.color:sl.activeFocus?"#ffffff":"#a681d7"}
 }
 component Choices: Row {
  id:choices;property string key;property var options:[]
  property var value:(page.cap.attributes[key]||{}).value
  spacing:4
  Repeater{model:choices.options
   delegate:Chip{required property string modelData;text:modelData;checked:choices.value===modelData
    onClicked:page.cap.put(choices.key,choices.value===modelData?"":modelData)}}
 }

 component FieldRow: Item {
  id:row
  required property string modelData
  property var spec:page.cap.cfg.fields[modelData]
  property var entry:page.cap.attributes[modelData]||({})
  property var val:entry.value===undefined?"":entry.value
  property bool numeric:typeof spec==="number"
  property bool multi:typeof spec==="string"
  // Python lists arrive as QVariantList, so Array.isArray is not reliable here.
  property bool choice:!numeric&&!multi&&!!spec&&spec.length>0
  property bool gauge:numeric&&spec>0
  property var unit:modelData.match(/ (%|mi|°F|psi|rpm|°|V|s|min)$/)
  property bool estimated:entry.source==="Estimated"
  width:parent.width;height:multi?Math.max(54,flags.implicitHeight+22):54
  Rectangle{width:parent.width;height:1;anchors.bottom:parent.bottom;color:"#2e2f3a"}
  T{x:2;width:150;height:parent.height;text:page.label(row.modelData);font.bold:row.entry.value!==undefined}
  Item{id:area;x:162;width:parent.width-x-132;height:parent.height
   Choices{visible:row.choice;anchors.verticalCenter:parent.verticalCenter;key:row.modelData;options:row.choice?row.spec:[]}
   F{visible:!row.choice&&!row.multi&&!row.numeric;width:parent.width;anchors.verticalCenter:parent.verticalCenter
    text:String(row.val);placeholderText:"Not set";onTextEdited:page.cap.put(row.modelData,text)}
   Row{visible:row.numeric;anchors.verticalCenter:parent.verticalCenter;spacing:8
    F{width:104;text:row.estimated?"":String(row.val);placeholderText:"Reading"
     validator:RegularExpressionValidator{regularExpression:/-?\d*\.?\d*/}
     onTextEdited:page.cap.put(row.modelData,text)}
    T{width:34;height:34;color:page.muted;text:row.unit?row.unit[1]:""}
    Gauge{visible:row.gauge;width:Math.min(220,area.width-250);from:0;to:row.spec===16?16:100;stepSize:1
     value:row.estimated||row.modelData.endsWith("%")?Number(row.val)*to/100:0
     onMoved:page.estimate(row.modelData,value,to)}
    T{visible:row.gauge;height:34;color:page.muted;font.pixelSize:13
     text:!row.estimated?"estimate":row.spec===16?"≈ "+Math.round(Number(row.val)*.16)+"/16":"≈ "+Math.round(Number(row.val))+"%"}
   }
   Flow{id:flags;visible:row.multi;width:parent.width;anchors.verticalCenter:parent.verticalCenter;spacing:4
    property var on:row.val&&row.val!=="Off"?String(row.val).split(","):[]
    Repeater{model:row.multi?["Off"].concat(row.spec.split(",")):[]
     delegate:Chip{required property string modelData;text:modelData
      checked:modelData==="Off"?row.val==="Off":flags.on.indexOf(modelData)>=0
      onClicked:{
       if(modelData==="Off"){page.cap.put(row.modelData,row.val==="Off"?"":"Off");return}
       let list=flags.on.slice(),i=list.indexOf(modelData)
       if(i<0)list.push(modelData);else list.splice(i,1)
       page.cap.put(row.modelData,list.join(","))}}}
   }
  }
  T{anchors.right:drop.left;anchors.rightMargin:8;width:88;height:parent.height;horizontalAlignment:Text.AlignRight
   font.pixelSize:12;color:page.violet;text:row.entry.source||""}
  Chip{id:drop;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter;width:28;implicitWidth:28;height:28
   text:"×";opacity:row.entry.value===undefined?0:1;enabled:opacity>0
   Accessible.name:"Clear "+row.modelData;onClicked:page.cap.put(row.modelData,"")}
 }

 Row{id:toolbar;width:parent.width;spacing:8
  Selector{width:230;height:38;model:["Load profile"].concat(Object.keys(page.cap.cfg.profiles))
   onActivated:{if(currentIndex)page.load(page.cap.cfg.profiles[currentText]);currentIndex=0}}
  B{text:"Save profile";onClicked:{page.cap.message=lab.profile(JSON.stringify(page.cap.attributes));page.cap.cfg=lab.setup()}}
  B{text:"Read from bus";onClicked:{
   let m=lab.measured();page.load(Object.assign({},page.cap.attributes,m))
   page.cap.message=Object.keys(m).length+" recent readings"}}
  B{text:page.undo?"Undo clear":"Clear all";enabled:!!page.undo||Object.keys(page.cap.attributes).length>0
   onClicked:{
    if(page.undo){page.load(page.undo);return}
    let old=page.cap.attributes;page.load({});page.undo=old}}
  B{visible:page.cap.live;text:"Add snapshot";primary:true;onClicked:page.cap.message=page.cap.stageFields()}
  T{height:38;leftPadding:6;color:page.muted
   text:page.filled+" of "+(page.cap.cfg.order||[]).length+" set"+(page.cap.live?"":"   •   included when you record")}
 }

 Column{id:rail;y:50;width:194;spacing:4
  F{id:search;width:parent.width;placeholderText:"Search fields"
   onTextEdited:{page.query=text.trim().toLowerCase();page.refresh();scroll.contentY=0}}
  Item{width:1;height:4}
  Repeater{model:page.sections.length+1
   delegate:Rectangle{
    id:tab;required property int index
    property bool all:index===page.sections.length
    property var data_:all?["Filled in",[]]:page.sections[index]
    property bool chosen:!page.query&&(all?page.onlyFilled:!page.onlyFilled&&page.section===index)
    width:rail.width;height:40;radius:7;activeFocusOnTab:true
    color:chosen?"#362c49":touch.containsMouse?"#282933":"transparent"
    border.color:activeFocus?"#c39afa":"transparent"
    function pick(){page.show(all?page.section:index,all)}
    Keys.onSpacePressed:pick()
    Keys.onReturnPressed:pick()
    Accessible.role:Accessible.PageTab;Accessible.name:data_[0]
    T{x:12;height:parent.height;width:parent.width-64;text:tab.data_[0];font.bold:tab.chosen;color:tab.chosen?page.violet:"#d4d5de"}
    T{anchors.right:parent.right;anchors.rightMargin:12;height:parent.height;font.pixelSize:12
     property int done:tab.all?page.filled:page.count(tab.data_[1])
     color:done?page.violet:"#6f6e80";text:tab.all?done:done+"/"+tab.data_[1].length}
    MouseArea{id:touch;anchors.fill:parent;hoverEnabled:true;onClicked:tab.pick()}
   }
  }
 }

 Rectangle{x:206;y:50;width:parent.width-x;height:parent.height-y;radius:10;color:"#212229";border.color:"#31323d"
  T{id:heading;x:18;y:12;height:26;font.pixelSize:17;font.bold:true
   text:page.query?"Search results":page.onlyFilled?"Filled in":(page.sections[page.section]||[""])[0]}
  T{anchors.right:parent.right;anchors.rightMargin:18;y:12;height:26;color:page.muted;font.pixelSize:12
   text:"Blank means unknown"}
  Flickable{id:scroll;x:18;y:46;width:parent.width-30;height:parent.height-y-8;clip:true
   contentWidth:width;contentHeight:body.height;boundsBehavior:Flickable.StopAtBounds
   ScrollBar.vertical:ScrollBar{}
   Column{id:body;width:scroll.width-14
    T{visible:!page.names.length&&!page.cornerView;height:60;color:page.muted
     text:page.query?"No field matches “"+page.query+"”.":"Nothing filled in yet. Pick a section or load a profile."}
    // Wheel positions: one column per corner.
    Column{visible:page.cornerView;width:parent.width;spacing:10;bottomPadding:6
     id:wheels
     property real cell:(width-92)/4
     Row{x:92
      Repeater{model:page.corners
       delegate:T{required property string modelData;required property int index
        width:wheels.cell;height:22;font.bold:true;color:page.violet
        text:["Front left","Front right","Rear left","Rear right"][index]}}}
     Row{
      T{width:92;height:34;text:"Tire psi"}
      Repeater{model:page.corners
       delegate:Item{required property string modelData;property string key:"Tire "+modelData+" psi";width:wheels.cell;height:34
        F{width:parent.width-18;placeholderText:"psi";text:String((page.cap.attributes[parent.key]||{}).value??"")
         Accessible.name:parent.key
         validator:RegularExpressionValidator{regularExpression:/\d*\.?\d*/}
         onTextEdited:page.cap.put(parent.key,text)}}}
     }
     Row{
      T{width:92;height:32;text:"Door"}
      Repeater{model:page.corners
       delegate:Item{required property string modelData;width:wheels.cell;height:32
        Choices{key:"Door "+parent.modelData;options:["Closed","Open"]}}}
     }
     Row{
      T{width:92;height:32;text:"Window %"}
      Repeater{model:page.corners
       delegate:Row{required property string modelData;property string key:"Window "+modelData+" %";width:wheels.cell;height:32
        property var value:(page.cap.attributes[key]||{}).value
        Gauge{width:parent.width-58;from:0;to:100;stepSize:1;value:Number(parent.value||0)
         Accessible.name:parent.key;onMoved:page.estimate(parent.key,value,100)}
        T{width:44;height:32;color:page.muted;font.pixelSize:12;text:parent.value===undefined?"—":Math.round(parent.value)+"%"}}}
     }
     Rectangle{width:parent.width;height:1;color:"#2e2f3a"}
    }
    Repeater{model:page.names;delegate:FieldRow{}}
   }
  }
 }
}
