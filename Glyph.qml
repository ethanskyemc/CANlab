// CANlab 0.5.1 | Scalable workspace icons
import QtQuick
Canvas {
 property string kind:"pulse"
 property color ink:theme.highlight
 width:22;height:width
 onInkChanged:requestPaint()
 onKindChanged:requestPaint()
 onPaint:{
  let g=getContext("2d");g.reset();g.scale(width/24,height/24);g.strokeStyle=ink;g.lineWidth=1.7;g.lineJoin="round";g.lineCap="round"
  let shapes={
   pulse:[[2,12,6,12,9,4,14,20,17,12,22,12]],
   car:[[3,17,3,11,6,5,18,5,21,11,21,17,3,17],[4,10,20,10],[6,14,8,14],[16,14,18,14],[5,17,5,20],[19,17,19,20]],
   grid:[[3,3,10,3,10,10,3,10,3,3],[14,3,21,3,21,10,14,10,14,3],[3,14,10,14,10,21,3,21,3,14],[14,14,21,14,21,21,14,21,14,14]],
   plug:[[8,3,8,9],[16,3,16,9],[5,9,19,9,19,12,15,17,9,17,5,12,5,9],[12,17,12,22]],
   list:[[4,5,6,5],[10,5,21,5],[4,12,6,12],[10,12,21,12],[4,19,6,19],[10,19,21,19]],
   folder:[[3,6,10,6,12,9,21,9,21,19,3,19,3,6]],
   target:[[12,2,12,6],[12,18,12,22],[2,12,6,12],[18,12,22,12]],
   bars:[[4,20,4,12],[10,20,10,5],[16,20,16,15],[22,20,22,8]],
   arrow:[[4,12,20,12],[14,6,20,12,14,18]],
   file:[[5,3,15,3,20,8,20,21,5,21,5,3],[14,3,14,9,20,9],[9,13,16,13],[9,17,14,17]]
  }
  for(let path of shapes[kind]||shapes.pulse){g.beginPath();g.moveTo(path[0],path[1]);for(let i=2;i<path.length;i+=2)g.lineTo(path[i],path[i+1]);g.stroke()}
  if(kind==="target"){g.beginPath();g.arc(12,12,8,0,Math.PI*2);g.stroke()}
 }
}
