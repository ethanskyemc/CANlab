// CANlab 0.6.4 | Shared workspace button
import QtQuick
import QtQuick.Controls
Button {
 id:b;property bool primary:false;height:38;implicitWidth:label.implicitWidth+28;opacity:enabled?1:.4
 contentItem:UiText{id:label;text:b.text;font.bold:b.primary;color:b.primary?"#28183d":"#f3edff";horizontalAlignment:Text.AlignHCenter}
 background:Rectangle{radius:7;color:b.primary?(b.down?"#9269cc":"#c39afa"):(b.down?"#4d396d":b.hovered?"#39384a":"#2a2b35");border.color:b.primary||b.activeFocus?"#c39afa":"#434353"}
}
