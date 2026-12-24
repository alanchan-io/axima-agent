# Open WebUI + Axima Agent 接入指南

用 **Open WebUI（MIT 许可证）** 作为现代聊天界面，接入 Axima 的三个独立 Agent。
界面是成熟的开源方案，底层是 Axima 自己的 Agent（品牌、三 Agent、MCP、压缩都是自己的东西）。

## 架构

```
浏览器 ──► Open WebUI (localhost:8080) ──► Axima OpenAI API (localhost:8001) ──► Axima Agent
              (MIT 现代界面)              (自研适配层)                      (daily/coding/office)
```

## 步骤

### 1. 安装 Open WebUI（MIT）
```bash
pip install open-webui
```

### 2. 启动 Axima OpenAI API（自研适配层）
```bash
py webui/axima_openai_api.py
```
默认 `http://127.0.0.1:8001/v1`，API Key `sk-axima-local`，模型：
- `axima-daily` 日常助手
- `axima-coding` 代码助手
- `axima-office` 办公助手

### 3. 启动 Open WebUI
```bash
open-webui serve --port 8080
```
打开 `http://localhost:8080`。

### 4. 在 Open WebUI 里添加 Axima 连接
设置 → 连接（Connections）→ OpenAI API：
- API Base URL: `http://127.0.0.1:8001/v1`
- API Key: `sk-axima-local`
- 保存后，模型列表出现 `axima-daily/coding/office`

### 5. 加自己的品牌
Open WebUI 支持自定义：
- 设置 → 外观 → 应用名改成 "Axima Agent"
- 自定义 Logo / 主题色
- 这三个模型就是 Axima 自己的三个 Agent

## 自己的东西（Axima 特色）

- 三个独立 Agent（每个有自己的 workflow/rules）
- 工具循环 + 风险操作确认
- ContextCompress 上下文压缩
- MCP 工具接入
- 跨项目记忆（axima-mem）

## 验证

```bash
curl http://127.0.0.1:8001/v1/models -H "Authorization: Bearer sk-axima-local"
```
应返回三个 axima-* 模型。

## 许可证

- Open WebUI: MIT（https://github.com/open-webui/open-webui/blob/main/LICENSE）
- Axima 适配层与 Agent: 自研
