# Pado 0.4.4 修改后复检

在专业版 4.1.128 的独立 PCB 会话中读写临时副本。下图是 Edge 加载打包页、回放本轮真实测量的结果，未覆盖安装本机 0.4.2。右图前先恢复测试段为 6 mil，以验证不同图元之间的违规替换。

![规则违规和飞线分别对比](recheck.png)

## 同会话实测

| 顺序与 CLI 返回 | 保存的修改 | 所选规则违规 | 全板飞线 | 复检结论 |
| --- | --- | --- | --- | --- |
| [初检](thin.json) | [目标段设为 6 mil](thin-edit.json) | 1 | 0 | LED_A 低于 8 mil |
| [直接复检](unchanged.json) | 未修改 | 1 → 1 | 0 → 0 | 同一条违规仍存在 |
| [单独下移](alone.json) | [目标段加宽至 8 mil，Y 减少 20 mil](alone-edit.json) | 1 → 0 | 0 → 1 | 原线宽问题已解决，出现 LED_A 飞线 |
| [接回邻段](joint.json) | [邻线起点 Y 改至 495 mil](joint-edit.json) | 0 → 0 | 1 → 0 | 上一步的飞线消失 |
| [恢复测试条件](reset.json) | [还原位置并把目标段设为 6 mil](reset-edit.json) | 0 → 1 | 0 → 0 | 新增目标段线宽违规 |
| [违规总数相同](replace.json) | [目标改为 8 mil](replace-edit.json)，[邻段改为 5 mil](new-thin.json) | 1 → 1 | 0 → 0 | 原问题已解决，另一段新增违规 |
| [最终复检](final.json) | [邻段恢复 15 mil](restore.json) | 1 → 0 | 0 → 0 | 所选规则通过，未见飞线 |

本次阈值为最小线宽 8 mil、铜到板边 20 mil。目标图元为 6edbd673b106d30b，相邻图元为 bce841db073ba68f。两者即单独移动后飞线的两端。每份检查 JSON 的 value.current 是当次检查结果、标准化的飞线端点和铜层直线信息，value.delta 是相对上一步的变化。测试证据不进入安装包。

## 复跑

在仓库根目录执行以下命令。使用 Python 3.11、Edge 和嘉立创 EDA 专业版桌面端。实测脚本复用临时桥接测试框架，需空闲的本机 18765 端口，无需调用模型。

```powershell
python outputs/pado-extension/build.py
python tests/revision_live.py
python tests/test_review_dom.py
python -m unittest discover -s tests -p "test_*.py"
```

实测输出写入 work/revision-live。测试脚本只修改副本，插件复检只读。浏览器测试固定使用本目录已存的 CLI 记录，另外模拟飞线分页不完整、端点缺失、端点方向颠倒、换网、图元缺失和从不完整检查恢复。网页与助教服务均不需要启动。

## 适用范围

- 比对的是最近一次有效检查和当前工程。重新检查会重置历史，未保存跨会话进度。
- 飞线可能因 EDA 重新选择连接端点而变化。新增飞线记录提示需要核查，不直接断言某次移动是唯一原因。无飞线也不能排除短路、错误网络归属或设计意图问题。
- 原 ID 消失、同图元换网或无法核对原图元时，变化归入待核对。切图页或工程会拒绝复检。请在完成编辑、画布稳定后操作。
