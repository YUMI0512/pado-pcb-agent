# 禁布区接口本机探测

在嘉立创 EDA 专业版 4.1.128 半离线桌面端，通过 CLI 打开独立的探测工程。将画布原点设为非零，保存后关闭再打开。以下结论来自[重开后的 CLI 原始结果](keepout-evidence/api-probe.raw.json)，对象通过公开 getter 序列化。

## 区域查询与图元类型

`await eda.pcb_Document.getPrimitivesInRegion(left, right, top, bottom, false)` 返回图元对象数组。用 `getState_PrimitiveType()` 判断类型，用 `getState_PrimitiveId()` 取定位 ID。最后一个参数取 `false` 时，会返回两端都在矩形外、但穿越矩形的走线。取 `true` 时，同一个测试矩形只返回完全框住的过孔。见[官方区域查询签名](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_document.getprimitivesinregion.html)。

| 图元 | 本机返回类型 | 实测读取方式与字段 |
| --- | --- | --- |
| 器件 | `Component` | 区域查询返回 J1 的位号和 ID。同一 ID 的区域包装对象给出 `(35, 45)`，类型专用查询给出 `(350, 450)`。判定用区域命中，证据用类型专用查询的锚点。 |
| 直线走线 | `Line` | 区域查询返回顶层铜线，带 `getState_StartX/Y()`、`getState_EndX/Y()`、`getState_LineWidth()` 和层号 1。 |
| 过孔 | `Via` | 区域查询返回过孔，中心数据坐标为 `(615, 325)`。 |
| 丝印文字 | `String` | 类型专用查询读到顶层丝印 `(565, 325)`、层号 3。区域查询在该样本没有返回它。 |
| 板框 | `Polyline` | 用 `pcb_PrimitivePolyline.getAll(undefined, 11)` 读到层号 11 的外框。跨越外框的两个区域查询在本机报「单多边形验证不通过」。 |
| 尺寸标注 | `Dimension` | 区域查询返回真实尺寸标注，类型专用查询还保留毫米标注的坐标集。 |

禁布区检查使用类型白名单，且 `Line` 只允许铜层证据。遇到区域查询错误时返回待复检，保留 EDA 错误信息。验证区域位于板框内。

## 坐标与单位

矩形参数、线宽、偏移、走线端点、过孔中心和类型专用器件查询的锚点均为 **mil**，X 向右、Y 向上。区域查询返回的器件包装对象是例外，其锚点读数为类型专用查询的十分之一。尺寸标注的显示单位可以设为 mm，原始取点坐标仍为 mil。实测 `getCanvasOrigin()` 返回 `{offsetX: 200, offsetY: 150}`，重开后未变。

- 数据坐标 = 画布坐标 + 原点偏移。实测 `convertCanvasOriginToDataOrigin(0, 0)` 返回 `(200, 150)`，`(300, 200)` 返回 `(500, 350)`。
- `convertDataOriginToCanvasOrigin(500, 350)` 返回 `(300, 200)`。将矩形数据坐标 `[500, 650, 350, 250]` 传给区域 API，可查到穿越线和过孔。将对应的画布数值 `[300, 450, 200, 100]` 直接传入，返回空数组。探测中的 Y 参数反序也得到同一结果，检查器统一传入 `top=maxY, bottom=minY`。
- 验证板题面采用建板时的画布坐标，配置记录该题面原点。判定用固定数据坐标，学员临时移动画布原点时，证据另按当前原点换算定位。见[官方原点说明](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_document.getcanvasorigin.html)。

## 边界与当前图页

在区域上边界 `Y=350`，中心线正好压边的 `Y=350` 走线被返回。中心线在 `Y=355`、线宽 10 mil 时，只有铜边与区域相切，仍被返回。把查询上边界收至 `349.99`，相切数据消失，压线数据仍因铜宽被返回。探测中一条创建时为 `355.2` 的走线，重开后原始读数为 `355`。使用 **1 mil 向外扩张**，接触扩张边界算违规。验收边界板采用整数坐标。

`dmt_SelectControl.getCurrentDocumentInfo()` 在 PCB 标签页返回 `documentType: 3` 和该 PCB 的 UUID。切换到原理图后，返回 `documentType: 1` 和原理图页 UUID。验证配置以当前图页 UUID 核对目标 PCB。

## DFM：板框、铜图元和线宽

在独立探测工程中用嘉立创 EDA 4.1.128 半离线模式保存、关闭并重开。原始结果见[创建时返回](dfm-evidence/probe-created.json)和[重开后返回](dfm-evidence/probe-reopened.json)。

| 板框读取路径 | 本机结果 |
| --- | --- |
| `PCB_Document` | `getBoardOutline` 和 `getOutline` 均为 `undefined`，`zoomToBoardOutline` 只用于视口。用 `pcb_PrimitivePolyline.getAll(undefined, 11)` 可读到 `Polyline` 与 `getState_Polygon().getSource()`，实测路径为 `[0,0,"L",0,900,1400,900,1400,0,0,0]`。 |
| CLI `doc` 命令族 | `doc api --class-name PCB_Document` 列出了文档接口而未提供板框几何读取入口。`doc format --class-name TPcbPoly` 给出 `layerId`、`path`、`width` 和 `polyType`。虽然工具还描述了 `TPcbBoard`，探测工程实际用 `POLY` 记录板框，`layerId=11`，`polyType="NORMAL"`，`path` 与运行时读取相同。 |
| `getPrimitivesInRegion` 兜底 | 在贴近底边、跨底边和铺铜附近分别调用，均测到「单多边形验证不通过」。区域查询无法作为板框几何的可靠兜底，查不到可用轮廓时进入待复检。 |

板框路径和铜图元位置使用数据坐标。实测 `getCanvasOrigin()` 仍为 `(200, 150)`，`convertCanvasOriginToDataOrigin(0, 0)` 返回 `(200, 150)`。板边距离以图纸上的板框**路径中心**作为成品外缘，板框绘制笔宽 10 mil 不计入铜间距。

| 图元 | 本机可读取的几何 |
| --- | --- |
| 直线走线 `Line` | `pcb_PrimitiveLine.getAll()` 逐段返回 ID、网络、层、起终点和 `getState_LineWidth()`。同网络且端点相连的两段重开后仍为不同 ID、宽度 10 和 12 mil。逐段与阈值比较，保留违规段证据。 |
| 焊盘 `Pad` | `pcb_PrimitivePad.getAll()` 在本机同时返回独立焊盘和封装焊盘。封装专用接口对同一 ID 的类型名为 `ComponentPad`，可关联位号与焊盘号。可取得 `getState_Pad()` 的形状/宽/高、旋转与中心。探测包含独立旋转矩形及实装圆形通孔焊盘。 |
| 过孔 `Via` | `getState_X/Y()` 和 `getState_Diameter()` 给出中心与外径。探测外径 30 mil，按圆形外缘取距离。 |
| 铺铜 `Pour` | `getState_ComplexPolygon().getSource()` 描述铺铜边框。重建后 `getCopperRegion()` 可返回实际 `Poured.pourFills[].path.complexPolygon`。实测边框从 `(970,100)` 起，填充边从约 `(974,104)` 起，原始填充坐标为 `(97.4,10.4)`，即填充路径要乘 10 转成 mil。 |

一条中心线位于 `Y=30`、宽度为 10 mil 的走线，其铜边离 `Y=0` 板框恰为 25 mil。一条 `Y=5`、宽度为 10 mil 的走线与板框相切，本机 DRC 报 `Safe Spacing`，原始 `minDistance: 0`，原生 `clearance: 1.18…` mil。DFM 验证配置单独采用 10/25 mil 阈值和 0.01 mil 浮点容差。实测值等于阈值时通过，差值超过容差才算低于阈值。铜边接触或越出板框始终违规。

CLI 文档原始输出已存档。见[命令行文档](https://prodocs.lceda.cn/cn/api/guide/cli.html)与[区域 API](https://prodocs.lceda.cn/en/api/reference/pro-api.pcb_document.getprimitivesinregion.html)。

<a id="extension-probe"></a>

## V0.3.1 · 扩展窗口、本机连接与画布定位

2026-12-15 在 Windows 嘉立创 EDA 专业版 4.1.128.eafc08c8 半离线模式探测。使用 `dfm-demo-width` 临时副本。以下按运行环境分开记录，避免把 CLI 授权范围套用到已安装插件。

### 扩展包实测（人工界面观察）

1. 参照[官方扩展安装说明](https://prodocs.easyeda.com/cn/api/guide/how-to-install.html)和[官方 SDK](https://github.com/easyeda/easyeda-api-sdk)，在「高级 → 扩展管理器 → 导入」加载 [Pado Probe 0.3.1 实测包](extension-evidence/imported.eext)，看到导入成功。此包 SHA-256 为 `4C6E74C1EC3F61403AAACE87E481D7CE9F19279147297E9B9AA11800F7078D79`。
2. 打开 PCB1，选择「高级 → Pado → 扩展能力探测」。菜单注册函数调用 `eda.sys_IFrame.openIFrame('/iframe/index.html', ...)`。打开带标题、最小化和关闭控件的浮窗。窗口内调用当前工程、图页、器件和直线接口，显示 dfm-demo-width、PCB1、3 个器件、16 段直线。没有保存或修改工程。
3. 运行 `python -B outputs/extension-probe/health.py`，点击「测试本机连接」。窗口显示外部交互权限未启用，服务未收到 GET，等待超时后退出。未开启权限，未验证授权后的访问。该脚本只在 127.0.0.1:18765 上等待一次请求，最多等 100 秒，唯一有效路径 /health，只返回固定字符串。不能用它执行命令或读取工程。
4. 已安装的是实测包。深色主题下文字偏暗，[当前构建包](../outputs/pado-probe.eext)仅为 HTML 增加浅色背景，已解包逐文件核对差异，未重复安装。运行 `python -B outputs/extension-probe/build.py` 可重建。

本机 `doc api` 的 SYS_PanelControl 暴露内置面板开关和锁定控制，ESYS_RightPanelTab 列出 16 个固定选项。调用 openRightPanel('pcb-attr') 未抛错，无返回值。未找到公开的自定义右侧标签注册入口，不能据此承诺固定侧栏。独立 CLI 脚本打开同路径返回“扩展 IFrame 内引用的文件不存在”，扩展包内同路径可用。

### CLI 与可见画布

运行 `python -B -X utf8 tests/extension_live.py`。测试只操作临时副本，自动打开、关闭后台窗口。在随机回环端口启动固定响应服务，CLI 内 `sys_ClientUrl.request` 成功返回 HTTP 200 与 pado-probe-ok。[探测原始返回](extension-evidence/probe.json)含接口错误和成功值。[前](extension-evidence/before.json)与[后](extension-evidence/after.json)的 value 全字段相同。单独运行 CLI 成功不证明扩展已获外部交互授权。

| 步骤 | 可见窗口实测 |
| --- | --- |
| 获取目标 | [10 mil 下限检查](extension-evidence/visible-before.json)找到一条 6 mil 顶层直线，ID 为 b8c770d024ff8864 |
| 选择 | pcb_SelectControl.doSelectPrimitives 后读回选中列表，只有目标 ID |
| 缩放 | [zoomToSelectedPrimitives](extension-evidence/visible-marker.json) 返回数据坐标范围 x≈430.45–762.95、y≈94.12–279.28，完整包含线段两端 (470,190) 和 (730,190) |
| 标记 | dmt_EditorControl.generateIndicatorMarkers 在数据中点 (600,190) mil 绘制半径 35 mil 的圆，目视确认圆心位于高亮线段中点。原点偏移为 (200,150)，此处不能再次减偏移，画布读数 (400,40) 用于展示 |
| 清理 | [removeIndicatorMarkers 与 clearSelected](extension-evidence/visible-clear.json) 均返回 true，选中列表为空，恢复全图。[复查](extension-evidence/visible-after.json)结果不变 |

**下一步决策**　优先采用 PCB 菜单和扩展浮窗，工程读取和定位留在 EDA 内。外部交互权限关闭时保留本地检查入口。连接 Python Agent 之前需独立验证授权后的扩展请求、会话绑定和请求鉴权。这里的通配 CORS 仅用于无数据探针。正式服务不能直接复用。定位目前只实测了单条直线，清除全部标记和选择可能影响用户已有状态，正式接入前需处理选择恢复和过期证据。

## V0.4 右侧面板与走线预览实测

本机嘉立创 EDA 专业版 4.1.128。用本机 doc api 核对接口，并在 CLI 独立无界面 PCB 会话实测。未安装新版扩展，未验证前台浮窗跟随窗口缩放。

### 面板

调用 openRightPanel('pcb-attr') 无异常，isRightPanelLocked() 返回 false。锁定状态仅属于内置面板。[面板控制](extension-evidence/v04/SYS_PanelControl.json)和[右侧标签枚举](extension-evidence/v04/ESYS_RightPanelTab.json)没有注册自定义右侧标签的公开入口。[内联框架](extension-evidence/v04/SYS_IFrame.json)的[打开参数](extension-evidence/v04/ISYS_IFrameOpenOptions.json)支持 x/y 像素初始位置和折叠，没有停靠参数。建议保留三页布局，采用可移动浮窗，右侧初始位置、防越界和缩放需安装后另测。[官方面板文档](https://prodocs.lceda.cn/cn/api/reference/pro-api.sys_panelcontrol.html)

### 临时路径

运行 `python tests/preview_live.py`。复用 V0.3.6 工程副本与准备脚本，仅准备阶段保存 [6 mil 测试线](extension-evidence/v04/fixture.json)。预览阶段使用当前 PCB 的 tabId，读取实际线端与相邻段，调用 generateIndicatorMarkers。当前原点偏移为零。单段沿 Y 负向移 20 mil，终点 (1039.4, 495) 加圆圈。联动方案将该点接回 (1054.4, 530)。在 finally 中执行 removeIndicatorMarkers。

[实测返回](extension-evidence/v04/report.json) · [局部对比](extension-evidence/v04/index.html) · [原图](extension-evidence/v04/before.png) · [单段](extension-evidence/v04/single.png) · [联动](extension-evidence/v04/linked.png) · [清除](extension-evidence/v04/cleared.png)

![原图与临时标记](extension-evidence/v04/comparison.png)

- 首次等待 550 ms 后直接截图读到旧帧。增加渲染等待并舍弃第一次取图后，两轮四张图对应一致。测试检查三种不同图像和清除后字节恢复，另核对全部 15 条直线的 ID、网络、层、线宽、端点及飞线返回均未变化。固定等待仅用于本机探测。
- 预览表示候选中心线。原铜保持显示，标记不参与电气检查。实际断线验证见 [V0.3.6](bridge-evidence/README.md)。同轴加宽的真实铜宽、DRC、非零偏移与前台显示效果未在此验证。
- 请求橙色与绿色，导出图均显示灰白标记。区域缩放与标记自动缩放均返回 true，导出仍为全板。交互应以形状区分方案。清除接口作用于整个图页的指示标记，可能影响其他工具，生产接入前需处理冲突。

## V0.4.1 安装版浮窗

专业版 4.1.128，独立副本 Pado-test-041 / PCB1，来源为 dfm-demo-width。以下是前台人工界面观察与自动点击记录，AI 分支另用浏览器回放测试。

- 首版在扩展入口读取浏览器窗口尺寸时首次居中。手动拖至右侧、折叠、展开后结果保留，EDA 主窗口最大化再还原仍有检查结果，但浮窗可能重新居中。
- 修正版改用 sys_Window.getViewportSize()，实测宽 1291、高 676 像素，按 (838, 72) 打开 425 × 475 内容区。覆盖导入后确认靠右、定位按钮与三列测量值首屏可见。小视口和接口不可用时交给 EDA 默认定位。仅首次打开计算位置，不锁定，也不监听窗口大小变化。
- 手动检查发现一条线宽违规，图元 b8c770d024ff8864，画布 (270, 40) mil。线宽 6 mil，阈值 8 mil，差值 −2 mil。板边最小值 102.679492 mil，满足 20 mil。点击定位后选中并缩放，未改板复检显示 1 → 1。未在本轮实施走线修改。
- 切换 AI 助手和方案预览可见配对引导。EDA 更新提示外部交互默认禁用，未调整权限。用 python tests/test_extension_dom.py 在 Edge 加载打包页，模拟服务并回放已有检查记录，核对页面切换、试移、追问、过期回复、定位及初始位置回退。没有在安装版中发起模型请求。

## V0.5.0 模型直连接口探测

[本机测试与凭据决策](extension-evidence/v050/README.md)记录了 EDA CLI、Edge 打包页以及 DeepSeek 无凭据预检的区别。模型兼容测试使用回环模拟服务，未验证真实模型调用。正式插件继续使用原来的本地检查与 Codex Bridge。
