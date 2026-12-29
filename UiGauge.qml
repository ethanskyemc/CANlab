// CANlab 0.6.4 | Shared slider
import QtQuick
import QtQuick.Controls
Slider {
 id:sl;height:32
 background:Rectangle{x:sl.leftPadding;y:sl.height/2-2;width:sl.availableWidth;height:4;radius:2;color:"#41404f"
  Rectangle{width:sl.visualPosition*parent.width;height:4;radius:2;color:"#c39afa"}}
 handle:Rectangle{x:sl.leftPadding+sl.visualPosition*(sl.availableWidth-width);y:(sl.height-height)/2;width:15;height:15;radius:8;color:"#d7b9ff";border.color:sl.activeFocus?"#ffffff":"#a681d7"}
}
