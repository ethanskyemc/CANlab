// CANlab 0.6.5 | DBC editor page: object tree, table, source and unsaved changes
import QtQuick
import QtQuick.Controls
Rectangle {
 id:page
 required property var host
 color:"#18191f"
 property var view:({project:"",dirty:false,tree:[],table:{columns:[],rows:[]},summary:""})
 property string kind:"messages"
 property int mi:-1
 property int si:-1
 property bool asHex:true
 property string query:""
 property int sortColumn:0
 property bool ascending:true
 property int picked:-1
 property var closedNodes:({})
 property var openNodes:({"messages:-1:-1":true})
 property string status:""
 property bool failed:false
 property var pending:null
 property bool quitting:false
 property color violet:theme.highlight
 property color muted:"#aaa9ba"
 // The object the Edit, Delete and Layout actions apply to.
 property var target:{
  let row=rows[picked]
  if(row&&row.kind)return row
  return {kind:kind==="global"?"signal":kind,mi:mi,si:si}
 }
 property bool editable:["message","signal","node"].indexOf(target.kind)>=0
 property var rows:{
  let text=query.toLowerCase()
  let list=view.table.rows.filter(r=>!text||r.cells.join(" ").toLowerCase().indexOf(text)>=0)
  let c=sortColumn,way=ascending?1:-1
  return list.slice().sort((a,b)=>way*String(a.cells[c]).localeCompare(String(b.cells[c]),undefined,{numeric:true}))
 }
 property var widths:view.table.columns.map((name,i)=>{
  let longest=name.length
  for(let row of view.table.rows)longest=Math.max(longest,String(row.cells[i]).length)
  return Math.min(340,Math.max(76,longest*8+32))
 })
 property var shownTree:{
  let visible={},list=[]
  for(let item of view.tree){
   if(item.parent&&!(visible[item.parent]&&openNodes[item.parent]))continue
   visible[item.id]=true
   let depth=0,parent=item.parent
   while(parent){depth++;parent=view.tree.find(o=>o.id===parent).parent}
   list.push(Object.assign({depth:depth},item))
  }
  return list
 }
 property bool idle:visible&&!form.visible&&!sourcePopup.visible&&!unsavedPopup.visible

 function call(action,data){
  let result=dbc.execute(action,JSON.stringify(data===undefined?null:data))
  if(result.error){status=result.error;failed=true}
  else if(result.status){status=result.status;failed=false}
  return result
 }
 function refresh(){
  let next=call("view",{kind:kind,mi:mi,si:si,hex:asHex})
  if(next.error)return
  view=next;kind=next.kind;mi=next.mi;si=next.si;picked=-1
 }
 function open(channel){
  status="";failed=false
  let result=call("open",channel)
  if(result.error)return false
  refresh()
  if(result.invalid){status="The saved DBC is invalid: "+result.invalid;failed=true;showSource()}
  return true
 }
 function changeChannel(channel){
  if(open(channel))choose({kind:"messages",mi:-1,si:-1})
 }
 function locate(key){
  let channel=key.startsWith("B:")?"B":"A"
  if(!open(channel))return
  if(!key||key.endsWith(":"))return
  let found=call("locate",key)
  if(found.mi>=0)choose({kind:"message",mi:found.mi,si:-1})
  else{
   choose({kind:"messages",mi:-1,si:-1})
   status="Channel "+channel+" · "+found.ident+" is undefined. Open a DBC or add a message."
  }
 }
 function sample(){
  let item=target
  if(item.mi<0)return
  if(kind!=="message"||mi!==item.mi)choose({kind:"message",mi:item.mi,si:-1})
  let result=call("sample",item.mi)
  if(result.error)return
  let table=Object.assign({},view.table)
  if(table.columns[0]!=="Sample"){
   table.columns=["Sample"].concat(table.columns)
   table.rows=table.rows.map(r=>Object.assign({},r,{cells:[""].concat(r.cells)}))
  }
  table.rows=table.rows.map(r=>Object.assign({},r,{cells:[result.readings[r.cells[1]]||"—"].concat(r.cells.slice(1))}))
  view=Object.assign({},view,{table:table})
  sortColumn=1
 }
 function duplicate(){
  if(target.kind==="message"||target.kind==="signal")run("duplicate",target)
 }
 function choose(item){
  kind=item.kind;mi=item.mi;si=item.si;query="";search.text="";sortColumn=0;ascending=true
  refresh()
 }
 function toggle(id){
  let copy=Object.assign({},openNodes)
  if(copy[id])delete copy[id];else copy[id]=true
  openNodes=copy
 }
 function edit(kind_,mi_,si_,layout,preset,overrides){
  form.show(kind_,mi_===undefined?-1:mi_,si_===undefined?-1:si_,layout,preset,overrides)
 }
 function editTarget(){
  if(editable)edit(target.kind,target.mi,target.si)
 }
 function newSignal(){
  if(target.mi<0){status="Select or create a message first.";failed=true;return}
  edit("signal",target.mi)
 }
 function askDelete(){
  if(editable)confirm.open()
 }
 function run(action,data){
  let result=call(action,data)
  refresh()
  return result
 }
 // A ranked signal from Recordings or GNSS review becomes a draft signal.
 function candidate(hit){
  if(!open((typeof hit==="string"?hit:hit.ident).startsWith("B:")?"B":"A"))return
  let found=call("candidate",hit)
  if(found.error)return
  if(found.mi>=0){edit("signal",found.mi,-1,false,found.preset);return}
  pending=found.preset
  edit("message",-1,-1,false,undefined,{"ID":"0x"+found.ident,"Name":"Frame_"+found.ident,
   "Type":found.ident.length===8?"CAN Extended":"CAN Standard",
   "DLC":String(found.preset.dlc||8)})
 }
 function saved(){
  let result=run("save")
  return !result.error
 }
 function showSource(){
  sourceText.text=call("source").text||""
  sourceError.text=""
  sourcePopup.open()
 }
 function confirmQuit(){quitting=true;unsavedPopup.open()}

 component T: UiText {}
 component B: UiButton {height:32;horizontalPadding:6;implicitWidth:Math.max(34,contentItem.implicitWidth+16)}
 component Panel: Rectangle {radius:10;color:"#212229";border.color:"#31323d"}
 component Dialog_: Popup {
  modal:true;focus:true;anchors.centerIn:parent;padding:20;closePolicy:Popup.CloseOnEscape
  background:Rectangle{color:"#202129";radius:14;border.color:Qt.darker(theme.highlight,2.25)}
 }

 Shortcut{sequences:["Ctrl+D"];enabled:page.idle;onActivated:page.duplicate()}
 Shortcut{sequences:["Ctrl+N"];enabled:page.idle;onActivated:page.run("replace","")}
 Shortcut{sequences:["Ctrl+O"];enabled:page.idle;onActivated:page.run("import")}
 Shortcut{sequences:["Ctrl+S"];enabled:page.idle;onActivated:page.saved()}
 Shortcut{sequences:["Ctrl+Shift+S"];enabled:page.idle;onActivated:page.run("export")}
 Shortcut{sequences:["Ctrl+Z"];enabled:page.idle;onActivated:page.run("history",false)}
 Shortcut{sequences:["Ctrl+Shift+Z"];enabled:page.idle;onActivated:page.run("history",true)}
 Shortcut{sequences:["Ctrl+M"];enabled:page.idle;onActivated:page.edit("message")}
 Shortcut{sequences:["Ctrl+Shift+N"];enabled:page.idle;onActivated:page.newSignal()}
 Shortcut{sequences:["Alt+Return"];enabled:page.idle;onActivated:page.editTarget()}
 Shortcut{sequences:["Delete","Backspace"];enabled:page.idle&&!search.activeFocus;onActivated:page.askDelete()}
 Shortcut{sequences:["Ctrl+L"];enabled:page.idle&&page.target.mi>=0;onActivated:page.edit("message",page.target.mi,-1,true)}
 Shortcut{sequences:["Ctrl+E"];enabled:page.idle;onActivated:page.showSource()}
 Shortcut{sequences:["Ctrl+F"];enabled:page.idle;onActivated:search.forceActiveFocus()}

 Column{x:20;y:14;width:parent.width-40;spacing:10
  Item{width:parent.width;height:36
   T{id:title;height:36;text:"DBC editor";font.pixelSize:25;font.bold:true}
   Row{x:title.width+16;spacing:5
    Repeater{model:["A","B"]
     delegate:UiChip{required property string modelData;text:"CAN "+modelData;checked:page.view.channel===modelData
      onClicked:page.changeChannel(modelData)}}
   }
   T{x:title.width+200;width:parent.width-x-248;height:36;color:page.view.dirty?"#ffcd74":page.muted
    text:page.view.project+" / "+(page.view.vehicle||"Project")+" / "+(page.view.filename||"")+(page.view.dirty?"   •   unsaved changes":"")}
   UiField{id:search;anchors.right:parent.right;width:240;placeholderText:"Find name, ID or unit";onTextEdited:{page.query=text;page.picked=-1}}
  }
  Flow{width:parent.width;spacing:4
   B{text:"New";onClicked:page.run("replace","")}
   B{text:"Open";onClicked:page.run("import")}
   B{text:"Save";primary:true;enabled:page.view.dirty;onClicked:page.saved()}
   B{text:"Export";onClicked:page.run("export")}
   Item{width:3;height:1}
   B{text:"Undo";enabled:!!page.view.canUndo;onClicked:page.run("history",false)}
   B{text:"Redo";enabled:!!page.view.canRedo;onClicked:page.run("history",true)}
   Item{width:3;height:1}
   B{text:"+ Node";onClicked:page.edit("node")}
   B{text:"+ Message";onClicked:page.edit("message")}
   B{text:"+ Signal";enabled:page.target.mi>=0;onClicked:page.newSignal()}
   B{text:"Edit";enabled:page.editable;onClicked:page.editTarget()}
   B{text:"Copy";enabled:page.target.kind==="message"||page.target.kind==="signal";onClicked:page.duplicate()}
   B{text:"Delete";enabled:page.editable;onClicked:page.askDelete()}
   Item{width:3;height:1}
   B{text:"Sample";enabled:page.target.mi>=0;onClicked:page.sample()}
   B{text:"Layout";enabled:page.target.mi>=0;onClicked:page.edit("message",page.target.mi,-1,true)}
   B{text:page.asHex?"Hex":"Dec";onClicked:{page.asHex=!page.asHex;page.refresh()}}
   B{text:"Source";onClicked:page.showSource()}
  }
  Row{width:parent.width;height:page.height-y-16;spacing:12
   Panel{id:treePanel;width:theme.options.tree;height:parent.height
    ListView{id:objects;x:8;y:8;width:parent.width-16;height:parent.height-16;clip:true;model:page.shownTree
     ScrollBar.vertical:ScrollBar{}
     // Keep the scroll position when the model is rebuilt.
     property real keep:0
     onContentYChanged:if(moving)keep=contentY
     onModelChanged:Qt.callLater(()=>contentY=Math.max(0,Math.min(keep,contentHeight-height)))
     delegate:Rectangle{
      id:node;required property var modelData
      property bool chosen:modelData.kind===page.kind&&modelData.mi===page.mi&&modelData.si===page.si
      width:ListView.view.width;height:28;radius:5;color:chosen?Qt.darker(theme.highlight,3.45):over.containsMouse?"#282933":"transparent"
      MouseArea{id:over;anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.LeftButton|Qt.RightButton
       onClicked:mouse=>{page.choose(node.modelData);if(mouse.button===Qt.RightButton)actions.popup()}
       onDoubleClicked:{if(page.editable)page.editTarget();else if(node.modelData.children)page.toggle(node.modelData.id)}}
      T{x:4+node.modelData.depth*14;width:18;height:28;color:page.muted
       text:node.modelData.children?(page.openNodes[node.modelData.id]?"▾":"▸"):""
       MouseArea{anchors.fill:parent;enabled:node.modelData.children;onClicked:page.toggle(node.modelData.id)}}
      T{x:24+node.modelData.depth*14;width:parent.width-x-4;height:28;font.pixelSize:13;font.bold:node.chosen;color:node.chosen?page.violet:"#dcdbe8";text:node.modelData.label}
     }
    }
   }
   Panel{width:parent.width-treePanel.width-12;height:parent.height
    Flickable{id:across;x:10;y:8;width:parent.width-20;height:parent.height-42;clip:true;boundsBehavior:Flickable.StopAtBounds
     contentWidth:Math.max(width,page.widths.reduce((a,b)=>a+b,0));contentHeight:height;flickableDirection:Flickable.HorizontalFlick
     ScrollBar.horizontal:ScrollBar{}
     Row{
      Repeater{model:page.view.table.columns
       delegate:Rectangle{required property string modelData;required property int index;width:page.widths[index]||76;height:30;color:"#292a34"
        T{x:8;width:parent.width-12;height:30;font.bold:true;font.pixelSize:12;color:page.violet
         text:parent.modelData+(page.sortColumn===parent.index?(page.ascending?"  ↑":"  ↓"):"")}
        MouseArea{anchors.fill:parent;onClicked:{page.ascending=page.sortColumn===parent.index?!page.ascending:true;page.sortColumn=parent.index;page.picked=-1}}
       }
      }
     }
     ListView{y:32;width:across.contentWidth;height:across.height-32;clip:true;model:page.rows;boundsBehavior:Flickable.StopAtBounds
      ScrollBar.vertical:ScrollBar{}
      delegate:Rectangle{
       id:line;required property var modelData;required property int index
       width:ListView.view.width;height:28;color:page.picked===index?Qt.darker(theme.highlight,2.25):index%2?"#25262f":"transparent"
       Row{
        Repeater{model:line.modelData.cells
         delegate:T{required property string modelData;required property int index;width:page.widths[index]||76;height:28;leftPadding:8;rightPadding:4;font.pixelSize:13;text:modelData.replace(/\n/g," ")}}
       }
       MouseArea{anchors.fill:parent;acceptedButtons:Qt.LeftButton|Qt.RightButton
        onClicked:mouse=>{page.picked=line.index;if(mouse.button===Qt.RightButton)actions.popup()}
        onDoubleClicked:{page.picked=line.index;page.editTarget()}}
      }
     }
    }
    T{anchors.centerIn:parent;color:page.muted;visible:!page.rows.length;text:page.query?"Nothing matches.":"Nothing here yet."}
    T{x:12;y:parent.height-30;width:parent.width-24;height:24;font.pixelSize:12;color:page.failed?"#ff9ca9":page.status?"#88dfc5":page.muted
     text:page.status||page.rows.length+" shown  •  "+page.view.summary+"  •  Double-click to edit"}
   }
  }
 }

 Menu{id:actions
  MenuItem{text:"New message";onTriggered:page.edit("message")}
  MenuItem{text:"New signal";enabled:page.target.mi>=0;onTriggered:page.newSignal()}
  MenuItem{text:"New node";onTriggered:page.edit("node")}
  MenuSeparator{}
  MenuItem{text:"Duplicate";enabled:page.target.kind==="message"||page.target.kind==="signal";onTriggered:page.duplicate()}
  MenuItem{text:"Properties";enabled:page.editable;onTriggered:page.editTarget()}
  MenuItem{text:"Layout";enabled:page.target.mi>=0;onTriggered:page.edit("message",page.target.mi,-1,true)}
  MenuItem{text:"Delete";enabled:page.editable;onTriggered:page.askDelete()}
 }

 DbcForm{id:form;editor:page}

 Dialog_{id:confirm;width:380
  Column{width:parent.width;spacing:14
   T{width:parent.width;wrapMode:Text.Wrap;elide:Text.ElideNone;text:"Remove the selected "+page.target.kind+" from the draft?"}
   Row{anchors.right:parent.right;spacing:8
    B{text:"Cancel";onClicked:confirm.close()}
    B{text:"Delete";primary:true;onClicked:{let item=page.target;confirm.close();page.run("remove",{kind:item.kind,mi:item.mi,si:item.si})}}
   }
  }
 }

 Dialog_{id:sourcePopup;width:Math.min(page.width-60,940);height:page.height-60
  Column{anchors.fill:parent;spacing:10
   T{text:"DBC source";font.bold:true;font.pixelSize:17}
   ScrollView{width:parent.width;height:parent.height-108
    TextArea{id:sourceText;font.family:"Menlo";font.pixelSize:12;color:"#f2edf9";selectByMouse:true;wrapMode:TextArea.NoWrap
     background:Rectangle{color:"#17181f";radius:6;border.color:"#3b3c49"}}
   }
   T{id:sourceError;width:parent.width;height:20;color:"#ff9ca9"}
   Row{anchors.right:parent.right;spacing:8
    B{text:"Cancel";onClicked:sourcePopup.close()}
    B{text:"Apply";primary:true;onClicked:{
     let result=page.run("replace",sourceText.text)
     if(result.error)sourceError.text=result.error;else{page.status="";sourcePopup.close()}}}
   }
  }
 }

 Dialog_{id:unsavedPopup;width:420;onClosed:page.quitting=false
  Column{width:parent.width;spacing:14
   T{text:"Unsaved database";font.bold:true;font.pixelSize:17}
   T{width:parent.width;wrapMode:Text.Wrap;elide:Text.ElideNone;text:"Save changes to the project database before closing?"}
   Row{anchors.right:parent.right;spacing:8
    B{text:"Cancel";onClicked:unsavedPopup.close()}
    B{text:"Discard";onClicked:{let leave=page.quitting;page.run("discard");unsavedPopup.close();if(leave)page.host.close()}}
    B{text:"Save";primary:true;onClicked:{let leave=page.quitting;if(page.saved()){unsavedPopup.close();if(leave)page.host.close()}else unsavedPopup.close()}}
   }
  }
 }
}
