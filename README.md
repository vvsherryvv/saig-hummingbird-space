# 江岸区蜂鸟创意 · 活动与空间布置智能工作台（SAIG 2026 T05 · #26–#29 全栈交付）

> **参赛选手**：盛洁熠  
> **赛题方向**：T05「江岸区蜂鸟创意」全 4 单（`#26`–`#29`，共 300 分：S×1 + A×1 + B×2）  
> **合规声明**：全部效果图均标注「效果示意 · 非实景拍摄」；历史报价单、现场验收照片与设计原稿均纯本地处理严禁外传；零硬编码 API Key，详见 [DISCLOSURE.md](./DISCLOSURE.md)。

---

## 一、1 分钟本地启动（已内置前端构建产物，克隆即跑）

```bash
pip install -r requirements.txt
./run.sh
```

启动后访问：**http://127.0.0.1:8812**（手机同局域网访问 `http://<本机IP>:8812` 可直接进行现场 3 步拍照打卡）。

---

## 二、全 4 单交付物索引（#26–#29）

| 订单 | 赛题名称（分值） | 导师说明（1页） | 核心离线成品 | 关键截图（各5张） |
| :--- | :--- | :--- | :--- | :--- |
| **#26** | 活动布置方案智能体（S · 100分） | [ORDER_26_说明.md](./deliverables/ORDER_26_说明.md) | [2个场地完整成品（Word+Excel+效果示意）](./deliverables/venue_outputs) | [screenshots/order_26](./deliverables/screenshots/order_26) |
| **#27** | 物料清单和报价自动核算（A · 80分） | [ORDER_27_说明.md](./deliverables/ORDER_27_说明.md) | 8类错漏确定性审计 + 5处错漏一键测试 + Excel上传查漏 | [screenshots/order_27](./deliverables/screenshots/order_27) |
| **#28** | 施工进度和现场验收打卡（B · 60分） | [ORDER_28_说明.md](./deliverables/ORDER_28_说明.md) | [施工验收进度表.xlsx](./deliverables/SAIG主会场_施工验收进度表.xlsx) | [screenshots/order_28](./deliverables/screenshots/order_28) |
| **#29** | 设计稿一键出印刷文件（B · 60分） | [ORDER_29_说明.md](./deliverables/ORDER_29_说明.md) | [10份带出血/裁切线/材质标注成品PDF](./deliverables/print_pdfs) | [screenshots/order_29](./deliverables/screenshots/order_29) |

---

## 三、自动化测试验证

```bash
pytest tests/test_hummingbird.py -v
```

覆盖：2 个场地方案与新场地生成、Word/Excel 导出、人民币大写边界与 5 处错漏/外部 Excel 查漏、3 步打卡视觉比对（合规/错版/空场）、以及用 `pypdf` 逐一验算 10 份 PDF 的 `/MediaBox`、`/BleedBox`、`/TrimBox` 毫米尺寸与 DPI 达标状态。
