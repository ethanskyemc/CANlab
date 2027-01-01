// CANlab 0.6.4 | Shared text field
import QtQuick
import QtQuick.Controls
TextField {
 id:input;height:34;leftPadding:11;font.pixelSize:14;selectByMouse:true
 color:"#f2edf9";placeholderTextColor:"#77758a"
 background:Rectangle{color:"#191a21";radius:6;border.color:input.activeFocus?theme.highlight:"#3b3c49"}
}
