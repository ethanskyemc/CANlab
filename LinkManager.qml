// CANlab 0.5.4 | Dual input manager and offline log playback
import QtQuick
import QtQuick.Controls
Popup {
 id:linkPopup
 required property var host
 width:Math.min(parent.width-24,886);height:Math.min(parent.height-24,550)
 anchors.centerIn:parent;modal:true;focus:true;padding:24
 background:Rectangle{color:"#202129";radius:14;border.color:Qt.darker(theme.highlight,2.25)}
 property var ports:[]
 property var nets:[]
 property var info:({mac:Qt.platform.os==="osx",channels:[],error:""})
 property var saved:({})
 function refresh(){
  let found=api.adapters(),serial=api.serialPorts(),can=api.scan().slice(1)
  if(JSON.stringify(info)!==JSON.stringify(found))info=found
  if(ports.join()!==serial.join())ports=serial
  if(nets.join()!==can.join())nets=can
  first.updateSelection();second.updateSelection()
 }
 function config(){
  let pair=[first.config()]
  if(second.visible&&second.kind!=="Off")pair.push(second.config())
  return JSON.stringify(pair)
 }
 function restore(pair){
  if(!pair||!pair.length)return
  first.restore(pair[0]);second.restore(pair[1]||["Off","",""])
 }
 onOpened:{
  output.currentIndex=0
  saved=api.presets();warning.text="";refresh()
  let name=theme.options.vehicles[host.vehicleName]||""
  profileName.text=name
  if(name&&saved[name])restore(saved[name])
  else if(!host.vehicleName&&saved["@last"])restore(saved["@last"])
  else restore([["Demo","Demo",""]])
 }
 Timer{interval:2000;running:linkPopup.opened;repeat:true;onTriggered:linkPopup.refresh()}
 component LabelText:Text{color:"#eceafa";font.pixelSize:14;verticalAlignment:Text.AlignVCenter}
 component Entry:TextField{height:42;leftPadding:10;color:"white";background:Rectangle{color:"#181921";radius:6;border.color:"#4f495d"}}
 component Channel:Column{
  id:ch
  property bool second:false
  property string kind:typeBox.currentText
  property bool network:kind.startsWith("WiCAN")
  property bool kv:kind==="Kvaser Mac"
  property string preferred:""
  function updateSelection(){
    if(preferred && portList.model)portList.currentIndex=portList.model.indexOf(preferred)
  }
  function restore(row){
    typeBox.currentIndex=Math.max(0,typeBox.model.indexOf(row[0]))
    if(network)ip.text=row[1]
    else if(replay){filename.text=row[1];speed.currentIndex=speed.model.indexOf(row[2])}
    else {preferred=row[1];updateSelection()}
    if(network||usb||kv)port.text=row[2]
  }
  property bool usb:kind==="USB SLCAN"
  property bool replay:kind==="Replay"
  spacing:10
  function config(){return [kind,network?ip.text.trim():replay?filename.text:kind==="Demo"?"Demo":portList.currentText,replay?speed.currentText:network||usb||kv?port.text:""]}
  Row{spacing:10
   LabelText{width:26;height:44;text:ch.second?"B":"A";font.bold:true;color:ch.second?"#72dfc2":theme.highlight}
   Selector{id:typeBox;width:180;model:(ch.second?["Off"]:["Demo","Replay"]).concat([linkPopup.info.mac?"Kvaser Mac":"SocketCAN","WiCAN Pro","WiCAN GMLAN","USB SLCAN"])
    onActivated:ch.preferred=""
    onCurrentTextChanged:port.text=currentText==="Kvaser Mac"?"500000":currentText==="WiCAN GMLAN"?"35000":currentText==="USB SLCAN"?"115200":"3333"}
   Entry{id:ip;visible:ch.network;width:260;text:"192.168.0.10";placeholderText:"IP or hostname"}
   Selector{id:portList;visible:ch.kv||ch.usb||ch.kind==="SocketCAN";width:285;model:ch.kv?linkPopup.info.channels:ch.usb?linkPopup.ports:linkPopup.nets
    onActivated:ch.preferred=currentText
    displayText:currentIndex<0?"No matching device":ch.kv?"Channel "+currentText:currentText}
   Entry{id:port;visible:ch.network||ch.usb||ch.kv;width:120;placeholderText:ch.usb?"Baud":"TCP port"}
   Entry{id:filename;visible:ch.replay;width:290;placeholderText:"Timestamped candump log"}
   Button{visible:ch.replay;text:"Browse";height:42;onClicked:{let path=api.chooseLog();if(path)filename.text=path}}
   Selector{id:speed;visible:ch.replay;width:85;model:["0.25","0.5","1","2","4"];currentIndex:2}
   LabelText{height:44;visible:ch.replay;text:"×"}
  }
  LabelText{width:linkPopup.availableWidth;wrapMode:Text.Wrap;color:"#b9b6cb";text:ch.kv?(linkPopup.info.error||"MacCAN  •  Classical CAN  •  Listen only until simulation starts  •  Bitrate in bit/s"):ch.network?(ch.kind==="WiCAN Pro"?"Raw CAN • Enable CAN bus → TCP SLCAN in WiCAN. Set bitrate and silent mode on the device.":"Experimental pin 1 • OBD chip TCP. Disable AutoPID first. Adapter settings change during monitoring."):ch.usb?"ESP32 • Start streaming SLCAN on the device first. Configure CAN bitrate in firmware.":ch.replay?"Local playback only. Both channels come from the file.":ch.kind==="SocketCAN"?"Linux • Select a preconfigured interface, including Kvaser or a single-wire adapter.":ch.kind==="Demo"?"Simulated traffic.":"Optional second input"}
 }
 Column{width:parent.width;spacing:16
  Row{spacing:20
   LabelText{text:"Connections";font.pixelSize:25;font.bold:true}
   LabelText{height:32;color:theme.highlight;text:host.vehicleName||"No vehicle selected"}
  }
  LabelText{width:parent.width;text:host.snap.links||"";elide:Text.ElideRight;color:theme.highlight}
  Row{spacing:8
   Selector{width:200;model:["Load profile"].concat(Object.keys(linkPopup.saved).filter(k=>k!=="@last"))
    onActivated:if(currentIndex){profileName.text=currentText;linkPopup.restore(linkPopup.saved[currentText])}}
   Entry{id:profileName;width:200;placeholderText:"Connection profile name"}
   Button{height:42;text:"Save profile";enabled:!!profileName.text.trim()&&profileName.text.trim()!=="@last";onClicked:{
     warning.text=api.savePreset(profileName.text.trim(),linkPopup.config())||"Profile saved"
     linkPopup.saved=api.presets()
   }}
   UiButton{
    text:"Link to vehicle"
    visible:!!host.vehicleName
    enabled:!!linkPopup.saved[profileName.text.trim()]&&profileName.text.trim()!=="@last"
    onClicked:{
     let error=theme.assign(host.vehicleName,profileName.text.trim())
     warning.text=error||"Linked to "+host.vehicleName
    }
   }
  }
  Channel{id:first}
  Channel{id:second;second:true;visible:!first.replay&&first.kind!=="Demo"}
  Column{visible:first.replay;spacing:6
   Row{spacing:8
    Selector{id:output;width:225;model:["Screen only","Cayenne • LilyGO T-2CAN"]}
    Selector{id:device;visible:output.currentIndex===1;width:315;model:linkPopup.ports}
    Selector{id:source;visible:output.currentIndex===1;width:160;model:["Channel A","Channel B"]}
   }
   LabelText{visible:output.currentIndex===1;text:"Silverado HS-CAN → Cayenne petrol   •   Isolated bench CAN B only";color:"#ffcd81"}
  }
  LabelText{id:warning;color:"#ff9ba8";height:28;width:parent.width;elide:Text.ElideRight}
  Row{spacing:12
   Button{height:44;text:first.replay?"Play log":"Connect";onClicked:{
    let config=[first.config()]
    if(second.visible&&second.kind!=="Off")config.push(second.config())
    let request=config.slice()
    if(first.replay&&output.currentIndex===1)request.push(["Cayenne",device.currentText,source.currentIndex?"B":"A"])
    warning.text=api.configure(JSON.stringify(request))
    if(!warning.text){api.savePreset("@last",JSON.stringify(config));host.connected(first.kind);linkPopup.close()}
   }}
   Button{height:44;text:"Rescan";onClicked:linkPopup.refresh()}
   Button{height:44;text:"Cancel";onClicked:linkPopup.close()}
  }
 }
}
