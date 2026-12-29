// CANlab 0.6.4 | Selectable chip
import QtQuick
import QtQuick.Controls
Button {
 id:chip;height:32;implicitWidth:Math.max(38,word.implicitWidth+20);opacity:enabled?1:.45
 contentItem:UiText{id:word;text:chip.text;font.pixelSize:13;font.bold:chip.checked;color:chip.checked?"#28183d":"#d9d6e6";horizontalAlignment:Text.AlignHCenter}
 background:Rectangle{radius:6;color:chip.checked?"#c39afa":chip.hovered?"#353544":"#24252e";border.color:chip.checked||chip.activeFocus?"#c39afa":"#41414f"}
}
