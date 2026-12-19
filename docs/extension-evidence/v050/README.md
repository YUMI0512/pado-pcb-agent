# Pado 0.5.0 直连接口探测

本轮保留 Pado Agent 0.4.4 与原 Codex Bridge。0.5.0 是独立探测包的版本号。探测包仅向固定的本机模拟服务发请求，不访问工程、不输入真实密钥、不调用外部模型。没有在 EDA 中安装探测包。下列安装版行为仍待核实。

## 结论与边界

| 项目 | 实测 | 对下一版的影响 |
| --- | --- | --- |
| 请求格式 | EDA 专业版 4.1.128 CLI 传递自定义 Authorization、JSON 内容类型和非流式 messages 请求。模拟返回可解析。 | 可继续试验 Chat Completions 兼容接口。不能据此宣称厂商模型接通。 |
| 跨域 | 本机 CLI 请求未观察到 OPTIONS，缺少 CORS 响应头仍成功。Edge 从本地文件发跨域请求时执行预检，缺许可时未发出 POST。 | 安装版按官方要求处理外部交互权限和跨域问题，不能从 CLI 推断。 |
| 异常 | 401、429、503、无效 JSON、慢响应可分别识别。 | 超时仅停止等待，不能保证取消服务端请求。下一版不应自动重发计费请求。 |
| 权限关闭 | Edge 注入抛错的 EDA 接口，页面给出权限、网络和离线指引。无法从异常唯一判定是权限关闭。 | 使用者自行决定是否允许外部交互。不自动开启，不自动改用其他服务。 |
| 普通配置 | CLI 用唯一键写入 demo-theme，读回一致且删除返回 true。本机接口说明称仅限扩展，实测 CLI 也成功。 | 该结果只证明可读写普通配置。未找到文档承诺的凭据保险库或静态加密保障。 |

[本机接口摘要](local-api.json) · [CLI 返回](transport.json) · [模拟服务收到的 CLI 请求摘要](cli-requests.json) · [打包页回放](browser.json) · [浏览器请求摘要](browser-requests.json)

模拟服务器最初只读 Content-Length，导致 CLI 请求被误判为正文为空。核对后发现 CLI 使用分块传输。修正解析后，服务确认正常请求头与正文均符合约定。记录只包含类型、布尔校验和状态，不保留请求头值。浏览器测试使用真实跨域 fetch 与模拟 EDA 权限和存储。Edge 虚拟时钟等待网络时会暂停，因此慢响应还在虚拟时钟中额外延后交付。CLI 的超时测试由服务端真实延迟触发。

## 厂商端点预检

按 [DeepSeek 官方示例](https://api-docs.deepseek.com/zh-cn/) 的路径，仅对 https://api.deepseek.com/chat/completions 发送无凭据 OPTIONS，声明预期方法 POST 和请求头 authorization、content-type。没有发送消息正文或付费请求。三种候选 Origin 均返回 200，并允许相应方法和请求头。见[筛选后的响应头](deepseek-options.txt)。这三个值是对照输入，未确认安装版的实际 Origin。预检结果只代表本次网络环境和时间，不证明真实 POST、鉴权、模型选择或生成结果。

## 凭据决策

建议第一版仅在当前浮窗内存中保留用户输入的密钥，关窗不恢复。模型名等非敏感偏好可在验证后存入普通配置。密钥不进入工程、扩展包、localStorage、日志或错误提示。发送前显示服务域名，切换域名后清空密钥，真实服务仅用 HTTPS。会话内存仍可能受到宿主或插件脚本风险影响。若要长期记住密钥，需要另行验证系统凭据库方案。

依据为 [嘉立创 EDA 外部请求说明](https://prodocs.lceda.cn/cn/api/reference/pro-api.sys_clienturl.request.html)、[扩展配置接口](https://prodocs.lceda.cn/cn/api/reference/pro-api.sys_storage.html) 和 [OWASP 本地存储建议](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html#storage-apis)。

## 复跑

在仓库根目录运行。需要 Python 3.11、Edge 和嘉立创 EDA 专业版，测试报告写入 work/model-probe。

```powershell
python outputs/model-probe/build.py
python tests/model_live.py
python tests/test_model_probe.py
```

CLI 自动使用临时 PCB 副本和随机回环端口。Edge 测试从打包页调用模拟宿主，在两种权限状态下运行，不安装扩展。

[独立探测包](../../../outputs/pado-model-probe.eext)仅供后续开发验证。安装版复测须单独启动 tests/model_fixture.py 提供 127.0.0.1:18769 上的模拟服务，导入独立包后在 PCB 菜单选择「高级 → Pado API Probe → 本机接口探测」。分别记录默认权限和用户主动开启外部交互后的结果。服务最长运行 20 分钟，可按 Ctrl+C 停止。上述安装版步骤未执行。
