#嘉立创EDA AI生态热身赛

# <img src="outputs/pcb-layout-level2-web/static/pado.svg" alt="" width="44" align="absmiddle"> Pado · PCB 智能设计助手

**让每个人都能画好 PCB。**

> [Pado V0.4 交互原型与演示流程](outputs/pado-v04/README.md) · 离线体验走线定位、方案对比与复检，使用已有实测记录回放。

Pado 是基于嘉立创 EDA 的 PCB 智能审查与教学 Agent，参加 **AI Agent 赛道**。它从专业版当前打开的 `.eprj3` 工程读取图元，用规则检查设计约束，保留可核对的位置和测量证据。

| 我想做什么 | 从哪里开始 |
| --- | --- |
| 直接在 PCB 图页检查和定位 | [安装 Pado Agent](#extension)，手动输入阈值，或选择 DeepSeek 直连、Codex 本机服务 |
| 用一句话说明检查要求 | [自然语言检查](#pado)，让 Pado 选择规则，按同一方案复检 |
| 看自己的板子有哪些器件和网络 | [读取工程概览](#overview)，查看位号、铜层线段和板框路径 |
| 检查打样前的线宽和铜到板边间距 | [自定义 CLI 检查](#inspect)，指定阈值，按坐标修改后复检 |
| 看懂多个问题的联系 | [AI 工程诊断](#diagnose)，查看优先图元的修改建议，保存报告并复检 |
| 学习布局布线 | [打开网页练习](outputs/pcb-layout-level2-web/README.md)，在指示灯板上练习接口朝向和布线，按需查看 AI 助教的「看哪里、为什么、怎么改」 |

**Pado** 取意于焊盘（Pad），也代表 *PCB Analysis, Diagnosis & Optimization*。V0.5.1 支持修改前后违规与飞线对比、画布预览、走线试移和断线风险分析、线宽和板边检查、逐条定位、违规追问与连续复检。用户在 EDA 内完成修改。

评审入口见[目标验收表](docs/目标验收表.md)、[八个可运行测试案例](docs/测试案例.md)和[本机接口探测](docs/api-probe.md)。

<a id="extension"></a>
## 在嘉立创 EDA 中使用 Pado Agent（V0.5.1）

浮窗保留固定导航和底部复检按钮，中间区域可滚动。拖动标题栏可移动浮窗，右上角箭头可折叠或恢复。

| 页面 | 使用方法 |
| --- | --- |
| 设计检查 | 展开检查条件，选择手动或 AI 需求。查看违规图元、实测值、阈值与差值，点击定位。 |
| AI 助手 | 点击「为什么」「怎么改」，有连接数据的走线还可问「移动后会断线吗」。可从其他卡片点追问切换对象。 |
| 方案预览 | 手动和 AI 检查均可在画布叠加临时路径。可预览单段、潜在断点与受支持的邻段联动。 |

切换页面保留结果，切换检查模式或修改检查条件会清空旧结果。离线预览无需配对，邻铜预留使用默认 6 mil，仅用于试算。

1. 下载 [pado.eext](outputs/pado.eext)，在专业版「高级 → 扩展管理器 → 导入」选择该文件。旧版 Pado Probe 可以共存。
2. 打开 PCB 图页，选择「高级 → Pado Agent → 检查当前 PCB」。手动模式只需扩展包，不用 Python、模型或网络。输入 mil 阈值，清空某项可跳过它。默认 8 和 20 mil 只是示例。
3. 点击「检查当前 PCB」。同一图元的多条违规显示在同一张卡片内。「定位」会重新测量并选中目标直线、缩放视口。若已有其他选择，请先自行取消。最小化浮窗可查看目标。修改并保存后点「原条件复检」，同一图页且两次检查均完整时显示违规数变化。
4. 两种 AI 模式均需允许扩展联网。使用者需在扩展管理器选中「已安装 → Pado Agent → 配置」，自行决定是否勾选「允许外部交互」。这是 EDA 的联网权限。保持关闭仍可手动检查。

### DeepSeek 直连

只需安装扩展包。在「AI 需求」将「AI 服务」从 Codex 切换为「DeepSeek · 直连」，在专用密码框填写自己的 API Key。点击「测试连接」仅[查询模型列表](https://api-docs.deepseek.com/zh-cn/api/list-models/)，看到 `deepseek-flash` 不代表余额充足或推理已成功。

输入“所有走线至少 8 mil，铜到板边至少 20 mil”，每项分别带单位，用逗号分隔。点「检查当前 PCB」后核对条件与实测值，再对具体违规追问。支持 mil、密耳、mm、毫米。扩展按原文数值换算阈值，拒绝未知规则、重复规则或无法匹配的数值。复杂语句可能有歧义，请核对规则对应关系。原条件复检复用阈值，仍有违规则会再次请求建议。

- [DeepSeek API](https://api-docs.deepseek.com/zh-cn/) 可能按量计费。解析发送需求文本。建议和追问发送图元类型、测量、局部空间与连接摘要、试移量，以及问题和该图元最近一轮问答。不会自动附加工程文件、网络名、图元 ID 或绝对坐标。请勿在自由文本中填写敏感信息。
- 密钥仅供当前浮窗使用，切换服务、退出 AI 模式或卸载页面时清空。折叠浮窗仍保留。请求失败不会自动改用其他服务。等待 45 秒后停止等待，已发出的请求可能仍被处理。建议失败时可查看本地检查结果，或切回手动模式重新检查。
- [验证范围及复跑方法](docs/extension-evidence/v051/README.md)。测试使用模拟模型响应，正式安装环境仍需验证真实密钥与推理结果。

### Codex CLI 本机服务

需要 Python 3.11 和已登录的 Codex CLI。**Windows 启动 AI 服务**　下载并解压整个仓库，双击根目录的 [Start-Pado.cmd](Start-Pado.cmd)。请保留旁边的 `outputs` 目录。启动器优先检查 PATH 中的 Codex，也会尝试查找桌面应用内的 CLI，仅对本次进程生效。窗口显示配对码后保持打开。若端口被占用，先查看是否已有 Pado 窗口。

也可以在能找到 Codex CLI 的终端中从仓库根目录运行以下命令。

```powershell
python -B -X utf8 ./outputs/pado_bridge.py
```

在「AI 需求」输入终端本次显示的配对码，点击「测试连接」。输入“所有走线至少 8 mil，铜到板边至少 20 mil”再检查。复检复用已校验条件，不重新规划。Codex 模式的扩展只请求本机 127.0.0.1:18765，Python 调用模型处理需求和当前图元的类型、规则及数值。追问时还会发送问题和该图元最近一轮问答。请勿输入敏感信息。使用完按 Ctrl+C 停止，重新启动会生成新码。配对码仅在窗口内存中使用，请勿公开。

连接状态与检查结果分开显示。每张卡片对应一个图元，包含层、坐标、实测值和阈值。当前图元的建议若触发模板兜底，卡片会说明原因。点击「重新测量并重试建议」可沿用本次阈值重新读板，仅在仍存在违规时请求建议。连接成功仅表示本机服务可达，模型调用仍需有效的登录状态。

检查范围沿用[自由检查](#inspect)，定位当前仅支持直线。插件内展示本次结果和复检数量，完整报告导出可使用下方 CLI。详见[通信与验证记录](docs/bridge-evidence/README.md)。

### 逐条处理违规

1. 点击一张走线卡片的「定位」，再用「上一条」「下一条」切换到相邻违规走线。每根线只定位一次即可查看它的全部问题。其他类型图元保留卡片和追问入口。若画布选中了其他对象，先自行取消选择。
2. 在 AI 模式下，对任意违规卡片点击「追问」。例如先问“直接加宽这段线会怎样？”，再问“那我应该先做什么？”。每个图元独立保留最近一轮问答。Pado 会在发送前和回答后核对目标，图页或违规证据变化时请重新检查。
3. 修改并保存，点击「原条件复检」。每次复检清空问答，优先展示仍违规的当前图元，否则展示剩余列表的第一项。可重复操作直到所选检查通过。AI 建议仅供参考，检查结果取自工程测量。

### 走线周边还有多少空间

在「AI 需求」里填入本次试算的「邻铜预留」，再检查。例如输入“所有走线至少 8 mil，铜到板边至少 20 mil”。预留默认 6 mil，只是可修改的示例，未读取厂商能力或工程 DRC 设置，也不参与违规计数。修改预留后请重新检查。

选择违规走线查看空间卡片，或点击「追问」询问“能直接加宽吗，哪一侧有空间？”。Pado 在 EDA 本地读取板框、同层直线和焊盘、多层焊盘及过孔。卡片显示局部试算结果，AI 根据数值和限制物类型解释修改顺序。周边图元 ID、网络名和原始坐标留在本地，发送给模型的空间摘要含相对位移、间隔、宽度、限制物类型及试算条件。不要在问题里填写敏感信息。

| 卡片结果 | 如何使用 |
| --- | --- |
| 中心线试移 | 先按 ΔX、ΔY 和目标画布端点调整，再按需加宽。例板上需要向 Y 正方向移动 8 mil，保守上限为 14 mil |
| 可试原地加宽 | 试算允许中心线不动。调整后检查连接点和间距 |
| 无法确认可直移 | 检查限制物和端点，考虑分段、局部绕行。投影重叠不等于实际短路 |
| 空间待核查 | 几何不完整或暂不支持，请在 EDA 手动核对 |

自动试算只考虑整段沿法向平移，板框须为单一闭合凸直线轮廓。未指定板边下限时保留现有板边净距。直接接触的同网图元单独做连接分析，其他同网图元仍参与邻铜预留计算。投影结果偏保守，复杂焊盘、同层铺铜、弧线和内槽等不在验证范围内。

### 试移后会不会断线

1. 在 AI 模式选中有网络名的违规直线，查看起点、终点或中段直接接触的焊盘、邻段和过孔，以及沿同层走线可达的焊盘。模型收到的是接触位置、类型、状态与数量等摘要，位号和图元 ID 由面板在本地显示。
2. 在卡片输入相对当前线段的 ΔX、ΔY，单位 mil。点击「试移并分析」，只对目标段按目标线宽试算，其他对象保持不动。两个值都填 0 可单独评估加宽。点击「恢复自动试算」回到空间方案。试算不会修改工程。
3. 若提示单移有断线风险，查看哪个接点会脱开。焊盘处可保留引出段，邻段处可联动调整公共端点或补折线。可以追问“只移动这段，哪一端会断开？”修改后请保存，查看飞线，运行 DRC，再按原条件复检。

例如，测试板的 LED_A 走线沿 Y 负方向试移 20 mil，起点仍接触 R1.2，终点与邻段之间出现 8.5 mil 铜间隙。按该位移单独移动后，EDA 实际出现一条飞线。联动调整邻段后飞线消失。

**判断范围**　面板只预测原有局部铜接触的变化。存在并联路径时，失去一处接触未必导致整网断开。未跨层追踪，过孔和通孔仅按外形判断，复杂椭圆、相切和部分分支可能需要人工核查。试移只检查目标位置，未验证邻段调整后的路径或整板 DRC。没有有效网络名时不推断连接。

### V0.4.4 修改后复检

1. 在 PCB 图页执行一次检查，记录当前违规和全板飞线。手动模式可离线完成整个流程。
2. 退出预览，在 EDA 修改并保存。保持图页和检查条件不变，点击「原条件复检」。复检后停留在设计检查页，AI 模式可切回助手查看建议。
3. 先看全板飞线，再展开「查看逐项变化」。按图元类型、ID、网络和规则匹配，分别列出已解决、仍存在、新增和待核对项。飞线按网络和两端图元匹配，不受起终点顺序影响。
4. 即使规则违规归零，只要仍有飞线就不会提示通过。检查范围限于所选规则和 EDA 当前报告的飞线，不证明原理图连接意图正确，也不代替完整 DRC。

连续复检使用最近一次规则和飞线数据完整的检查作为基准。数据缺失时提示待复检。重新检查、修改条件、切换模式或关闭浮窗会清空本轮记录。比较保存在浮窗内存中。图元消失或换网时无法单凭违规消失确认已修复。当前仅对可再次识别的铜层直线自动确认修复，其他图元的原违规消失时需要手动核对。

[复测命令与同会话实测记录](docs/extension-evidence/v044/README.md) · [打包页回放对照](docs/extension-evidence/v044/recheck.png)

### V0.4.3 在 PCB 上预览修改方案

1. 从「设计检查」的违规直线卡片点「方案预览」，或从 AI 回答点「查看方案预览」。建议先用「定位」放大目标。预览本身不改变视口或选区。
2. 保持自动试算，或在连接数据可用时输入 ΔX、ΔY（mil），点击「试移并分析」。检查顶部位移和局部风险。输入 (0, 0) 可按目标线宽预览两侧边界。
3. **使用前请确认当前图页没有需要保留的指示标记。** EDA 的清理接口会清除该图页全部指示标记，包括其他工具的标记。若有冲突，请仅查看数值。
4. 点「预览单段」，原铜保留，临时线表示候选路径，圆圈标出可能脱开的端点。若失去接触的对象均为可识别的共端点邻线，点「联动邻段」可查看移动接点、固定邻段远端的效果。未验证联动路径的板边、邻铜、分支及整网通断。
5. 点「退出预览」恢复原图。切换方案、离开预览页、重新试算和复检也会请求清除。切换 EDA 图页后插件轮询并清理原图页。建议改板或关窗前主动退出，清除失败时回到原图页重试。预览中请勿编辑 PCB，修改后请复检。

[实测图与复测说明](docs/extension-evidence/v043/README.md) · 当前版本验证范围为 EDA CLI 与打包页浏览器测试，未覆盖安装 0.4.2。

### V0.4.2 快捷追问

在 AI 需求模式检查后，从当前违规点「追问」。顶部显示本图元的实测值和阈值。快捷按钮直接发送问题，保留尚未发送的输入草稿。模型只接收违规项、图元类型、可用的局部几何与接触摘要，以及当前问题和同图元最近一轮问答。位号和图元 ID 留在本地显示。

点「查看方案预览」核对接触位置。输入 ΔX、ΔY，点「试移并分析」，返回 AI 助手再问断线风险。请核对顶部显示的自动或指定试移量。更换试移条件后旧回答失效。若未取得同网连接数据，仅显示前两个问题。局部接触结果不能代替整网飞线检查与 DRC。

[三条问题的工程实测与复跑方法](docs/bridge-evidence/v042/README.md)

0.4.2 已在专业版 4.1.128 独立副本验证三个快捷问题、真实模型回答和指定试移往返预览。升级时需同时更新扩展和本机服务，重启服务后重新配对。详见[连接与空间对照记录](docs/bridge-evidence/README.md)。

### V0.3.1 扩展能力探测（历史版本）

[Pado Probe 探测包](outputs/pado-probe.eext)可在嘉立创 EDA 专业版导入，通过「高级 → Pado → 扩展能力探测」查看当前 PCB 概览。当前是验证用浮窗，AI 诊断仍使用下方 CLI。已验证选中、缩放及标记走线。本机未启用外部交互权限，扩展请求被拒绝，完整记录见[扩展探测](docs/api-probe.md#extension-probe)。

<a id="pado"></a>

## 用一句话检查当前 PCB（V0.3）

准备 Python 3.11、嘉立创 EDA 专业版和已登录的 Codex CLI。在 EDA 打开自己的工程并激活 PCB 图页，按[工程概览](#overview)取得窗口的 `$sid`。以下命令在仓库根目录的 PowerShell 运行，阈值仅为示例。

```powershell
New-Item -ItemType Directory -Force ./work | Out-Null
$report = "./work/plan-$(Get-Date -Format yyyyMMdd-HHmmss).json"
python -B -X utf8 ./outputs/pado.py --session $sid --save $report "帮我检查一下这块板子，所有走线至少 8 mil，铜到板边至少留 20 mil。"
```

核对终端中的检查项目和阈值，按证据在 EDA 修改并保存。保持同一窗口和图页，在原 PowerShell 中执行复检。

```powershell
python -B -X utf8 ./outputs/pado.py --session $sid --recheck $report
```

复检重新校验报告里的方案，跳过模型规划，重新读取工程。若仍有问题，诊断会再次请求 AI 建议。遇到图页、会话或检查范围变化，按[诊断规则](#diagnose)跳过不可比的前后对照。要换阈值，请输入新要求并另存报告。可追加 `--json` 查看原文片段、换算结果、完整测量证据及模型用量。复检报告的 `reusedPlan=true` 表示沿用首次规划记录。

**输入范围**　支持全板直线最小线宽、铜到板边最小间距，可以只选一项。每项使用独立的阿拉伯数字和单位（mil、密耳、mm、毫米），1 mil 等于 0.0254 mm。模型负责选择规则并摘录原文，程序负责校验、单位换算和调用现有只读检查器。模型不能提供执行命令。检查范围与几何限制见[自定义检查](#inspect)。

**输入与隐私**　规划会把本次需求文本发给 Codex CLI，请勿输入密钥或敏感设计信息。报告保存在本地，包含原文、图元和测量信息。纯本地测量可用 `inspect-pcb.py`。遇到歧义或不支持的请求时，终端会说明原因并退出，请重新输入完整要求。程序无法保证理解所有自然语言表达，重要阈值请核对打印的方案。

### V0.3 实测

| 输入或操作 | 结果 |
| --- | --- |
| 上方双规则命令 | [检查结果](docs/pado-evidence/before.json)显示同一段线宽 6 mil、铜到板边 13 mil，两项违规合并解释 |
| 只看走线宽度，不能低于 0.1524 毫米 | [仅执行线宽检查](docs/pado-evidence/single.json)，6 mil 恰好达到下限 |
| 同一会话替换违规走线并保存，再用原方案复检 | [违规记录从 2 降至 0](docs/pado-evidence/after.json)，线宽和间距最小值为 10、25 mil |
| 切到原理图后复检 | [待复检并跳过对比](docs/pado-evidence/schematic.json) |
| 帮我检查走线至少 8，铜到板边至少 20 mil | [请补充单位](docs/pado-evidence/clarify.json)，未调用 EDA |
| 检查一下差分阻抗是否满足 90 欧姆，并检查线宽至少 8 mil | [超出支持范围](docs/pado-evidence/unsupported.json)，未只执行其中一部分 |

运行 `python -B tests/test_pado.py` 进行离线参数校验。运行 `python -B -X utf8 tests/pado_live.py` 在临时工程副本上复跑前四项，使用 Codex CLI 和 EDA。后两项为独立规划实测。本轮使用 Codex CLI 0.177.4，指定模型 `gpt-6.2-sol`。

<a id="overview"></a>

## 读取自己的 PCB（V0.2.1）

在嘉立创 EDA 专业版打开本地 `.eprj3`，激活要读取的 PCB 图页，等图页加载完成。工程无需在 levels 中登记。以下命令在仓库根目录的 PowerShell 中执行，安装位置按本机调整。

```powershell
$eda = 'D:\lceda-pro\lceda-pro.exe'
(& $eda session list | ConvertFrom-Json).value | Where-Object status -eq 'alive' | Format-Table sessionId,title,path
$sid = Read-Host '输入目标窗口的 sessionId'
& $eda invoke --session $sid --code-file (Resolve-Path ./outputs/pcb-overview.js).Path --timeout 45000
```

查看返回的 `value`。当 `status=read` 时，核对工程名和图页名，再查看器件位号及锚点、网络名、铜层直线段数量及线宽范围、板框层折线路径。坐标以 mil 表示，画布坐标等于数据坐标减去 `canvasOrigin`。铜层直线统计包含无网络的线段，不含弧线。空的 `outlinePaths` 只表示没有读到第 11 层折线路径，不能据此断言没有板框。

脚本只读当前图页，不切页、不保存、不评分。原理图或读取不完整时查看 `status=pending` 的原因，切回目标 PCB 后重试。读取成功不代表通过 DRC 或可制造性检查。

本机回归可运行 `python -B -X utf8 tests/overview_live.py`。先按下文安装评分配置，以便同时核对旧模板校验。测试修改第 2 关正确板的临时副本，保存并重开后检查 CN7、3 条网络、16 段铜层直线（7–18 mil）及画布原点 (75, 95)，再切到原理图检查是否保持原页。原始返回保存在 `work/overview-live/`。

<a id="inspect"></a>

## 自定义检查自己的 PCB（V0.2.2）

在嘉立创 EDA 中激活目标 PCB，按上节取得 `$sid`。在仓库根目录运行以下命令。只需 Python、EDA 及同目录下的两个 CLI 文件，无需登记工程、安装关卡或连接模型。示例阈值仅用于演示，请按自己的工艺要求设置。

```powershell
python -B -X utf8 ./outputs/inspect-pcb.py --session $sid --width-mil 10 --edge-mil 25
```

可以省略其中一个阈值。两项都以 mil 为单位，参数最小值为 0.01。判定沿用 0.01 mil 容差，相等通过，铜与板边相切或越界仍算违规。EDA 路径不同时追加 `--eda $eda`。在 EDA 中修改并保存后，保持该 PCB 激活，再执行原命令即可重新读取。

| 输出 | 解释 |
| --- | --- |
| `passed` | 本次所选检查在支持范围内均通过。 |
| `violated` | 在 `checks[].violations` 查看图元 ID、层、网络、实测值和阈值。直线含两端坐标，板边违规另有最近板边的两个端点（数据坐标，mil）。 |
| `pending` | 查看顶层或单项的 `reason`。任一项无法完成时总体待复检，其他已完成项的违规仍保留。 |

`violationCount` 统计违规记录，同一段线违反两项要求会有两条证据。脚本不评分、不修改 PCB，调用方应读取 JSON 的 `status`。CLI 通过显式 `mode=inspect` 复用现有 DFM 检查器，正常评分仍执行原模板校验。

线宽按铜层直线段检查，包含无网络线段。板边检查适用于单一闭合凸直线板框，覆盖直线、普通矩形或椭圆焊盘、圆形过孔和可读取实际线性填充的铺铜。铜层圆弧会使检查待复检。内槽、复杂焊盘、网格铺铜等不在保证范围内。大型工程可能触发 EDA 超时。此结果不能替代完整 DRC 和生产审核。

### 本机复测

运行 `python -B -X utf8 tests/inspect_live.py`。脚本在第 2 关正确板的临时副本上创建未登记工程 `free-routing-test`，仅编辑副本。测试结果保存在 `work/inspect-live/`，已归档的样例见下表。

| 操作 | 实测结果 |
| --- | --- |
| 底层新增一段 6 mil 直线，中心距板框 16 mil | [两项违规](docs/inspect-evidence/before.json)，实测线宽 6、铜边距 13，要求分别为 10、25 mil |
| 同板仅改要求为 6 和 13 mil | [边界值通过](docs/inspect-evidence/relaxed.json) |
| 分别单查，阈值均设为 14 mil | [线宽](docs/inspect-evidence/width.json)和[板边](docs/inspect-evidence/edge.json)各返回一项违规 |
| 同会话替换走线并保存，恢复原阈值 | [复检通过](docs/inspect-evidence/after.json)，最小实测值 10、25 mil |
| 移除副本板框，将线宽要求改为 12 mil | [线宽违规、间距待复检](docs/inspect-evidence/partial.json) |
| 切到原理图 | [待复检](docs/inspect-evidence/schematic.json)，提示激活 PCB |

<a id="diagnose"></a>

## AI 工程诊断与同条件复检（V0.2.3）

在仓库根目录的 PowerShell 中，先按[工程概览](#overview)取得当前会话 `$sid`，保持目标 PCB 激活。使用已登录的 Codex CLI。下例把包含图元信息的报告保存在本地忽略目录，每次新建文件，不会覆盖已有报告。

```powershell
New-Item -ItemType Directory -Force ./work | Out-Null
$baseline = "./work/pado-$(Get-Date -Format yyyyMMdd-HHmmss).json"
python -B -X utf8 ./outputs/diagnose-pcb.py --session $sid --width-mil 10 --edge-mil 25 --save $baseline
```

在 EDA 中修改并保存后，保持同一会话和图页，在同一个 PowerShell 窗口运行下方命令。可追加 `--json` 查看完整证据、建议来源和逐条对比。

```powershell
python -B -X utf8 ./outputs/diagnose-pcb.py --session $sid --width-mil 10 --edge-mil 25 --previous $baseline
```

每次先重新运行 `inspect-pcb.py`。程序按图元类型和 ID 合并证据，按关联违规数降序排列，列出全部问题。每次最多调用一次模型，给首个图元提供建议。诊断提示只包含该图元的类型、检查类型、测量值和阈值等必要信息。没有已知违规时不调用模型。模型不可用或建议未通过校验时，显示「本次提示由模板兜底」。仅需本地检查可直接使用 `inspect-pcb.py`。

对比要求同会话、工程名、PCB 名和 UUID、检查项、阈值及容差，且两次检查均完整。变更要求、切页或待复检会跳过对比。记录按规则和图元标识区分新增、仍存在、未再检出。删除重画可能更换 ID，未再检出不证明原图元仍存在。AI 建议需要结合相邻走线、网络连通性与 DRC 再核对。

### 诊断实测

`python -B -X utf8 tests/diagnose_live.py` 在未登记的临时副本上调用真实模型（本轮使用 Codex CLI 0.177.4，指定 `gpt-6.2-sol`）。[修正前](docs/diagnose-evidence/before.json)同一段线宽 6 mil、铜边距 13 mil，模型建议先向内移线再加宽。[替换走线并保存后](docs/diagnose-evidence/after.json)两项最小值为 10、25 mil，违规记录从 2 降到 0。[放宽阈值](docs/diagnose-evidence/relaxed.json)和[切到原理图](docs/diagnose-evidence/schematic.json)均跳过前后比较。[故意指定不存在的模型程序](docs/diagnose-evidence/fallback.json)验证模板兜底。另可运行 `python -B tests/test_diagnosis.py` 离线核对分组、对比和异常建议处理。

## 项目结构

| 路径 | 内容 |
| --- | --- |
| `outputs/pcb-overview.js` | 无需关卡配置的当前 PCB 只读概览 |
| `outputs/inspect-pcb.py` | 对当前 PCB 按指定阈值运行只读 DFM 检查 |
| `outputs/diagnose-pcb.py` | 调用自由检查和助教，合并同图元证据并比较本地报告 |
| `outputs/pado.py` | 自然语言规划、原文校验、单位换算与复检入口 |
| `outputs/grade-level2.js`、`outputs/level2-tutor.py`、`outputs/read-j1.js` | CLI 评分、助教和 J1 角度单读入口 |
| `outputs/pcb-layout-level2-web/` | 本地演示页及其评分、助教入口 |
| `outputs/layout-level2-{correct,j1-reversed,missing-led-a}/` | 第 2 关三份原板 |
| `outputs/keepout-fixtures/`、`outputs/dfm-fixtures/` | 禁布区四份、DFM 五份可编辑对照板 |
| `docs/`、`tests/` | 交付文档、复跑入口、原始回包和模板测试 |

## 安装与运行

需要 Python 3.11、嘉立创 EDA 专业版桌面端（半离线模式，实测 4.1.128），以及可用的 Codex CLI 会话来生成助教提示。从仓库根目录在 PowerShell 运行以下命令。

```powershell
python -B -X utf8 ./outputs/pcb-layout-level2-web/install-levels.py
python -B -X utf8 ./outputs/pcb-layout-level2-web/server.py
```

打开 [本地练习页](http://127.0.0.1:8765/)，选择练习板，在 EDA 修改并保存，再点「重新检查」。如需指定 EDA 安装位置，以 `--eda` 参数传入 `lceda-pro.exe` 的完整路径。

首次克隆和移动目录后都要重新运行 `install-levels.py`。EDA 的 `--code-file` 执行环境需要安装脚本先绑定 `levels/` 的绝对路径。

## CLI 复测

完成绑定后，从仓库根目录重跑全部回归。入口会分别打开 12 份原始样板、重复重开边界板、修正四份临时副本并验证待复检分支和提示模板。新运行的原始返回存入控制台给出的 `work/delivery-replay/` 子目录。

```powershell
python -B -X utf8 ./docs/replay-acceptance.py --all
```

单个工程的完整命令、图页要求和异常分支见[测试案例](docs/测试案例.md)。第 2 关两份故障板会分别比对 `--level 1` 和 `--level 3` 输出，忽略运行用量计数。

| 工程目录 | 应观察到的现象 |
| --- | --- |
| `outputs/layout-level2-correct/` | 五项都通过，100 分，助教提示可以提交本关。 |
| `outputs/layout-level2-j1-reversed/` | J1 归一化角度为 270°，目标为 90°，朝向项扣 20 分，其余项通过。 |
| `outputs/layout-level2-missing-led-a/` | `LED_A` 报告 `R1.2` 到 `D1.1` 未接通，网络项扣 10 分，其余项通过。 |

在各自的练习副本里保存修正并复检，J1 反向板应从 80 分升到 100 分，漏线板应从 90 分升到 100 分。两次提示都应更新为可以提交本关。证据和对照步骤见[第 2 关复测记录说明](docs/level2-verification.md)。

## 关卡配置

配置均位于 `outputs/pcb-layout-level2-web/levels/`。

| 配置文件 | 用途 |
| --- | --- |
| [level2.json](outputs/pcb-layout-level2-web/levels/level2.json) | LED 示范板的五项评分和助教提示 |
| [keepout-demo.json](outputs/pcb-layout-level2-web/levels/keepout-demo.json) | 禁布区对照工程，覆盖器件、走线、压边和复检 |
| [dfm-demo.json](outputs/pcb-layout-level2-web/levels/dfm-demo.json) | 最小线宽、铜到板边间距和复合违规扣分去重验证 |

| 字段 | 用途 |
| --- | --- |
| `id`、`title`、`projects`、`copyNamePattern`、`default` | 关卡标识、工程关联、副本匹配及默认配置。 |
| `pcb`、`template` | 图页、板框、器件、焊盘网络和设计规则核对。 |
| `edaChecks`、`pending` | EDA 检查状态与待复检提示。 |
| `rules` | 规则顺序、检查器类型、目标、判定参数、分值和证据字段。 |
| `maximum`、`passing` | 满分与通关条件，`all_rules` 要求每项均通过。 |
| `rules[].hint`、`tutor` | 提示优先级和三层诊断模板，模板可插入实测证据。 |

使用已有检查类型和已有 EDA 工程时，新增一道题只需在 `outputs/pcb-layout-level2-web/levels/` 新增一份 JSON 配置。登记唯一的工程名和图页，填写核对项、规则分值及提示模板，然后用原 CLI 命令打开对应工程验证。评分脚本下次运行时会自动加载配置。

## 禁布区检查器

[验证配置](outputs/pcb-layout-level2-web/levels/keepout-demo.json) 和 [四份可编辑验证工程](outputs/keepout-fixtures/) 用来验证 `region_exclusion` 检查器。检查一条规则时，给出命中保留区的器件或走线及其定位坐标。

| 字段 | 用途 |
| --- | --- |
| `target` | 区域标识，用于证据和三级提示。 |
| `parameters.canvasRectMil`、`authoredOriginMil` | 题面画布矩形与编题时的原点偏移。两者相加得到固定数据矩形。 |
| `parameters.primitiveTypes`、`copperLayers` | 图元白名单支持 `Component`、`Line` 和 `Via`。`Line` 还必须在指定铜层。 |
| `parameters.toleranceMil` | 矩形向四边扩张的距离。铜边相切或图元压边算违规。 |
| `points`、`evidence`、`hint` | 规则分值、区域与图元证据字段、三级提示关联。 |
| `pcb.requireActive` | 要求当前标签页是目标 PCB。切到原理图后返回待复检。 |

验证工程的题面范围是画布 X 300–450、Y 120–200 mil。原点偏移为 `(200, 150)` mil，所以 API 查询的数据矩形是 X 500–650、Y 270–350 mil，查询时再向外加 1 mil。证据同时给出数据坐标和按当前画布原点换算的定位坐标。见[本机接口探测](docs/api-probe.md)。

可按[禁布区器件案例](docs/测试案例.md#4-禁布区器件违规板)和[走线穿越案例](docs/测试案例.md#5-禁布区走线穿越板)在各自的 EDA 会话激活 PCB1 并运行。

正确板应通过。器件板会给出 R1 位号和锚点，走线板会给出走线 ID 和端点，边界板应稳定报告压边。修正请使用可编辑的测试副本，在同一 EDA 会话保存并复检。模型回复不符合结构或已配置的逐字模板时，助教会返回按当前证据填写的模板，CLI 记录「本次提示由模板兜底」。见[原始返回与逐字段对照](docs/keepout-evidence/)。

可用 `python -B -X utf8 tests/test_keepout_tutor.py` 重跑模型回复兜底和模板插值测试。这个测试使用模拟模型回复和已保存的第 2 关分项证据。

## DFM 检查器

[DFM 验证配置](outputs/pcb-layout-level2-web/levels/dfm-demo.json)和[五份 EDA 对照板](outputs/dfm-fixtures/)用来验证最小线宽、铜到板边间距，以及同一走线同时命中既有禁布区时的扣分。

| 字段 | 用途 |
| --- | --- |
| `min_trace_width` | 读取指定铜层上每段 `Line` 的 `getState_LineWidth()`，逐段比较 `thresholdMil`。 |
| `copper_to_board_edge` | 从工程板框路径量到铜外缘。白名单支持直线 `Line`、基础 `Pad`、`Via` 和已重建的实心 `Pour`。 |
| `parameters.primitiveTypes`、`copperLayers` | 图元类型和铜层白名单。通孔焊盘和过孔参与外缘检查。 |
| `parameters.thresholdMil`、`toleranceMil`、`allowEdgeContact` | 设定阈值、浮点容差和板边接触策略。实测值等于阈值通过，越出板边算违规。本配置不允许铜边接触板框。 |
| `points`、`evidence`、`hint` | 声明分值、证据字段与提示模板。每条 DFM 规则独立输出 ID、类型、层或网络、定位坐标、实测值和阈值。 |
| `deductionGroup` | 同组同一 ID 按配置顺序扣一次。仅包含已扣分 ID 的后续规则保留失败状态和自身证据，并标记 `deductionWaived`。五份验证板中，线宽和禁布区规则同组。 |

运行命令见[板边间距、复合违规和边界案例](docs/测试案例.md#6-dfm-板边间距违规板)。对照板的阈值分别为线宽 10 mil 和铜到板边 25 mil。边界板两项恰好等于各自阈值。复合板修正时请使用副本，并在同一个 EDA 会话保存和复检。

板框从 11 层折线读取，计算用数据坐标 mil，证据另给出画布坐标。已填充的铺铜路径要乘 10 换算为 mil。检查器支持单闭合凸直线板框、基础矩形和椭圆焊盘、圆形过孔外缘及直线轮廓的实心铺铜。弧形板边、内槽、复杂焊盘、弧线铜和网格铺铜超出当前验证范围。未能读取必要几何或遇到 EDA 多边形错误时返回待复检，分数为空。详见[接口探测](docs/api-probe.md)与[原始返回和回归对照](docs/dfm-evidence/)。

`python -B -X utf8 tests/test_dfm_tutor.py` 使用实际评分记录与模拟模型回复，验证两个 DFM 模板的插值和兜底。

## 模型接入记录

| 项目 | 本机实测 |
| --- | --- |
| 接入路径 | OpenAI Codex CLI，由现有助教在同一 EDA 会话评分后调用 |
| 模型与版本 | 回包的模型 ID 为 `gpt-6.2-sol`。服务端构建号未出现在回包中，实测客户端为 `codex-cli 0.174.0-alpha.17` |
| 真实测试样例 | J1 反向板 **80** 分并解释 270° 与 90°，漏线板 **90** 分并定位 `LED_A` 两个端点。禁布区提示定位 R1 及穿越走线，DFM 板边 **55** 分并解释 13/25 mil。复合板同会话修正 **65 → 100** 后提示可提交。 |
| 记录 | [第 2 关分层提示](docs/dfm-evidence/level2/after/) · [禁布区提示](docs/keepout-evidence/boards/) · [DFM 提示和更新](docs/dfm-evidence/boards/) |

从仓库根目录检查本机 CLI 版本并运行代表性模型样例。复跑入口会在一个 EDA 会话内实际调用助教的 `--level 1` 与 `--level 3`，并比对归档提示。

```powershell
codex --version
python -B -X utf8 ./docs/replay-acceptance.py --case layout-level2-j1-reversed
```

其余样例的独立命令、对应工程与预期提示见[测试案例](docs/测试案例.md)，同会话修正后的模型输出包含在全量回归中。

## 已知限制与降级策略

- 板边检查依赖单一、闭合的凸直线板框。弧形板边、内槽、复杂焊盘、弧形走线与网格铺铜尚未覆盖。
- 图页错误、模板改动、检查结果不完整或 EDA 抛出多边形异常时，返回「待复检」并保留原因，分数为空。
- 模型回包结构或逐字模板校验失败时，助教改用当前证据填充的模板，并记录「本次提示由模板兜底」。模型进程本身执行失败时，返回 CLI 错误。
