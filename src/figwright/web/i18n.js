/* Chinese and English wording for the interface. Keys match data-i / data-i-ph in index.html. */

export const STRINGS = {
  zh: {
    'tab.draw': '画图', 'tab.plot': '数据图', 'tab.image': '图片工坊', 'tab.projects': '项目', 'tab.settings': '设置',
    'nav.label': '工作区', 'nav.skip': '跳到工作区',
    'panel.label': '工作区面板', 'panel.canvas': '工作区', 'panel.tools': '工具', 'panel.inspect': '检查器',
    'aside.drawTools': '画图工具', 'aside.drawInspect': '画图属性与图层',
    'aside.plotData': '图表数据', 'aside.plotInspect': '图表设置与统计',
    'aside.imageTools': '图片处理工具',
    'toast.dismiss': '关闭错误提示',
    'flag.offline': '离线模式',
    'flag.offline.title': '还没有接模型，现在用内置规则排版。到“设置”里填一个密钥就能用上 AI。',
    'draw.make': '生成图稿', 'draw.go': '生成', 'draw.example': '填入示例',
    'draw.canvas': '图稿画布', 'draw.appearance': '画布选项',
    'draw.new': '新建图稿', 'draw.saveCopy': '另存项目', 'draw.sourceClear': '移除资料',
    'draw.empty': '新建一张图稿', 'draw.empty.hint': '从模板开始，或用工具栏在画布上添加形状和文字。',
    'draw.openExample': '打开流程模板',
    'tool.select': '选择 (V)', 'tool.connect': '连线 (C)', 'tool.text': '文字 (T)', 'tool.note': '批注 (N)',
    'tool.undo': '撤销 (Ctrl+Z)', 'tool.redo': '重做 (Ctrl+Shift+Z)',
    'tool.zoomIn': '放大', 'tool.zoomOut': '缩小', 'tool.fit': '适应窗口',
    'field.prompt': '图稿描述', 'field.illustration': '插画描述', 'field.instruction': '修改指令',
    'field.kind': '图的种类', 'field.quality': '生成质量', 'field.illStyle': '插画样式',
    'field.shape': '添加形状', 'field.icon': '添加图标', 'field.theme': '图稿风格',
    'styles.open': '风格', 'styles.follow': '跟随图稿风格', 'styles.plot': '数据图风格',
    'styles.hint': '预览不会改动原稿。应用后可撤销。',
    'styles.plotHint': '应用后会使用主题配色并清除逐项调色。取消可保留当前配色。',
    'field.cvd': '色觉模拟', 'field.sheet': '工作表', 'field.tablePaste': '表格内容',
    'field.plotAsk': '图表修改指令', 'field.redraw': '重绘指令', 'field.inlineText': '画布文字编辑',
    'align.left': '左对齐', 'align.center': '水平居中', 'align.right': '右对齐',
    'valign.top': '顶部对齐', 'valign.middle': '垂直居中', 'valign.bottom': '底部对齐',
    'prop.bold': '粗体', 'prop.italic': '斜体', 'prop.rotateReset': '重置旋转角度',
    'prop.x': 'X 坐标', 'prop.y': 'Y 坐标', 'prop.w': '宽度', 'prop.h': '高度',
    'prop.fromSide': '起始边', 'prop.toSide': '终止边',
    'prop.canvasWidth': '画布宽度', 'prop.canvasHeight': '画布高度',
    'color.swatch': '{label}颜色 {color}', 'color.none': '{label}无颜色',
    'layer.visible': '显示图层：{name}', 'layer.hide': '隐藏 {name}', 'layer.lock': '锁定图层：{name}', 'layer.edge': '连线',
    'role.provider': '{role}接口', 'role.model': '{role}名称',
    'provider.keyFor': '{provider}密钥', 'provider.urlFor': '{provider}接口地址',
    'draw.prompt.ph': '描述你要的图，例如：样本采集 → DNA 提取 → 质检，如果合格则建库测序，否则重新提取 → 数据分析',
    'draw.source': '读入资料', 'draw.sketch': '草图转图', 'draw.import': '打开文件',
    'draw.templates': '模板', 'draw.illustrate': 'AI 插画', 'draw.ill.go': '画',
    'draw.ill.ph': '一个线粒体的示意图，扁平风格',
    'draw.chat': '对话修改', 'draw.refine': '修改', 'draw.refine.help': '离线编辑指令',
    'draw.chat.ph': '例如：把质检那个框改成橙色；在测序后面加一步 比对',
    'draw.props': '属性', 'draw.layers': '图层', 'draw.connect': '连接节点', 'draw.tidy': '整理版面', 'draw.polish': 'AI 润色',
    'connect.from': '起点', 'connect.to': '终点', 'connect.fromSide': '起点边', 'connect.toSide': '终点边',
    'connect.go': '连接', 'connect.side.auto': '自动', 'connect.side.top': '上', 'connect.side.right': '右', 'connect.side.bottom': '下', 'connect.side.left': '左',
    'connect.pickTarget': '已选起点「{name}」，点击目标节点完成连线（按 Esc 取消）',
    'draw.save': '存档', 'draw.export': '导出', 'draw.lock': '锁定样式', 'draw.notes': '显示批注',
    'plot.data': '数据', 'plot.open': '打开表格', 'plot.paste': '粘贴', 'plot.ask': '一句话改图', 'plot.ask.go': '改',
    'plot.paste.ph': '直接粘贴几列数据，用逗号或制表符分隔',
    'plot.ask.ph': '例如：改成箱线图，加显著性标记，纵轴改成对数',
    'plot.spec': '图形设置', 'plot.stats': '统计',
    'plot.empty': '从表格生成图表', 'plot.empty.hint': '上传 CSV 或 Excel 文件，或直接粘贴数据。',
    'image.open': '打开图片', 'image.choose': '选择照片、扫描件或截图', 'image.clean': '清理',
    'image.hint': '胶图、显微照片、手绘草图都行。处理都在你自己的电脑上完成。',
    'image.apply': '处理', 'image.reset': '还原', 'image.vector': '转矢量', 'image.colors': '颜色数',
    'image.detail': '细节', 'image.split': '每块一个形状', 'image.vgo': '描成矢量',
    'image.redraw': '局部重绘', 'image.redraw.hint': '在图上拖一个框，或使用下方坐标与预设，写一句要改成什么。',
    'image.redraw.ph': '例如：把这块背景换成浅灰', 'image.redraw.go': '重绘选中区域',
    'image.preview': '图片预览，可用方向键微调重绘区域',
    'image.region': '重绘区域（像素）', 'image.region.x': 'X', 'image.region.y': 'Y', 'image.region.w': '宽', 'image.region.h': '高',
    'image.region.full': '整张图', 'image.region.center': '居中 50%', 'image.region.clear': '清除区域',
    'image.region.need': '先选择重绘区域（拖动框选、选预设或输入坐标）',
    'image.tocanvas': '放到画布', 'image.download': '下载',
    'image.empty': '打开要处理的图片', 'image.empty.hint': '裁切、清理和转成矢量都在本机服务上处理。',
    'proj.title': '项目', 'proj.refresh': '刷新', 'proj.versions': '历史版本',
    'set.roles': '模型分工', 'set.providers': '接口与密钥', 'set.house': '统一样式',
    'set.roles.hint': '不填也能用：离线模式用内置规则排版，只是不会动脑子。',
    'set.keys.hint': '密钥只存在这台电脑的 ~/.figwright/config.json 里，界面上永远只回显遮挡后的片段。',
    'set.house.hint': '锁定后，新生成的图都沿用同一套字体、线宽和圆角，一篇论文里的图就不会各长各的。',
    'busy.cancel': '取消',
    'role.text': '文字模型', 'role.vision': '看图模型', 'role.image': '出图模型',
    'role.text.hint': '负责把你的描述变成图的结构，也负责对话修改。',
    'role.vision.hint': '负责看草图、看渲染结果挑毛病。留空就用文字模型。',
    'role.image.hint': '负责 AI 插画和局部重绘。',
    'provider.none': '不使用', 'provider.model': '模型', 'provider.list': '列出模型', 'provider.test': '测试',
    'provider.key': '密钥', 'provider.key.set': '已保存', 'provider.key.env': '来自环境变量',
    'provider.save': '保存', 'provider.clear': '清除', 'provider.url': '接口地址',
    'export.title': '导出', 'export.format': '格式', 'export.size': '尺寸', 'export.dpi': '分辨率',
    'export.transparent': '透明背景', 'export.notes': '包含批注', 'export.go': '导出', 'export.print': '打印成矢量 PDF',
    'export.disclosure': '附上 AI 使用声明', 'export.record': '同时生成制作记录',
    'cancel': '取消', 'close': '关闭', 'ok': '好',
    'delete': '删除', 'open': '打开', 'rename': '重命名', 'duplicate': '复制', 'restore': '恢复',
    'untitled': '未命名',
    'err.network': '连不上本机服务，可能已经关掉了。',
    'saved': '已保存', 'copied': '已复制',
    'conflict': '这个项目在别处被改过了。要覆盖，还是先看看那一版？',
    'conflict.overwrite': '用我这版覆盖', 'conflict.reload': '读取那一版',
    'nothing.selected': '先选中一个对象',
    'confirm.delete': '删掉「{name}」？删了就找不回来了。',
    'cmd.title': '命令面板', 'cmd.button': '搜索', 'cmd.placeholder': '搜索操作、模板、图标、风格', 'cmd.none': '没有匹配的命令。换个词试试，中英文都可以。',
    'cmd.actions': '操作', 'cmd.go': '切换到', 'cmd.describe': '用文字描述一张图', 'cmd.openFigure': '打开图稿或图片', 'cmd.openTable': '打开表格画数据图',
    'cmd.save': '存档', 'cmd.export': '导出图稿', 'cmd.crop': '画布裁到内容大小', 'cmd.actual': '按印刷大小显示', 'cmd.rulers': '显示或隐藏标尺',
    'cmd.appearance': '外观与语言', 'cmd.unavailable': '现在还不能用这个操作',
    'keys.title': '键盘快捷键', 'keys.general': '通用', 'keys.canvas': '画布工具', 'keys.objects': '编辑对象', 'keys.view': '视图',
    'keys.palette': '打开命令面板', 'keys.sheet': '显示这张快捷键表', 'keys.save': '存档', 'keys.export': '导出',
    'keys.select': '选择', 'keys.connect': '连线', 'keys.text': '添加文字', 'keys.note': '添加批注', 'keys.edit': '编辑所选文字', 'keys.rulers': '显示或隐藏标尺',
    'keys.undo': '撤销', 'keys.redo': '重做', 'keys.duplicate': '复制一份', 'keys.all': '全选', 'keys.group': '编组', 'keys.ungroup': '取消编组',
    'keys.delete': '删除', 'keys.nudge': '微调位置，按住 Shift 走大步', 'keys.zoom': '缩放', 'keys.pan': '平移画布', 'keys.wheel': '滚轮', 'keys.drag': '拖动',
    'dock.left': '显示或隐藏左侧面板', 'dock.right': '显示或隐藏右侧面板', 'tool.rail': '绘图工具',
    'pane.make': '开始', 'pane.illustrate': '插画', 'pane.chat': '对话', 'pane.canvas': '画布',
    'draw.chat.lead': '写一句话，说清楚要改哪里、改成什么。',
    'cmd.panels': '显示或隐藏两侧面板', 'keys.panels': '显示或隐藏两侧面板',
    'appearance.title': '外观', 'appearance.mode': '明暗', 'appearance.backdrop': '背景', 'appearance.solid': '减少透明效果',
    'backdrop.space': '深空', 'backdrop.graphite': '石墨', 'backdrop.abyss': '深海', 'backdrop.starry': '星空',
    'backdrop.nebula': '星云', 'backdrop.blueprint': '蓝图', 'backdrop.sunset': '落日',
    'backdrop.lab': '实验室白', 'backdrop.rice': '宣纸', 'backdrop.sand': '细沙', 'backdrop.mist': '青雾',
    'backdrop.mountain': '远山', 'backdrop.salt': '海盐', 'backdrop.dawn': '晨光',
    'appearance.system': '跟随系统', 'appearance.light': '浅色', 'appearance.dark': '深色',
    'print.width': '印刷宽度', 'print.min': '最小字 {pt} pt', 'print.low': '最小字 {pt} pt，偏小', 'print.minHint': '按这个宽度印出来，最小的字有这么大',
    'print.lowHint': '按这个宽度印出来，有 {n} 处文字小于 {limit} pt，多数期刊不收', 'print.actual': '按印刷大小显示', 'print.actual.done': '现在屏幕上的大小约等于印出来的大小',
    'print.tall': '比期刊一页能放的高度（{limit} mm）还高，换窄一点的宽度，或拆成几张图', 'layer.empty': '无文字',
    'ruler.hint': '图印出来的尺寸，红线是期刊的栏宽', 'ruler.show': '显示标尺',
    'draft.found': '找到没存档的「{title}」，最后修改于{when}', 'draft.restore': '恢复', 'draft.discard': '不要了', 'draft.restored': '已恢复上次没存档的图稿',
    'drop.title': '松手就打开', 'drop.table': 'CSV、Excel：画数据图', 'drop.figure': 'Figwright 工程、SVG：继续编辑', 'drop.picture': '图片：放上画布，或在图片工坊处理', 'drop.source': 'PDF、Word、文本：当作资料读入',
    'drop.unknown': '打不开「{name}」。支持表格、图稿、图片，以及 PDF、Word 和文本资料。',
    'prisma.hint': '填你自己的数字。能推算的会自动算出来，灰色数字就是推算值。', 'prisma.source': '数据库名称', 'prisma.reason': '排除原因',
    'prisma.addSource': '添加数据库', 'prisma.addReason': '添加原因', 'prisma.remove': '删除', 'prisma.derived': '推算 {n}',
    'prisma.adds': '数字前后对得上。', 'prisma.clear': '清空示例数字', 'prisma.draw': '画流程图',
  },
  en: {
    'tab.draw': 'Draw', 'tab.plot': 'Charts', 'tab.image': 'Image lab', 'tab.projects': 'Projects', 'tab.settings': 'Settings',
    'nav.label': 'Workspace', 'nav.skip': 'Skip to workspace',
    'panel.label': 'Workspace panels', 'panel.canvas': 'Workspace', 'panel.tools': 'Tools', 'panel.inspect': 'Inspector',
    'aside.drawTools': 'Drawing tools', 'aside.drawInspect': 'Figure properties and layers',
    'aside.plotData': 'Chart data', 'aside.plotInspect': 'Chart settings and statistics',
    'aside.imageTools': 'Image lab tools',
    'toast.dismiss': 'Dismiss error notification',
    'flag.offline': 'Offline',
    'flag.offline.title': 'No model is connected, so figures are laid out by built-in rules. Add a key in Settings to use AI.',
    'draw.make': 'Generate a figure', 'draw.go': 'Generate', 'draw.example': 'Fill example',
    'draw.canvas': 'Figure canvas', 'draw.appearance': 'Canvas options',
    'draw.new': 'New figure', 'draw.saveCopy': 'Save a copy', 'draw.sourceClear': 'Remove source',
    'draw.empty': 'Start a figure', 'draw.empty.hint': 'Open a template, or use the toolbar to add shapes and text to the canvas.',
    'draw.openExample': 'Open workflow template',
    'tool.select': 'Select (V)', 'tool.connect': 'Connect (C)', 'tool.text': 'Text (T)', 'tool.note': 'Comment (N)',
    'tool.undo': 'Undo (Ctrl+Z)', 'tool.redo': 'Redo (Ctrl+Shift+Z)',
    'tool.zoomIn': 'Zoom in', 'tool.zoomOut': 'Zoom out', 'tool.fit': 'Fit to viewport',
    'field.prompt': 'Figure description', 'field.illustration': 'Illustration description', 'field.instruction': 'Edit instruction',
    'field.kind': 'Figure type', 'field.quality': 'Generation quality', 'field.illStyle': 'Illustration style',
    'field.shape': 'Add shape', 'field.icon': 'Add icon', 'field.theme': 'Figure style',
    'styles.open': 'Styles', 'styles.follow': 'Use figure style', 'styles.plot': 'Chart style',
    'styles.hint': 'Preview leaves the original untouched. Undo to revert.',
    'styles.plotHint': 'Applying a style resets individual colours to the theme palette. Cancel to keep your overrides.',
    'field.cvd': 'Color vision simulation', 'field.sheet': 'Worksheet', 'field.tablePaste': 'Table data',
    'field.plotAsk': 'Chart edit instruction', 'field.redraw': 'Redraw instruction', 'field.inlineText': 'Canvas text editor',
    'align.left': 'Align left', 'align.center': 'Align center', 'align.right': 'Align right',
    'valign.top': 'Align top', 'valign.middle': 'Align middle', 'valign.bottom': 'Align bottom',
    'prop.bold': 'Bold', 'prop.italic': 'Italic', 'prop.rotateReset': 'Reset rotation',
    'prop.x': 'X position', 'prop.y': 'Y position', 'prop.w': 'Width', 'prop.h': 'Height',
    'prop.fromSide': 'Start side', 'prop.toSide': 'End side',
    'prop.canvasWidth': 'Canvas width', 'prop.canvasHeight': 'Canvas height',
    'color.swatch': '{label} colour {color}', 'color.none': '{label} none',
    'layer.visible': 'Show layer: {name}', 'layer.hide': 'Hide {name}', 'layer.lock': 'Lock layer: {name}', 'layer.edge': 'edge',
    'role.provider': '{role} provider', 'role.model': '{role} name',
    'provider.keyFor': '{provider} API key', 'provider.urlFor': '{provider} API address',
    'draw.prompt.ph': 'Describe the figure, e.g. collect samples -> extract DNA -> run QC, if it passes build the library, otherwise re-extract -> analyse',
    'draw.source': 'Read a file', 'draw.sketch': 'Sketch to figure', 'draw.import': 'Open a figure',
    'draw.templates': 'Templates', 'draw.illustrate': 'AI illustration', 'draw.ill.go': 'Draw',
    'draw.ill.ph': 'A mitochondrion, flat style',
    'draw.chat': 'Edit by chat', 'draw.refine': 'Apply', 'draw.refine.help': 'Offline edit commands',
    'draw.chat.ph': 'e.g. make the QC box orange; add a step called Alignment after sequencing',
    'draw.props': 'Properties', 'draw.layers': 'Layers', 'draw.connect': 'Connect nodes', 'draw.tidy': 'Tidy layout', 'draw.polish': 'AI polish',
    'connect.from': 'From', 'connect.to': 'To', 'connect.fromSide': 'From side', 'connect.toSide': 'To side',
    'connect.go': 'Connect', 'connect.side.auto': 'Auto', 'connect.side.top': 'Top', 'connect.side.right': 'Right', 'connect.side.bottom': 'Bottom', 'connect.side.left': 'Left',
    'connect.pickTarget': 'Source "{name}" selected: click a target node to connect (Esc to cancel)',
    'draw.save': 'Save', 'draw.export': 'Export', 'draw.lock': 'Lock house style', 'draw.notes': 'Show comments',
    'plot.data': 'Data', 'plot.open': 'Open a table', 'plot.paste': 'Paste', 'plot.ask': 'Change it in words', 'plot.ask.go': 'Apply',
    'plot.paste.ph': 'Paste a few columns, separated by commas or tabs',
    'plot.ask.ph': 'e.g. make it a box plot with significance marks and a log y axis',
    'plot.spec': 'Chart settings', 'plot.stats': 'Statistics',
    'plot.empty': 'Make a chart from a table', 'plot.empty.hint': 'Upload a CSV or Excel file, or paste data.',
    'image.open': 'Open a picture', 'image.choose': 'Choose a photo, scan or screenshot', 'image.clean': 'Clean up',
    'image.hint': 'Gels, micrographs and hand drawings all work. Everything runs on your own computer.',
    'image.apply': 'Apply', 'image.reset': 'Reset', 'image.vector': 'Trace to vector', 'image.colors': 'Colours',
    'image.detail': 'Detail', 'image.split': 'One shape per patch', 'image.vgo': 'Trace',
    'image.redraw': 'Redraw a region', 'image.redraw.hint': 'Drag a box on the picture or use the region inputs and presets below, then say what it should become.',
    'image.redraw.ph': 'e.g. make this background light grey', 'image.redraw.go': 'Redraw the selected region',
    'image.preview': 'Image preview, use arrow keys to nudge redraw region',
    'image.region': 'Redraw region (px)', 'image.region.x': 'X', 'image.region.y': 'Y', 'image.region.w': 'Width', 'image.region.h': 'Height',
    'image.region.full': 'Full image', 'image.region.center': 'Center 50%', 'image.region.clear': 'Clear region',
    'image.region.need': 'Select a redraw region first (drag, pick a preset, or enter coordinates)',
    'image.tocanvas': 'Put on canvas', 'image.download': 'Download',
    'image.empty': 'Open an image to work on', 'image.empty.hint': 'Crop, clean up, or trace to vector on your local server.',
    'proj.title': 'Projects', 'proj.refresh': 'Refresh', 'proj.versions': 'Versions',
    'set.roles': 'Which model does what', 'set.providers': 'Providers and keys', 'set.house': 'House style',
    'set.roles.hint': 'Optional: with nothing set, Figwright lays figures out by rule. It just will not think.',
    'set.keys.hint': 'Keys live only in ~/.figwright/config.json on this computer, and the interface only ever shows a masked hint.',
    'set.house.hint': 'Lock it and every new figure keeps the same font, line width and corner radius, so one paper looks like one paper.',
    'busy.cancel': 'Cancel',
    'role.text': 'Text model', 'role.vision': 'Vision model', 'role.image': 'Image model',
    'role.text.hint': 'Turns your description into the structure of a figure, and handles edits by chat.',
    'role.vision.hint': 'Looks at sketches and at the drawn figure to catch mistakes. Falls back to the text model.',
    'role.image.hint': 'Draws AI illustrations and redraws regions.',
    'provider.none': 'Not used', 'provider.model': 'Model', 'provider.list': 'List models', 'provider.test': 'Test',
    'provider.key': 'API key', 'provider.key.set': 'saved', 'provider.key.env': 'from the environment',
    'provider.save': 'Save', 'provider.clear': 'Clear', 'provider.url': 'API address',
    'export.title': 'Export', 'export.format': 'Format', 'export.size': 'Size', 'export.dpi': 'Resolution',
    'export.transparent': 'Transparent background', 'export.notes': 'Include comments', 'export.go': 'Export',
    'export.print': 'Print a vector PDF', 'export.disclosure': 'Add the AI disclosure', 'export.record': 'Also make a provenance record',
    'cancel': 'Cancel', 'close': 'Close', 'ok': 'OK',
    'delete': 'Delete', 'open': 'Open', 'rename': 'Rename', 'duplicate': 'Duplicate', 'restore': 'Restore',
    'untitled': 'Untitled',
    'err.network': 'Cannot reach the local server; it may have been closed.',
    'saved': 'Saved', 'copied': 'Copied',
    'conflict': 'Someone else changed this project. Overwrite it, or look at their version first?',
    'conflict.overwrite': 'Overwrite with mine', 'conflict.reload': 'Load their version',
    'nothing.selected': 'Select something first',
    'confirm.delete': 'Delete "{name}"? This cannot be undone.',
    'cmd.title': 'Command palette', 'cmd.button': 'Search', 'cmd.placeholder': 'Search actions, templates, icons and styles', 'cmd.none': 'No matching command. Try another word, in English or Chinese.',
    'cmd.actions': 'Actions', 'cmd.go': 'Go to', 'cmd.describe': 'Describe a figure in words', 'cmd.openFigure': 'Open a figure or picture', 'cmd.openTable': 'Open a table to chart',
    'cmd.save': 'Save', 'cmd.export': 'Export figure', 'cmd.crop': 'Crop the canvas to its contents', 'cmd.actual': 'Show at printed size', 'cmd.rulers': 'Show or hide rulers',
    'cmd.appearance': 'Appearance and language', 'cmd.unavailable': 'That is not available right now',
    'keys.title': 'Keyboard shortcuts', 'keys.general': 'General', 'keys.canvas': 'Canvas tools', 'keys.objects': 'Editing objects', 'keys.view': 'View',
    'keys.palette': 'Open the command palette', 'keys.sheet': 'Show this list', 'keys.save': 'Save', 'keys.export': 'Export',
    'keys.select': 'Select', 'keys.connect': 'Connect', 'keys.text': 'Add text', 'keys.note': 'Add a comment', 'keys.edit': 'Edit the selected text', 'keys.rulers': 'Show or hide rulers',
    'keys.undo': 'Undo', 'keys.redo': 'Redo', 'keys.duplicate': 'Duplicate', 'keys.all': 'Select all', 'keys.group': 'Group', 'keys.ungroup': 'Ungroup',
    'keys.delete': 'Delete', 'keys.nudge': 'Nudge; hold Shift for bigger steps', 'keys.zoom': 'Zoom', 'keys.pan': 'Pan the canvas', 'keys.wheel': 'wheel', 'keys.drag': 'drag',
    'dock.left': 'Show or hide the left panel', 'dock.right': 'Show or hide the right panel', 'tool.rail': 'Drawing tools',
    'pane.make': 'Start', 'pane.illustrate': 'Illustrate', 'pane.chat': 'Chat', 'pane.canvas': 'Canvas',
    'draw.chat.lead': 'Say in a sentence what to change, and what it should become.',
    'cmd.panels': 'Show or hide the side panels', 'keys.panels': 'Show or hide the side panels',
    'appearance.title': 'Appearance', 'appearance.mode': 'Light or dark', 'appearance.backdrop': 'Backdrop', 'appearance.solid': 'Reduce transparency',
    'backdrop.space': 'Deep space', 'backdrop.graphite': 'Graphite', 'backdrop.abyss': 'Abyss', 'backdrop.starry': 'Starry sky',
    'backdrop.nebula': 'Nebula', 'backdrop.blueprint': 'Blueprint', 'backdrop.sunset': 'Sunset',
    'backdrop.lab': 'Lab white', 'backdrop.rice': 'Rice paper', 'backdrop.sand': 'Fine sand', 'backdrop.mist': 'Pale mist',
    'backdrop.mountain': 'Far hills', 'backdrop.salt': 'Sea salt', 'backdrop.dawn': 'Dawn',
    'appearance.system': 'Match system', 'appearance.light': 'Light', 'appearance.dark': 'Dark',
    'print.width': 'Printed width', 'print.min': 'Smallest text {pt} pt', 'print.low': 'Smallest text {pt} pt, too small', 'print.minHint': 'The smallest lettering when printed at this width',
    'print.lowHint': 'Text smaller than {limit} pt at this width: {n}. Most journals will not accept it', 'print.actual': 'Show at printed size', 'print.actual.done': 'The figure is now about as large on screen as in print',
    'print.tall': 'Taller than a journal page allows ({limit} mm). Choose a narrower width or split the figure', 'layer.empty': 'no text',
    'ruler.hint': 'The size of the figure in print. Red marks the journal text columns', 'ruler.show': 'Show rulers',
    'draft.found': 'Unsaved work found: "{title}", last changed {when}', 'draft.restore': 'Restore', 'draft.discard': 'Discard', 'draft.restored': 'Restored the figure you had not saved',
    'drop.title': 'Drop to open', 'drop.table': 'CSV or Excel: make a chart', 'drop.figure': 'Figwright or SVG file: keep editing', 'drop.picture': 'Picture: put it on the canvas, or clean it up in the image lab', 'drop.source': 'PDF, Word or text: read it as source material',
    'drop.unknown': 'Cannot open "{name}". Drop a table, a figure, a picture, or a PDF, Word or text file.',
    'prisma.hint': 'Enter your own counts. Any count that follows from the others is worked out for you and shown in grey.', 'prisma.source': 'Database', 'prisma.reason': 'Reason for exclusion',
    'prisma.addSource': 'Add a database', 'prisma.addReason': 'Add a reason', 'prisma.remove': 'Remove', 'prisma.derived': '{n}, derived',
    'prisma.adds': 'The numbers add up.', 'prisma.clear': 'Clear the example', 'prisma.draw': 'Draw the diagram',
  },
};

export const NAMES = {
  kind: {
    zh: { auto: '自动判断', illustration: '示意图', flowchart: '流程图', workflow: '实验流程', pathway: '信号通路', abstract: '图文摘要', poster: '海报', prisma: 'PRISMA' },
    en: { auto: 'Auto', illustration: 'Illustration', flowchart: 'Flowchart', workflow: 'Experimental workflow', pathway: 'Signalling pathway', abstract: 'Graphical abstract', poster: 'Poster', prisma: 'PRISMA' },
  },
  quality: {
    zh: { fast: '快', balanced: '标准', best: '最好（慢）' },
    en: { fast: 'Fast', balanced: 'Balanced', best: 'Best (slower)' },
  },
  node: {
    zh: { rect: '方框', ellipse: '椭圆', diamond: '菱形', hexagon: '六边形', parallelogram: '平行四边形', cylinder: '圆柱', pill: '圆角条', triangle: '三角形', text: '文字', frame: '分区框', note: '批注', icon: '图标', image: '图片', bilayer: '细胞膜', path: '路径' },
    en: { rect: 'Box', ellipse: 'Ellipse', diamond: 'Diamond', hexagon: 'Hexagon', parallelogram: 'Parallelogram', cylinder: 'Cylinder', pill: 'Pill', triangle: 'Triangle', text: 'Text', frame: 'Frame', note: 'Comment', icon: 'Icon', image: 'Picture', bilayer: 'Membrane', path: 'Path' },
  },
  head: {
    zh: { arrow: '箭头', inhibit: '抑制 ⊣', none: '无', both: '双向', circle: '圆点' },
    en: { arrow: 'Arrow', inhibit: 'Inhibit', none: 'None', both: 'Both ends', circle: 'Dot' },
  },
  routing: {
    zh: { straight: '直线', elbow: '折线', curve: '曲线' },
    en: { straight: 'Straight', elbow: 'Elbow', curve: 'Curve' },
  },
  action: {
    zh: { generate: '生成', refine: '按指令修改', polish: '润色版面', repair: '修复版面', critique: '视觉润色', sketch: '由草图重绘', illustrate: '生成插画', redraw: '局部重绘', vectorize: '描成矢量', plot: '由表格画图', import: '导入' },
    en: { generate: 'generated', refine: 'edited by instruction', polish: 'layout polished', repair: 'layout repaired', critique: 'visually refined', sketch: 'redrawn from a sketch', illustrate: 'illustration generated', redraw: 'region redrawn', vectorize: 'traced to vectors', plot: 'chart drawn from a table', import: 'imported' },
  },
  plotKind: {
    zh: { bar: '柱状图', line: '折线图', scatter: '散点图', box: '箱线图', violin: '小提琴图', hist: '直方图', heatmap: '热图', pie: '饼图', volcano: '火山图', survival: '生存曲线', dose: '剂量反应曲线', forest: '森林图' },
    en: { bar: 'Bar', line: 'Line', scatter: 'Scatter', box: 'Box', violin: 'Violin', hist: 'Histogram', heatmap: 'Heatmap', pie: 'Pie', volcano: 'Volcano', survival: 'Survival', dose: 'Dose-response', forest: 'Forest plot' },
  },
  plotError: {
    zh: { sd: '标准差 SD', sem: '标准误 SEM', ci95: '95% 置信区间', none: '不画' },
    en: { sd: 'SD', sem: 'SEM', ci95: '95% CI', none: 'None' },
  },
  palette: {
    zh: { theme: '跟随主题', okabe: '色盲友好', viridis: 'Viridis', mono: '灰度' },
    en: { theme: 'Theme', okabe: 'Colour-blind safe', viridis: 'Viridis', mono: 'Greyscale' },
  },
  detail: { zh: { low: '粗', medium: '中', high: '细' }, en: { low: 'Low', medium: 'Medium', high: 'High' } },
  cvd: {
    zh: { '': '正常视觉', deuteranopia: '绿色盲预览', protanopia: '红色盲预览', tritanopia: '蓝色盲预览' },
    en: { '': 'Normal vision', deuteranopia: 'Deuteranopia', protanopia: 'Protanopia', tritanopia: 'Tritanopia' },
  },
  style: {
    zh: { flat: '扁平矢量', medical: '医学图谱', engraving: '铜版雕刻', blueprint: '技术蓝图', cutaway: '剖面透视', collage: '剪纸拼贴', watercolor: '水彩', line: '线稿', '3d': '三维渲染', isometric: '等轴测', exploded: '分解图', molecular: '分子球棍', contour: '等高线', fluorescence: '荧光示意', wireframe: '轴测线框', silhouette: '剪影' },
    en: { flat: 'Flat vector', medical: 'Medical atlas', engraving: 'Engraving', blueprint: 'Blueprint', cutaway: 'Cutaway', collage: 'Paper collage', watercolor: 'Watercolour', line: 'Line art', '3d': '3D render', isometric: 'Isometric', exploded: 'Exploded view', molecular: 'Ball and stick', contour: 'Contours', fluorescence: 'Fluorescence', wireframe: 'Wireframe', silhouette: 'Silhouette' },
  },
};

let lang = 'zh';

export function setLang(value) {
  lang = value === 'en' ? 'en' : 'zh';
  if (typeof document === 'undefined') return lang;
  document.documentElement.lang = lang;
  for (const el of document.querySelectorAll('[data-i]')) {
    const s = STRINGS[lang][el.dataset.i];
    if (s !== undefined) el.textContent = s;
  }
  for (const el of document.querySelectorAll('[data-i-ph]')) {
    const s = STRINGS[lang][el.dataset.iPh];
    if (s !== undefined) el.placeholder = s;
  }
  for (const el of document.querySelectorAll('[data-i-label], [data-i-ctrl]')) {
    const s = STRINGS[lang][el.dataset.iLabel || el.dataset.iCtrl];
    if (s !== undefined) {
      el.setAttribute('aria-label', s);
      if (el.hasAttribute('title') || el.dataset.iCtrl) el.title = s;
    }
  }
  const flag = document.getElementById('offline-flag');
  if (flag) flag.title = STRINGS[lang]['flag.offline.title'];
  const btn = document.getElementById('lang-btn');
  if (btn) btn.textContent = lang === 'zh' ? 'EN' : '中文';
  return lang;
}

export function getLang() { return lang; }

export function t(key, vars) {
  let s = STRINGS[lang][key] ?? STRINGS.zh[key] ?? key;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
  return s;
}

/** What a piece of interface text is called in the other language, or '' if it is not one. */
export function otherWording(text) {
  const key = Object.keys(STRINGS[lang]).find((k) => STRINGS[lang][k] === text);
  return (key && STRINGS[lang === 'zh' ? 'en' : 'zh'][key]) || '';
}

/** A readable name for a value of an enumerated setting. */
export function name(group, value) {
  const g = NAMES[group];
  if (!g) return value;
  return (g[lang] && g[lang][value]) || (g.zh && g.zh[value]) || value;
}
