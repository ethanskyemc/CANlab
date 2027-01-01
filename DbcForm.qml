// CANlab 0.6.5 | Message, signal and node properties, including the bit layout
import QtQuick
import QtQuick.Controls
Popup {
 id:form
 required property var editor
 property var data_:({kind:"",fields:[],info:[],signals:[],attributes:[],title:""})
 property var values:({})
 property string initial:""
 property string tab:"Definition"
 property string error:""
 property var highlighted:[]
 property var tabs:{
  let names=["Definition"]
  if(data_.signals.length)names.push("Signals")
  for(let field of data_.fields)if(field.tab!=="Definition"&&field.tab!=="Comment"&&names.indexOf(field.tab)<0)names.push(field.tab)
  if(data_.layout)names.push("Layout")
  names.push("Attributes","Comment")
  return names
 }
 property color violet:theme.highlight
 property color muted:"#aaa9ba"
 modal:true;focus:true;anchors.centerIn:parent;padding:20;closePolicy:Popup.CloseOnEscape
 width:Math.min(parent.width-40,data_.kind==="message"?940:680)
 height:Math.min(parent.height-30,590)
 background:Rectangle{color:"#202129";radius:14;border.color:Qt.darker(theme.highlight,2.25)}
 onClosed:editor.pending=null

 function show(kind,mi,si,layout,preset,overrides){
  let next=editor.call("form",{kind:kind,mi:mi,si:si,preset:preset||null})
  if(next.error)return
  let start={}
  for(let field of next.fields)start[field.label]=field.value
  initial=JSON.stringify(start)
  Object.assign(start,overrides||{})
  values=start;error="";highlighted=[];data_={kind:"",fields:[],info:[],signals:[],attributes:[],title:""};data_=next
  tab=layout&&next.layout?"Layout":"Definition"
  open()
 }
 function accept(){
  if(JSON.stringify(values)===initial){close();return}
  let kind=data_.kind,result=editor.call("commit",{kind:kind,mi:data_.mi,si:data_.si,values:values})
  if(result.error){error=result.error;return}
  let next=editor.pending
  editor.kind=kind==="node"?"nodes":"message"
  editor.mi=kind==="node"?-1:result.mi
  editor.si=-1;editor.refresh()
  close()
  if(next&&kind==="message")editor.edit("signal",result.mi,-1,false,next)
 }
 // Open a signal from its message, without losing edits made to the message.
 function jump(si,preset){
  if(JSON.stringify(values)!==initial){error="Apply message edits with OK before opening a signal.";return}
  show("signal",data_.mi,si,false,preset)
 }
 function limits(){
  let result=editor.call("limits",values)
  if(result.error){error=result.error;return}
  values=Object.assign({},values,{Minimum:result.minimum,Maximum:result.maximum})
  let copy=data_;data_={kind:"",fields:[],info:[],signals:[],attributes:[],title:""};data_=copy
 }

 component T: UiText {}

 Column{anchors.fill:parent;spacing:10
  T{width:parent.width;text:form.data_.title;font.bold:true;font.pixelSize:18}
  Flow{id:bar;width:parent.width;spacing:4
   Repeater{model:form.tabs
    delegate:UiChip{required property string modelData;text:modelData;checked:form.tab===modelData;onClicked:form.tab=modelData}}
  }
  Item{id:body;width:parent.width;height:parent.height-y-70
   ScrollView{anchors.fill:parent;visible:form.tab==="Definition";clip:true;contentWidth:availableWidth
    Column{width:body.width-14;spacing:6
     Repeater{model:form.data_.info
      delegate:Row{required property var modelData
       T{width:140;height:30;color:form.muted;text:modelData[0]}
       T{height:30;text:modelData[1]}}}
     Flow{id:fields;width:parent.width;spacing:6
      property real cell:form.data_.kind==="signal"?(width-12)/2:width
      Repeater{model:form.data_.fields.filter(f=>f.tab==="Definition")
       delegate:Row{
        required property var modelData
        visible:modelData.label!=="Mux values"||!["None","Selector"].includes(form.values["Multiplexing"])
        width:modelData.label==="Name"?fields.width:fields.cell
        T{width:140;height:34;color:form.muted;text:modelData.label}
        UiField{visible:!modelData.options.length;width:parent.width-146;placeholderText:modelData.label==="Mux values"?"0, 1, 2":"";text:form.values[modelData.label]||"";Accessible.name:modelData.label
         onTextEdited:form.values=Object.assign({},form.values,{[modelData.label]:text})
         onAccepted:form.accept()}
        Selector{visible:modelData.options.length>0;width:Math.min(220,parent.width-146);height:34;model:modelData.options;currentIndex:Math.max(0,modelData.options.indexOf(form.values[modelData.label]))
         onActivated:form.values=Object.assign({},form.values,{[modelData.label]:currentText})}
       }
      }
     }
     UiButton{visible:form.data_.kind==="signal";height:32;text:"Calculate minimum and maximum";onClicked:form.limits()}
    }
   }
   Repeater{model:form.data_.fields.filter(f=>f.tab!=="Definition")
    delegate:ScrollView{
     required property var modelData
     anchors.fill:parent;visible:form.tab===modelData.tab
     TextArea{text:form.values[modelData.label]||"";readOnly:modelData.readonly;color:"#f2edf9";font.pixelSize:14;selectByMouse:true;wrapMode:TextArea.Wrap
      placeholderText:modelData.label==="Value descriptions"?"One raw value per line, e.g. 0 = Off":""
      background:Rectangle{color:"#17181f";radius:6;border.color:"#3b3c49"}
      onTextChanged:if(activeFocus&&text!==form.values[modelData.label])form.values=Object.assign({},form.values,{[modelData.label]:text})}
    }
   }
   ListView{anchors.fill:parent;visible:form.tab==="Signals";clip:true;model:form.data_.signals;ScrollBar.vertical:ScrollBar{}
    delegate:Rectangle{
     required property var modelData
     width:ListView.view.width;height:32;color:over.containsMouse?Qt.darker(theme.highlight,3.45):"transparent"
     Row{Repeater{model:[modelData.name,"start "+modelData.start,modelData.length+" bit",modelData.order,modelData.unit]
       delegate:T{required property string modelData;required property int index;width:[220,100,90,110,90][index];height:32;leftPadding:6;text:modelData}}}
     MouseArea{id:over;anchors.fill:parent;hoverEnabled:true;onDoubleClicked:form.jump(modelData.index)}
    }
   }
   Item{anchors.fill:parent;visible:form.tab==="Layout"
    ListView{id:legend;width:190;height:parent.height;clip:true;model:form.data_.signals;spacing:3
     delegate:Rectangle{
      required property var modelData
      width:ListView.view.width;height:28;radius:4;color:modelData.color
      T{x:8;width:parent.width-44;height:28;color:"#102437";font.pixelSize:12;text:modelData.name}
      T{anchors.right:parent.right;anchors.rightMargin:8;height:28;color:"#102437";font.pixelSize:12;text:modelData.start}
      MouseArea{anchors.fill:parent;onClicked:form.highlighted=modelData.bits;onDoubleClicked:form.jump(modelData.index)}
     }
    }
    Column{x:200;width:parent.width-200;height:parent.height
     Row{x:34;Repeater{model:8;T{required property int index;width:grid.cellWidth;height:20;horizontalAlignment:Text.AlignHCenter;color:form.muted;text:7-index}}}
     Flickable{width:parent.width;height:parent.height-20;clip:true;contentHeight:grid.height;boundsBehavior:Flickable.StopAtBounds
      ScrollBar.vertical:ScrollBar{}
      Column{Repeater{model:Math.round(grid.count/8);T{required property int index;width:34;height:40;color:form.muted;text:index}}}
      Grid{id:grid;x:34;columns:8
       property real cellWidth:Math.floor((body.width-200-34-14)/8)
       property int count:(form.data_.layout||[]).length
       Repeater{model:form.data_.layout||[]
        delegate:Rectangle{
         required property var modelData
         width:grid.cellWidth;height:40;color:modelData.color||"#262733"
         border.width:form.highlighted.indexOf(modelData.bit)>=0?3:1;border.color:border.width>1?"#ffffff":"#17181f"
         T{anchors.fill:parent;horizontalAlignment:Text.AlignHCenter;font.pixelSize:10;color:modelData.color?"#102437":"#77758a";text:modelData.text}
         MouseArea{anchors.fill:parent
          onDoubleClicked:{
           let names=modelData.names
           if(names.length>1)form.error="Multiplexed bit. Use the signal list or Source to inspect it."
           else if(names.length)form.jump(form.data_.signals.find(s=>s.name===names[0]).index)
           else form.jump(-1,{start:modelData.bit,length:1})
          }}
        }
       }
      }
     }
    }
   }
   ListView{anchors.fill:parent;visible:form.tab==="Attributes";clip:true;model:form.data_.attributes
    delegate:Row{required property var modelData
     T{width:260;height:30;text:modelData[0]}
     T{height:30;text:modelData[1]}}
    T{anchors.centerIn:parent;visible:!form.data_.attributes.length;color:form.muted;text:"No attributes."}
   }
  }
  T{width:parent.width;height:20;color:"#ff9ca9";text:form.error}
  Row{anchors.right:parent.right;spacing:8
   UiButton{height:32;text:"Cancel";onClicked:form.close()}
   UiButton{height:32;primary:true;text:"OK";onClicked:form.accept()}
  }
 }
}
