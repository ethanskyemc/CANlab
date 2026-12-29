# CANlab 0.6.1 | Desktop database overview, properties and CAN bit layout
import math
import re
from pathlib import Path
import cantools
from cantools.database.can import Message, Signal, Node
from cantools.database.conversion import BaseConversion
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QAction, QKeySequence
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QDialogButtonBox,
    QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QSplitter,
    QStyle, QTabWidget, QTableWidget, QTableWidgetItem, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget)
from analysis_tools import candidate_fields

STYLE="""
QWidget {font-size:13px;color:#19242e;background:#eff1f4}
QTreeWidget,QTableWidget,QLineEdit,QPlainTextEdit,QComboBox,QTabWidget::pane {
 background:white;alternate-background-color:#f6f9fc;border:1px solid #b0bac5;
 selection-background-color:#176ec1;selection-color:white}
QHeaderView::section {background:#edf0f4;border:0;border-right:1px solid #c9d0d8;
 border-bottom:1px solid #bac4ce;padding:4px;text-align:left}
QTreeWidget::item {height:23px}
QTreeWidget::item:selected,QTableWidget::item:selected {background:#176ec1;color:white}
QLineEdit,QComboBox {padding:4px}
QToolBar {spacing:3px;padding:3px;border-bottom:1px solid #b9c1cd}
QToolButton,QPushButton {padding:5px 8px;border:1px solid transparent}
QPushButton {background:#fff;border-color:#aab6c1;border-radius:3px}
QToolButton:hover,QPushButton:hover,QTabBar::tab:selected {background:#e1effc;border:1px solid #88b3df}
QMenu::item:selected {background:#176ec1;color:white}
QTabBar::tab {padding:6px 10px;border:1px solid #bdc6d1;background:#eceff2}
QTabWidget::pane {padding:5px}
QWidget:disabled {color:#939ca6}
"""
COLORS=['#95c8ef','#ffd48b','#8ee3bd','#d0b1ec','#fcaba2','#eee486','#a7dce1','#efafd4']
USER=Qt.ItemDataRole.UserRole


def load(text):
    return cantools.database.load_string(text,'dbc',strict=True) if text.strip() else cantools.database.Database()


def bits(signal):
    n=signal.start
    for _ in range(signal.length):
        yield n
        n=n+1 if signal.byte_order=='little_endian' else n-1 if n%8 else n+15


def number(value):
    if not value.strip():
        return None
    result=float(value)
    if not math.isfinite(result):
        raise ValueError('Expected a finite number')
    return result


def identifier(name):
    if not re.fullmatch('[A-Za-z_][A-Za-z_0-9]{0,31}',name):
        raise ValueError('Use 1–32 letters, numbers or underscores. Start with a letter or underscore.')
    return name


def fmt(value):
    return '' if value is None else str(value)


def grid(headings):
    table=QTableWidget(0,len(headings))
    table.setHorizontalHeaderLabels(headings)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(24)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.horizontalHeader().setSectionsMovable(True)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
    return table


def row(table,values,key=None):
    i=table.rowCount()
    table.insertRow(i)
    for j,value in enumerate(values):
        cell=QTableWidgetItem()
        cell.setData(Qt.ItemDataRole.DisplayRole,value if isinstance(value,(float,int)) else fmt(value))
        cell.setData(USER,key)
        table.setItem(i,j,cell)


def layout_grid(msg):
    table=grid([str(i) for i in reversed(range(8))])
    table.verticalHeader().show()
    table.setShowGrid(True)
    table.setRowCount(msg.length)
    table.setVerticalHeaderLabels([str(i) for i in range(msg.length)])
    table.verticalHeader().setDefaultSectionSize(39)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
    table.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
    for n in range(msg.length*8):
        item=QTableWidgetItem(str(n))
        item.setForeground(QColor('#939daa'))
        table.setItem(n//8,7-n%8,item)
    for i,sig in enumerate(msg.signals):
        for j,n in enumerate(bits(sig)):
            cell=table.item(n//8,7-n%8)
            if cell is None:
                continue
            label='LSB' if sig.byte_order=='little_endian' else 'MSB'
            if sig.length==1:
                label='Bit'
            name=(sig.name+'\n') if j==0 or n%8==(0 if sig.byte_order=='little_endian' else 7) else ''
            cell.setText(name+(label+' ' if j==0 else '')+str(n))
            names=(cell.data(USER) or [])+[sig.name]
            cell.setData(USER,names)
            cell.setToolTip(' / '.join(names))
            cell.setForeground(QColor('#102437'))
            cell.setBackground(QColor(COLORS[i%len(COLORS)]))
            if len(names)>1:
                cell.setText('Mux × '+str(len(names)))
    return table


def properties(db,kind,mi,si,values):
    name=identifier(values['Name'])
    if kind=='node':
        if any(n.name==name and i!=si for i,n in enumerate(db.nodes)):
            raise ValueError('Node already exists')
        if si<0:
            db.nodes.append(Node(name))
            obj=db.nodes[-1]
        else:
            obj=db.nodes[si]
            for m in db.messages:
                for refs in [m.senders]+[s.receivers for s in m.signals]:
                    refs[:]=[name if ref==obj.name else ref for ref in refs]
            obj.name=name
    elif kind=='message':
        fid=int(values['ID'],0)
        ext=values['Type'].endswith('Extended')
        dlc=int(values['DLC'])
        fd='FD' in values['Type']
        if not 0<=fid<(1<<(29 if ext else 11)) or dlc not in (list(range(9))+([12,16,20,24,32,48,64] if fd else [])):
            raise ValueError('Invalid CAN identifier or payload length for selected frame type')
        if any(i!=mi and (m.name==name or (m.frame_id,m.is_extended_frame)==(fid,ext)) for i,m in enumerate(db.messages)):
            raise ValueError('Duplicate message name or CAN ID')
        if mi<0:
            obj=Message(fid,name,dlc,[],is_extended_frame=ext,is_fd=fd)
            db.messages.append(obj)
        else:
            obj=db.messages[mi]
            obj.name=name
            obj.frame_id=fid
            obj.is_extended_frame=ext
            obj.is_fd=fd
            obj.length=dlc
        obj.cycle_time=int(values['Cycle time (ms)']) if values['Cycle time (ms)'] else None
        if obj.cycle_time is not None and obj.cycle_time<0:
            raise ValueError('Negative cycle time')
        obj.senders[:]=values['Transmitters'].replace(',',' ').split()
    else:
        msg=db.messages[mi]
        if msg.is_multiplexed() and si<0:
            raise ValueError('Add multiplexed signal assignments in DBC source')
        if any(s.name==name and i!=si for i,s in enumerate(msg.signals)):
            raise ValueError('Duplicate signal name')
        length=int(values['Length (bit)'])
        start=int(values['Start bit'])
        scale=number(values['Factor'])
        offset=number(values['Offset'])
        if not 1<=length<=64 or not 0<=start<msg.length*8 or not scale or offset is None:
            raise ValueError('Check bit range, nonzero factor and offset')
        if si<0:
            obj=Signal(name,start,length)
            msg.signals.append(obj)
        else:
            obj=msg.signals[si]
            if obj.is_multiplexer:
                for other in msg.signals:
                    if other.multiplexer_signal==obj.name:
                        other.multiplexer_signal=name
            for group in msg.signal_groups or []:
                group.signal_names[:]=[name if n==obj.name else n for n in group.signal_names]
        obj.name=name
        obj.start=start
        obj.length=length
        obj.byte_order='little_endian' if values['Byte order']=='Intel' else 'big_endian'
        obj.is_signed=values['Value type']=='Signed'
        floating=values['Value type']=='Float'
        if floating and length not in (32,64):
            raise ValueError('Float requires 32 or 64 bits')
        choices={}
        for line in values['Value descriptions'].splitlines():
            if line.strip():
                key,label=line.split('=',1)
                choices[int(key.strip(),0)]=label.strip()
        if not obj.choices or {k:str(v) for k,v in obj.choices.items()}!=choices:
            obj.conversion=BaseConversion.factory(scale,offset,choices or None,floating)
        else:
            obj.conversion=BaseConversion.factory(scale,offset,obj.choices,floating)
        obj.minimum=number(values['Minimum'])
        obj.maximum=number(values['Maximum'])
        if obj.minimum is not None and obj.maximum is not None and obj.minimum>obj.maximum:
            raise ValueError('Minimum exceeds maximum')
        obj.unit=values['Unit']
        obj.receivers[:]=values['Receivers'].replace(',',' ').split()
        msg.refresh(strict=True)
    if obj.comment!=values['Comment']:
        obj.comment=values['Comment'] or None
    if kind!='node':
        refs=obj.senders if kind=='message' else obj.receivers
        for node in refs:
            if node not in [n.name for n in db.nodes]:
                db.nodes.append(Node(identifier(node)))
    db.refresh()
    result=db.as_dbc_string()
    load(result)
    return result


class Properties(QDialog):
    def __init__(self,parent,kind,mi=-1,si=-1,preset=None):
        super().__init__(parent)
        self.kind,self.mi,self.si=kind,mi,si
        self.result_text=None
        self.fields={}
        self.resize(830 if kind=='message' else 645,515)
        stack=QVBoxLayout(self)
        self.tabs=QTabWidget()
        stack.addWidget(self.tabs)
        definition=QWidget()
        form=QFormLayout(definition)
        self.tabs.addTab(definition,'Definition')
        db=parent.db
        msg=db.messages[mi] if mi>=0 else None
        obj=msg if kind=='message' else db.nodes[si] if kind=='node' and si>=0 else msg.signals[si] if kind=='signal' and si>=0 else None
        self.setWindowTitle(kind.title()+'   •   '+(obj.name if obj else 'New '+kind))
        def field(label,value,options=None,container=form):
            box=QComboBox() if options else QLineEdit()
            if options:
                box.addItems(options)
                box.setCurrentText(value)
            else:
                box.setText(fmt(value))
            container.addRow(label,box)
            self.fields[label]=box
        def notes(label,text):
            box=QPlainTextEdit(text or '')
            self.tabs.addTab(box,label)
            self.fields[label]=box
        field('Name',obj.name if obj else '')
        if kind=='message':
            types=['CAN Standard','CAN Extended','CAN FD Standard','CAN FD Extended']
            field('Type',types[(2*msg.is_fd+msg.is_extended_frame) if msg else 0],types)
            field('ID',hex(msg.frame_id) if msg else '0x0')
            field('DLC',msg.length if msg else 8)
            field('Cycle time (ms)',msg.cycle_time if msg else '')
            if msg:
                signals=grid(['Name','Start bit','Length','Byte order','Unit'])
                for s in msg.signals:
                    row(signals,[s.name,s.start,s.length,s.byte_order,s.unit])
                signals.resizeColumnsToContents()
                self.tabs.addTab(signals,'Signals')
            notes('Transmitters',', '.join(msg.senders) if msg else '')
            if msg:
                receivers=QPlainTextEdit('\n'.join(sorted(msg.receivers)))
                receivers.setReadOnly(True)
                self.tabs.addTab(receivers,'Receivers')
                panel=QWidget()
                split=QHBoxLayout(panel)
                self.map=layout_grid(msg)
                self.map.cellDoubleClicked.connect(self.map_edit)
                self.legend=grid(['Signal','Start'])
                self.legend.setMaximumWidth(205)
                for j,s in enumerate(msg.signals):
                    row(self.legend,[s.name,s.start])
                    self.legend.item(j,0).setBackground(QColor(COLORS[j%len(COLORS)]))
                self.legend.setColumnWidth(0,144)
                self.legend.setColumnWidth(1,48)
                self.legend.cellClicked.connect(self.highlight)
                self.legend.cellDoubleClicked.connect(lambda j,c:self.jump(j))
                split.addWidget(self.legend)
                split.addWidget(self.map)
                self.layoutTab=self.tabs.addTab(panel,'Layout')
                self.resize(1060,550)
                signals.cellDoubleClicked.connect(lambda j,c:self.jump(j))
        if kind=='signal':
            p=preset or {}
            form.addRow('Message',QLabel(msg.name+'   •   '+hex(msg.frame_id)))
            if obj and (obj.is_multiplexer or obj.multiplexer_signal):
                form.addRow('Multiplexing',QLabel('Selector' if obj.is_multiplexer else f'{obj.multiplexer_signal} = {obj.multiplexer_ids}'))
            field('Start bit',obj.start if obj else p.get('start',0))
            field('Length (bit)',obj.length if obj else p.get('length',8))
            big=obj.byte_order=='big_endian' if obj else p.get('big')
            field('Byte order','Motorola' if big else 'Intel',['Intel','Motorola'])
            signed=obj.is_signed if obj else p.get('signed')
            field('Value type','Float' if obj and obj.is_float else 'Signed' if signed else 'Unsigned',['Unsigned','Signed','Float'])
            for label,attr,default in [('Factor','scale',1),('Offset','offset',0),('Minimum','minimum',''),('Maximum','maximum',''),('Unit','unit','')]:
                field(label,getattr(obj,attr,default))
            calc=QPushButton('Calculate minimum and maximum')
            calc.clicked.connect(self.limits)
            form.addRow(calc)
            assigned=grid(['Message','ID','Start bit','Length','Transmitter'])
            row(assigned,[msg.name,hex(msg.frame_id),obj.start if obj else p.get('start',0),obj.length if obj else p.get('length',8),', '.join(msg.senders)])
            assigned.resizeColumnsToContents()
            self.tabs.addTab(assigned,'Messages')
            notes('Receivers',', '.join(obj.receivers) if obj else '')
            notes('Value descriptions','\n'.join(f'{k} = {v}' for k,v in (obj.choices or {}).items()) if obj else '')
            self.fields['Value descriptions'].setPlaceholderText('One raw value per line, e.g. 0 = Off')
        attrs=grid(['Attribute','Value'])
        if obj and obj.dbc:
            for key,attr in obj.dbc.attributes.items():
                row(attrs,[key,attr.value])
        attrs.resizeColumnsToContents()
        self.tabs.addTab(attrs,'Attributes')
        notes('Comment',obj.comment if obj else '')
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        self.initial=self.values()
        self.jump_target=None
        buttons.accepted.connect(self.commit)
        buttons.rejected.connect(self.reject)
        stack.addWidget(buttons)

    def limits(self):
        try:
            d=self.values()
            n=int(d['Length (bit)'])
            if not 1<=n<=64 or d['Value type']=='Float':
                raise ValueError('Select a 1–64 bit integer')
            low=-(1<<(n-1)) if d['Value type']=='Signed' else 0
            scale,offset=float(d['Factor']),float(d['Offset'])
            a,b=sorted((low*scale+offset,(low+(1<<n)-1)*scale+offset))
            self.fields['Minimum'].setText(str(a))
            self.fields['Maximum'].setText(str(b))
        except ValueError as exc:
            QMessageBox.warning(self,'Range',str(exc))

    def highlight(self,j,_):
        self.map.clearSelection()
        for n in bits(self.parent().db.messages[self.mi].signals[j]):
            self.map.item(n//8,7-n%8).setSelected(True)

    def map_edit(self,r,c):
        names=self.map.item(r,c).data(USER) or []
        if len(names)>1:
            QMessageBox.information(self,'Multiplexed signals','Use the signal list or Source to inspect this shared bit.')
            return
        if names:
            self.jump(next(i for i,s in enumerate(self.parent().db.messages[self.mi].signals) if s.name==names[0]))
        else:
            self.jump(-1,dict(start=r*8+7-c,length=1))

    def jump(self,j,preset=None):
        if self.initial!=self.values():
            QMessageBox.information(self,'Message properties','Apply message edits with OK before opening a signal.')
            return
        self.jump_target=(j,preset)
        self.reject()

    def values(self):
        return {k:v.currentText() if isinstance(v,QComboBox) else v.toPlainText() if isinstance(v,QPlainTextEdit) else v.text().strip() for k,v in self.fields.items()}

    def commit(self):
        values=self.values()
        if self.initial==values:
            self.reject()
            return
        try:
            self.result_text=properties(load(self.parent().text),self.kind,self.mi,self.si,values)
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self,'Definition rejected',str(exc))


class DatabaseWindow(QMainWindow):
    def __init__(self,projects):
        super().__init__()
        self.projects=projects
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose,False)
        self.setStyleSheet(STYLE)
        self.resize(1150,700)
        self.undo_stack=[]
        self.redo_stack=[]
        self.hex=True
        self.saved=self.text=projects.read_db()
        try:
            self.db=load(self.text)
        except Exception:
            self.db=load('')
            QTimer.singleShot(0,self.source)
        self.menuBar().setNativeMenuBar(False)
        self.setWindowIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DriveNetIcon))
        toolbar=self.addToolBar('Database')
        toolbar.setMovable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        toolbar.setIconSize(toolbar.iconSize().boundedTo(toolbar.iconSize()*0.75))
        file=self.menuBar().addMenu('&File')
        edit=self.menuBar().addMenu('&Edit')
        view=self.menuBar().addMenu('&View')
        def action(menu,title,fn,shortcut='',icon='',show=True):
            a=QAction(title,self)
            a.triggered.connect(lambda checked=False:fn())
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            if icon:
                a.setIcon(self.style().standardIcon(getattr(QStyle.StandardPixmap,'SP_'+icon)))
            menu.addAction(a)
            if show:
                toolbar.addAction(a)
            return a
        action(file,'New',lambda:self.replace(''),'Ctrl+N','FileIcon',False)
        action(file,'Open',self.open_file,'Ctrl+O','DialogOpenButton')
        action(file,'Save',self.save,'Ctrl+S','DialogSaveButton')
        action(file,'Export…',self.export,'Ctrl+Shift+S',show=False)
        action(file,'Close',self.close,'Ctrl+W',show=False)
        toolbar.addSeparator()
        self.undo=action(edit,'Undo',lambda:self.history(False),'Ctrl+Z','ArrowBack')
        self.redo=action(edit,'Redo',lambda:self.history(True),'Ctrl+Shift+Z','ArrowForward')
        toolbar.addSeparator()
        action(edit,'Node',lambda:self.edit('node'),icon='ComputerIcon')
        action(edit,'Message',lambda:self.edit('message'),'Ctrl+M','FileIcon')
        action(edit,'Signal',self.new_signal,'Ctrl+Shift+N','ArrowRight')
        self.props=action(edit,'Properties',self.properties,'Alt+Return')
        self.remove=action(edit,'Delete',self.delete,'Delete',show=False)
        toolbar.addSeparator()
        self.layoutAction=action(view,'Layout',self.layout_view,'Ctrl+L')
        action(view,'Hex / Dec',self.toggle)
        action(view,'Source',self.source,'Ctrl+E')
        self.search=QLineEdit()
        self.search.setPlaceholderText('Find name, ID or unit')
        self.search.setMaximumWidth(230)
        self.search.textChanged.connect(self.filter)
        toolbar.addSeparator()
        toolbar.addWidget(self.search)
        action(edit,'Find',self.search.setFocus,'Ctrl+F',show=False)
        split=QSplitter()
        self.setCentralWidget(split)
        self.tree=QTreeWidget()
        self.tree.setHeaderLabel('Database objects')
        self.tree.setIndentation(17)
        self.tree.currentItemChanged.connect(self.show_page)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.tree_menu)
        self.tree.itemDoubleClicked.connect(self.tree_edit)
        split.addWidget(self.tree)
        self.table=grid([])
        self.table.cellDoubleClicked.connect(lambda *_:self.properties())
        self.table.itemSelectionChanged.connect(self.selection)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.menu)
        split.addWidget(self.table)
        split.setSizes([275,875])
        self.rebuild()

    def tree_menu(self,point):
        item=self.tree.itemAt(point)
        if not item:
            return
        self.tree.setCurrentItem(item)
        self.table.clearSelection()
        self.selection()
        kind,mi,_=self.selected()
        menu=QMenu(self)
        if mi>=0 or kind=='messages':
            menu.addAction('New message',lambda:self.edit('message'))
        if mi>=0:
            menu.addAction('New signal',self.new_signal)
        if kind in ('node','nodes'):
            menu.addAction('New node',lambda:self.edit('node'))
        if self.props.isEnabled():
            menu.addAction(self.props)
            if mi>=0:
                menu.addAction(self.layoutAction)
            menu.addAction(self.remove)
        if menu.actions():
            menu.exec(self.tree.viewport().mapToGlobal(point))

    def menu(self,point):
        menu=QMenu(self)
        for a in (self.props,self.layoutAction,self.remove):
            menu.addAction(a)
        menu.exec(self.table.viewport().mapToGlobal(point))

    def update_title(self):
        self.setWindowTitle('CANlab Database Editor   —   '+self.projects.current+'/active.dbc'+(' *' if self.text!=self.saved else '')+'   —   [Overall View]')
        self.undo.setEnabled(bool(self.undo_stack))
        self.redo.setEnabled(bool(self.redo_stack))

    def ident(self,msg):
        return (f'0x{msg.frame_id:0{8 if msg.is_extended_frame else 3}X}' if self.hex else str(msg.frame_id))

    def rebuild(self,focus=('messages',-1,-1)):
        self.update_title()
        self.tree.blockSignals(True)
        self.tree.clear()
        items={}
        def branch(parent,title,key,icon='DirIcon'):
            item=QTreeWidgetItem(parent,[title])
            item.setData(0,USER,key)
            item.setIcon(0,self.style().standardIcon(getattr(QStyle.StandardPixmap,'SP_'+icon)))
            items[key]=item
            return item
        net=branch(self.tree,'Networks',('net',-1,-1))
        branch(net,self.projects.current,('network',-1,-1),'DriveNetIcon')
        nodes=branch(self.tree,'Network nodes',('nodes',-1,-1))
        for i,node in enumerate(self.db.nodes):
            n=branch(nodes,node.name,('node',-1,i),'ComputerIcon')
            for label,kind in [('Tx Messages','tx'),('Rx Messages','rx'),('Mapped Tx Signals','txsig'),('Mapped Rx Signals','rxsig')]:
                branch(n,label,(kind,-1,i))
        messages=branch(self.tree,'Messages',('messages',-1,-1))
        signals=branch(self.tree,'Signals',('signals',-1,-1))
        for i,m in enumerate(self.db.messages):
            entry=branch(messages,f'{m.name} ({self.ident(m)})',('message',i,-1),'FileIcon')
            for j,s in enumerate(m.signals):
                branch(entry,s.name,('signal',i,j),'ArrowRight')
                branch(signals,s.name,('global',i,j),'ArrowRight')
        branch(self.tree,'Value tables',('values',-1,-1))
        branch(self.tree,'Attribute definitions',('attrs',-1,-1))
        messages.setExpanded(True)
        self.tree.blockSignals(False)
        self.tree.setCurrentItem(items.get(focus,messages))

    def show_page(self,item,*_):
        if not item:
            return
        kind,mi,si=item.data(0,USER)
        self.page=(kind,mi,si)
        self.table.clearSelection()
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        self.search.clear()
        def header(*cols):
            self.table.setColumnCount(len(cols))
            self.table.setHorizontalHeaderLabels(cols)
        db=self.db
        if kind.startswith('node'):
            header('Network node','Tx messages','Rx messages','Comment')
            for j,n in enumerate(db.nodes):
                if si<0 or si==j:
                    row(self.table,[n.name,sum(n.name in m.senders for m in db.messages),sum(n.name in m.receivers for m in db.messages),n.comment],('node',-1,j))
        elif kind=='attrs':
            header('Name','Object type','Type','Default')
            if db.dbc:
                for name,a in db.dbc.attribute_definitions.items():
                    row(self.table,[name,a.kind,a.type_name,a.default_value])
        elif kind=='values':
            header('Table','Value','Description')
            if db.dbc:
                for name,table in db.dbc.value_tables.items():
                    for val,desc in table.items():
                        row(self.table,[name,val,desc])
        elif kind in ('net','network'):
            header('Network','Nodes','Messages','Signals')
            row(self.table,[self.projects.current,len(db.nodes),len(db.messages),sum(len(m.signals) for m in db.messages)])
        else:
            by_msg=kind in ('messages','tx','rx')
            if by_msg:
                header('Message','ID','DLC','Type','Cycle (ms)','Transmitter','Signals','Comment')
            else:
                header('Signal','Message','Start bit','Length','Byte order','Value type','Factor','Offset','Min','Max','Unit','Receivers','Comment')
            node=db.nodes[si].name if kind in ('tx','rx','txsig','rxsig') else None
            for i,m in enumerate(db.messages):
                if mi>=0 and i!=mi:
                    continue
                if kind.startswith('tx') and node not in m.senders or kind.startswith('rx') and node not in m.receivers:
                    continue
                if by_msg:
                    row(self.table,[m.name,self.ident(m) if self.hex else m.frame_id,m.length,
                                    ('FD ' if m.is_fd else '')+('Extended' if m.is_extended_frame else 'Standard'),
                                    m.cycle_time,', '.join(m.senders),len(m.signals),m.comment],('message',i,-1))
                    continue
                for j,s in enumerate(m.signals):
                    if kind in ('signal','global') and j!=si or kind=='rxsig' and node not in s.receivers:
                        continue
                    row(self.table,[s.name,m.name,s.start,s.length,'Intel' if s.byte_order=='little_endian' else 'Motorola',
                                    'Float' if s.is_float else 'Signed' if s.is_signed else 'Unsigned',s.scale,s.offset,
                                    s.minimum,s.maximum,s.unit,', '.join(s.receivers),s.comment],('signal',i,j))
        self.table.resizeColumnsToContents()
        for i in range(self.table.columnCount()):
            self.table.setColumnWidth(i,min(340,max(70,self.table.columnWidth(i)+12)))
        self.table.setSortingEnabled(True)
        self.table.sortItems(0,Qt.SortOrder.AscendingOrder)
        self.filter('')
        self.selection()

    def selection(self):
        kind,mi,_=self.selected()
        self.props.setEnabled(kind in ('message','signal','node'))
        self.remove.setEnabled(self.props.isEnabled())
        self.layoutAction.setEnabled(mi>=0)

    def selected(self):
        picks=self.table.selectedItems()
        if picks and picks[0].data(USER):
            return picks[0].data(USER)
        kind,i,j=self.page
        return ('signal' if kind=='global' else kind,i,j)

    def filter(self,text):
        count=0
        for i in range(self.table.rowCount()):
            match=not text or any(text.casefold() in self.table.item(i,j).text().casefold() for j in range(self.table.columnCount()))
            self.table.setRowHidden(i,not match)
            count+=int(match)
        self.statusBar().showMessage(f'{count} objects     |     {len(self.db.messages)} messages     |     {sum(len(m.signals) for m in self.db.messages)} signals     |     Double-click to edit')
        if text:
            self.table.clearSelection()

    def toggle(self):
        self.hex=not self.hex
        self.rebuild(self.page)

    def tree_edit(self,item,*_):
        kind,i,j=item.data(0,USER)
        if kind in ('message','signal','node','global'):
            self.edit('signal' if kind=='global' else kind,i,j)

    def properties(self):
        if self.props.isEnabled():
            self.edit(*self.selected())

    def layout_view(self):
        mi=self.selected()[1]
        if mi>=0:
            self.edit('message',mi,layout=True)

    def new_signal(self):
        mi=self.selected()[1]
        if mi<0:
            QMessageBox.information(self,'New signal','Select or create a message first.')
            return
        self.edit('signal',mi)

    def edit(self,kind,mi=-1,si=-1,layout=False,preset=None):
        dialog=Properties(self,kind,mi,si,preset)
        if layout:
            dialog.tabs.setCurrentIndex(dialog.layoutTab)
        if dialog.exec():
            if kind=='message' and mi<0:
                mi=len(self.db.messages)
            self.apply(dialog.result_text,('message',mi,-1) if mi>=0 else ('nodes',-1,-1))
            return True
        if dialog.jump_target:
            j,p=dialog.jump_target
            return self.edit('signal',mi,j,preset=p)
        return False

    def candidate(self,hit):
        p=candidate_fields(hit)
        mi=next((i for i,m in enumerate(self.db.messages) if self.ident_hex(m)==p['ident']),-1)
        if mi<0:
            dlg=Properties(self,'message')
            dlg.fields['ID'].setText('0x'+p['ident'])
            dlg.fields['Name'].setText('Frame_'+p['ident'])
            dlg.fields['Type'].setCurrentIndex(int(len(p['ident'])==8))
            if not dlg.exec():
                return
            mi=len(self.db.messages)
            self.apply(dlg.result_text,('message',mi,-1))
        self.edit('signal',mi,preset=p)

    @staticmethod
    def ident_hex(m):
        return format(m.frame_id,'08X' if m.is_extended_frame else '03X')

    def delete(self):
        kind,i,j=self.selected()
        if kind not in ('message','signal','node'):
            return
        if QMessageBox.question(self,'Delete','Remove the selected '+kind+' from the draft?')!=QMessageBox.StandardButton.Yes:
            return
        db=load(self.text)
        try:
            if kind=='node':
                node=db.nodes[j]
                if any(node.name in m.senders or node.name in m.receivers for m in db.messages):
                    raise ValueError('Remove the node from its messages and signals first.')
                db.nodes.pop(j)
            elif kind=='message':
                db.messages.pop(i)
            else:
                msg=db.messages[i]
                if msg.is_multiplexed() or msg.signal_groups:
                    raise ValueError('Use Source to edit multiplexed or grouped signals.')
                msg.signals.pop(j)
                msg.refresh()
            db.refresh()
            self.apply(db.as_dbc_string())
        except Exception as exc:
            QMessageBox.warning(self,'Cannot remove object',str(exc))

    def apply(self,text,focus=('messages',-1,-1)):
        db=load(text)
        self.undo_stack=(self.undo_stack+[self.text])[-30:]
        self.redo_stack.clear()
        self.text,self.db=text,db
        self.rebuild(focus)

    def history(self,redo):
        src,dest=(self.redo_stack,self.undo_stack) if redo else (self.undo_stack,self.redo_stack)
        if src:
            try:
                db=load(src[-1])
            except Exception as exc:
                QMessageBox.warning(self,'Invalid previous text',str(exc))
                return
            dest.append(self.text)
            self.text,self.db=src.pop(),db
            self.rebuild()

    def replace(self,text):
        try:
            self.apply(text)
        except Exception as exc:
            QMessageBox.warning(self,'Cannot load DBC',str(exc))

    def open_file(self):
        path=QFileDialog.getOpenFileName(self,'Import DBC into current project',str(self.projects.lab.root),'Database (*.dbc)')[0]
        if path:
            try:
                self.replace(Path(path).read_text(encoding='cp1252'))
            except Exception as exc:
                QMessageBox.warning(self,'Cannot import',str(exc))

    def save(self):
        try:
            result=self.projects.save_db(self.text)
            self.saved=self.text
            self.update_title()
            self.statusBar().showMessage(result)
            return True
        except Exception as exc:
            QMessageBox.warning(self,'Save failed',str(exc))
            return False

    def export(self):
        path=QFileDialog.getSaveFileName(self,'Export DBC','export.dbc','Database (*.dbc)')[0]
        if path:
            try:
                if Path(path).resolve()==(self.projects.lab.root/'active.dbc').resolve():
                    self.save()
                else:
                    Path(path).write_bytes(self.text.encode('cp1252'))
            except Exception as exc:
                QMessageBox.warning(self,'Export failed',str(exc))

    def source(self):
        dlg=QDialog(self)
        dlg.setWindowTitle('DBC source')
        dlg.resize(940,610)
        layout=QVBoxLayout(dlg)
        text=QPlainTextEdit(self.text)
        text.setStyleSheet('font-family:monospace')
        layout.addWidget(text)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        def validate():
            try:
                self.apply(text.toPlainText())
                dlg.accept()
            except Exception as exc:
                QMessageBox.warning(dlg,'Invalid DBC',str(exc))
        buttons.accepted.connect(validate)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        dlg.exec()

    def closeEvent(self,event):
        if self.text!=self.saved:
            b=QMessageBox.StandardButton
            answer=QMessageBox.question(self,'Unsaved database','Save changes to the project database?',b.Save|b.Discard|b.Cancel)
            if answer==b.Cancel or (answer==b.Save and not self.save()):
                event.ignore()
                return
        event.accept()
