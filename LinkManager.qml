// CANlab 0.5.0 | Dual input manager and offline log playback
import QtQuick
import QtQuick.Controls
Popup {
 id:popup
 required property var host
 width:Math.min(parent.width-24,886);height:Math.min(parent.height-24,524)
 anchors.centerIn:parent;modal:true;focus:true;padding:24
 background:Rectangle{color:"#202129";radius:14;border.color:"#514363"}
 property var ports:[]
 property var nets:[]
 onOpened:{ports=api.serialPorts();nets=api.scan().slice(1);warning.text=""}
 component LabelText:Text{color:"#eceafa";font.pixelSize:14;verticalAlignment:Text.AlignVCenter}
 component Entry:TextField{height:42;leftPadding:10;color:"white";background:Rectangle{color:"#181921";radius:6;border.color:"#4f495d"}}
 component Channel:Column{
  id:ch
  property bool second:false
  property string kind:typeBox.currentText
  property bool network:kind.startsWith("WiCAN")
  property bool usb:kind==="USB SLCAN"
  property bool replay:kind==="Replay"
  spacing:10
  function config(){return [kind,network?ip.text.trim():replay?filename.text:kind==="Demo"?"Demo":portList.currentText,replay?speed.currentText:network||usb?port.text:""]}
  Row{spacing:10
   LabelText{width:26;height:44;text:ch.second?"B":"A";font.bold:true;color:ch.second?"#72dfc2":"#c89dff"}
   Selector{id:typeBox;width:180;model:(ch.second?["Off"]:["Demo","Replay"]).concat(["SocketCAN","WiCAN Pro","WiCAN GMLAN","USB SLCAN"])
    onCurrentTextChanged:port.text=currentText==="WiCAN GMLAN"?"35000":currentText==="USB SLCAN"?"115200":"3333"}
   Entry{id:ip;visible:ch.network;width:260;text:"192.168.0.10";placeholderText:"IP or hostname"}
   Selector{id:portList;visible:ch.usb||ch.kind==="SocketCAN";width:285;model:ch.usb?popup.ports:popup.nets}
   Entry{id:port;visible:ch.network||ch.usb;width:120;placeholderText:ch.usb?"Baud":"TCP port"}
   Entry{id:filename;visible:ch.replay;width:290;placeholderText:"Timestamped candump log"}
   Button{visible:ch.replay;text:"Browse";height:42;onClicked:{let path=api.chooseLog();if(path)filename.text=path}}
   Selector{id:speed;visible:ch.replay;width:85;model:["0.25","0.5","1","2","4"];currentIndex:2}
   LabelText{height:44;visible:ch.replay;text:"×"}
  }
  LabelText{width:popup.availableWidth;wrapMode:Text.Wrap;color:"#b9b6cb";text:ch.network?(ch.kind==="WiCAN Pro"?"Raw CAN • Enable CAN bus → TCP SLCAN in WiCAN. Set bitrate and silent mode on the device.":"Experimental pin 1 • OBD chip TCP. Disable AutoPID first. Adapter settings change during monitoring."):ch.usb?"ESP32 • Start streaming SLCAN on the device first. Configure CAN bitrate in firmware.":ch.replay?"Local playback only. Both channels come from the file.":ch.kind==="SocketCAN"?"Linux • Select a preconfigured interface, including Kvaser or a single-wire adapter.":ch.kind==="Demo"?"Simulated traffic.":"Optional second input"}
 }
 Column{width:parent.width;spacing:16
  LabelText{text:"Connections";font.pixelSize:25;font.bold:true}
  LabelText{width:parent.width;text:host.snap.links||"";elide:Text.ElideRight;color:"#c6a1ff"}
  Channel{id:first}
  Channel{id:second;second:true;visible:!first.replay&&first.kind!=="Demo"}
  LabelText{id:warning;color:"#ff9ba8";height:28}
  Row{spacing:12
   Button{height:44;text:first.replay?"Play log":"Connect";onClicked:{
    let config=[first.config()]
    if(second.visible&&second.kind!=="Off")config.push(second.config())
    warning.text=api.configure(JSON.stringify(config))
    if(!warning.text){host.connected(first.kind);popup.close()}
   }}
   Button{height:44;text:"Rescan";onClicked:{popup.ports=api.serialPorts();popup.nets=api.scan().slice(1)}}
   Button{height:44;text:"Cancel";onClicked:popup.close()}
  }
 }
}
