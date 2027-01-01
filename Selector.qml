// CANlab 0.5.1 | Dark selector with visible focus and expanded states
import QtQuick
import QtQuick.Controls
ComboBox {
 id:s
 height:44
 leftPadding:13;rightPadding:34
 background:Rectangle{color:s.hovered?"#343340":"#272832";radius:7;border.color:s.popup.visible||s.activeFocus?theme.highlight:"#42434f"}
 contentItem:Text{color:"#f1eff8";text:s.displayText;font.pixelSize:14;elide:Text.ElideRight;verticalAlignment:Text.AlignVCenter}
 indicator:Glyph{kind:"arrow";ink:theme.highlight;width:14;x:s.width-25;y:(s.height-height)/2;rotation:s.popup.visible?-90:90}
 delegate:ItemDelegate{width:s.width;height:42;required property int index;required property var modelData
  contentItem:Text{text:String(modelData);font.pixelSize:14;color:"#f4efff";verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight}
  background:Rectangle{color:s.highlightedIndex===index?Qt.darker(theme.highlight,2.25):"#272832"}
 }
}
