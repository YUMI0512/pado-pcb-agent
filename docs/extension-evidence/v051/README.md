# V0.5.1 双服务验证

在仓库根目录用 Windows、Python 3.11 和 Edge 运行。第三条还需要嘉立创 EDA 专业版 CLI。测试不需要真实 API Key。

```powershell
python outputs/pado-extension/build.py
python -m unittest discover -s tests -p "test_*.py"
python tests/deepseek_live.py
```

- 单元测试 15 项通过。浏览器测试还会执行原有浮窗回放。新增的 [Edge 测试](../../../tests/test_deepseek_dom.py) 解包正式插件，在临时页面注入模拟传输层和 v036 留存的测量、连接记录。已验证模型列表、需求校验、mm 换算、违规建议、追问上下文、复检、危险建议回退、切换清空及网络错误、401、402、429、503。模拟密钥仅出现在请求头中。这里复用历史连接记录，不代表本次现场测到了两个焊盘。
- [EDA CLI 测试](../../../tests/deepseek_live.py) 在独立的 dfm-demo-width 工程副本上用实际 EDA API 读取并测量。仅在测试脚本内将服务地址替换为临时回环地址，真实传输经过 sys_ClientUrl.request。GET 和三次 POST 均通过。模型列表、规则提取结果、建议和回答由测试服务模拟，走线实测 6 mil，低于要求的 8 mil。空间状态为 unknown，不能推出有足够的移动空间或不会断线。见 [CLI 原始返回](direct-model.json)。复跑记录在 work/direct-live/。
- 未覆盖安装，不涉及用户工程。没有向 DeepSeek 发送真实推理请求。真实服务鉴权、计费、回复质量与安装后前台联网尚待验证。模型列表查询仅确认返回包含目标模型。规则校验不能消除自然语言歧义，建议安全检查只能拦截部分明显的过度承诺，修改后仍需自行核对飞线和 DRC。
