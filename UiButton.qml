// CANlab 0.6.4 | Shared workspace button
import QtQuick
import QtQuick.Controls
Button {
 id:b;property bool primary:false;height:38;implicitWidth:label.implicitWidth+28;opacity:enabled?1:.4
 contentItem:UiText{id:label;text:b.text;font.bold:b.primary;color:b.primary?theme.ink:"#f3edff";horizontalAlignment:Text.AlignHCenter}
 background:Rectangle{radius:7;color:b.primary?(b.down?Qt.darker(theme.accent,1.45):theme.accent):(b.down?Qt.darker(theme.accent,2.25):b.hovered?"#39384a":"#2a2b35");border.color:b.primary||b.activeFocus?theme.accent:"#434353"}
}
