# 校园课程智能问答系统

基于大语言模型（LLM）+ 检索增强生成（RAG）的校园课程智能问答系统。面向学生，提供课程知识点答疑、学习规划建议、课程信息咨询与**私有课程资料问答**，支持多轮上下文对话与问答记录管理。

## 功能特性

- 💬 **课程智能问答**：自然语言提问，LLM 生成开放式回答（不再死板匹配 FAQ）
- 📚 **知识库检索问答（RAG）**：上传 UTF-8 TXT、Markdown、文字型 PDF（单份最大 10 MB），检索资料并展示参考片段；PPT 需先导出为上述格式
- 🧠 **多轮对话记忆**：延续上下文，模拟真实师生答疑
- 🗂 **问答记录管理**：历史对话保存、查看、删除
- 🖥 **简洁 Web 界面**：单页聊天界面，含来源标注、知识库管理、模型状态提示

## 技术栈

| 层次 | 技术 |
|------|------|
| 后端 | Python + FastAPI |
| 大模型 | DeepSeek 云端 API（默认）或 Ollama 本地 Qwen2.5 |
| 向量检索 | Ollama `nomic-embed-text` + 余弦相似度（NumPy） |
| 前端 | 原生 HTML + CSS + JavaScript |
| 数据库 | SQLite |

## 目录结构

```
project/
├── app/                    # 后端
│   ├── main.py             # 应用入口
│   ├── config.py           # 全局配置
│   ├── llm.py              # LLM 调用封装（DeepSeek / Ollama）
│   ├── rag.py              # 文档加载 / 切片 / 向量化 / 检索
│   ├── db.py               # SQLite 数据访问层
│   └── routers/            # 接口路由（chat / knowledge / history / meta / feedback / settings）
├── static/                 # 前端页面
│   ├── index.html
│   ├── style.css
│   ├── app.js
│   └── vendor/             # 本地 Markdown / KaTeX 组件、字体与许可证
├── data/
│   ├── sample/             # 示例课程资料
│   ├── uploads/            # 上传文件（临时）
│   ├── knowledge/          # 向量库持久化
│   └── app.db              # SQLite 数据库
├── docs/系统设计说明书.md
└── requirements.txt
```

## 快速开始

### 1. 环境准备

- Python 3.10+
- 已安装 [Ollama](https://ollama.com/) 并启动（Windows 下安装后默认开机自启）
- 一个 DeepSeek API Key（推荐）：到 https://platform.deepseek.com 注册并创建 API Key

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置对话大模型（二选一）

**方案 A：云端 OpenAI 兼容 API（默认，推荐）**

复制 `.env.example` 为 `.env`，填入你的 Key：

```env
LLM_API_KEY=你的Key
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=https://api.deepseek.com
LLM_API_MODEL=deepseek-chat
LLM_HTTP_PROXY=
```

这些配置也可用于其他兼容 OpenAI Chat Completions 格式的服务。更换服务时，填入服务商提供的 API Key、Base URL 和模型名，`LLM_PROVIDER` 保持为 `openai_compatible`。Base URL 填 API 根地址，不要填写 `/chat/completions`，程序会自动拼接接口路径；是否需要 `/v1` 以服务商文档为准。旧版 `DEEPSEEK_*` 配置名仍然兼容。

只需再拉取向量化模型（用于 RAG 检索）：

```bash
ollama pull nomic-embed-text  # 向量化模型（约 274MB）
```

**方案 B：本地 Ollama（免费离线，但小模型可靠度较低）**

```bash
ollama pull qwen2.5:7b        # 对话大模型（约 4.7GB）
ollama pull nomic-embed-text  # 向量化模型（约 274MB）
```

并在 `.env` 中设置 `LLM_PROVIDER=ollama`。

> 内存不足 16GB 时，可换更小的 `qwen2.5:3b`（修改 `.env` 中的 `LLM_MODEL`）。

### 4. 自己修改 API、模型和代理

运行时可直接在页面左下角点击「模型与 API 设置」，切换云端 API 或 Ollama、修改模型、地址、密钥和代理。点击「保存并测试连接」后，新问题立即使用新设置，无需重启；设置会同时保存到项目根目录的 `.env`。

也可以手动编辑 `.env`，这种方式保存后需要重启 FastAPI 服务：

```env
LLM_PROVIDER=openai_compatible
LLM_API_KEY=你的服务商密钥
LLM_BASE_URL=https://服务商提供的API根地址
LLM_API_MODEL=服务商提供的模型名称
LLM_HTTP_PROXY=
```

- 更换 API Key：只改 `LLM_API_KEY` 等号右侧，不要加引号或空格。
- 更换 API 服务：改 `LLM_BASE_URL` 和 `LLM_API_MODEL`。部分兼容服务的地址以 `/v1` 结尾，按服务商文档填写。
- 默认直连：`LLM_HTTP_PROXY=` 留空。程序会忽略系统代理变量，避免失效的 `127.0.0.1:9` 影响请求。
- 使用代理：填写正在运行的代理地址，例如 `http://127.0.0.1:7890`。端口以代理软件实际显示的 HTTP 端口为准。
- 切换本地模型：设置 `LLM_PROVIDER=ollama`、`LLM_MODEL=qwen2.5:7b`，并确保 Ollama 已启动且模型已下载。

API Key 只保存在本机 `.env` 中，不要贴到聊天、截图、报告或公开代码仓库；`.env` 已加入 `.gitignore`。

逐步操作说明见 [API 配置与故障排查](docs/API配置与故障排查.md)。

### 5. 启动服务

```bash
python -m tools.start_project
```

或在 Windows 下双击 `run.bat`。

启动器会检查本地向量服务，并读取 Windows 用户环境中的 `OLLAMA_MODELS`（当前电脑的模型在 D 盘）。如果默认服务没有加载所需模型，会检查备用本地端口 11435；已有正确服务时直接复用，不下载模型。也可以直接运行 `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`，此时需自行启动 Ollama 并配置正确的 `OLLAMA_HOST`。停止网页服务在其窗口按 `Ctrl+C`，重新运行再次双击 `run.bat`，浏览器按 `Ctrl+F5` 刷新。

### 6. 使用

- 打开浏览器访问 **http://127.0.0.1:8000**
- 点击左侧「导入示例」一键导入课程资料，或上传自己的 txt/md/pdf
- 在输入框提问，勾选「知识库检索」即可进行课程资料专属问答
- 接口文档：**http://127.0.0.1:8000/docs**

## 主要接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/chat` | 课程问答（含 RAG 与多轮对话） |
| POST | `/api/chat/stream` | 流式问答；只有完整回答才保存历史 |
| GET | `/api/conversations` | 会话列表 |
| GET | `/api/conversations/{id}/messages` | 会话消息 |
| DELETE | `/api/conversations/{id}` | 删除会话 |
| POST | `/api/knowledge/upload` | 上传课程资料 |
| GET | `/api/knowledge/documents` | 文档列表 |
| DELETE | `/api/knowledge/documents/{id}` | 删除文档 |
| POST | `/api/knowledge/import-sample` | 导入示例资料 |
| GET | `/api/health` | 健康检查（模型就绪状态） |
| GET / PUT | `/api/settings/llm` | 查看非敏感设置并保存模型/API 配置 |
| POST | `/api/settings/llm/test` | 测试当前模型 API 连通性 |
| POST | `/api/messages/{id}/feedback` | 提交回答质量反馈 |
| GET | `/api/feedback/summary` | 查看反馈统计 |

## 常见问题

**Q：提示「未配置 LLM_API_KEY」？**
A：在页面左下角「模型与 API 设置」中填入 Key 并保存；也可在项目根目录 `.env` 中配置，手动修改后需要重启服务。旧项目也可以继续使用 `DEEPSEEK_API_KEY=`。

**Q：提示「无法连接云端模型 API」或 ProxyError？**
A：确认 `LLM_HTTP_PROXY` 是否留空。留空时程序会直连，不读取系统代理；需要代理时，确认代理软件正在运行，并填写它显示的 HTTP 代理地址。截图中的 `127.0.0.1:9` 表示程序尝试连接本机 9 端口的代理，但该端口没有代理服务。

可在 PowerShell 查看系统代理：

```powershell
Get-ChildItem Env:HTTP_PROXY,Env:HTTPS_PROXY,Env:ALL_PROXY -ErrorAction SilentlyContinue
```

只清除当前 PowerShell 窗口的代理变量：

```powershell
Remove-Item Env:HTTP_PROXY,Env:HTTPS_PROXY,Env:ALL_PROXY -ErrorAction SilentlyContinue
```

检查后端实际读到的配置：浏览器打开 `http://127.0.0.1:8000/api/health`，查看 `provider`、`llm_model` 和 `llm_status`。云端的 `configured` 只表示密钥已填写；真实连通性需在页面「模型与 API 设置」中执行连接测试。修改 `.env` 后在运行服务的窗口按 `Ctrl+C`，再用启动命令重启；浏览器按 `Ctrl+F5` 强制刷新。

**Q：返回 401、402、404 或 429？**
A：通常分别检查密钥/权限、账户余额、模型名或 Base URL、请求频率限制，具体以所用服务商文档为准。

**Q：想改回本地 Ollama？**
A：把 `.env` 中的 `LLM_PROVIDER` 改为 `ollama`，并 `ollama pull qwen2.5:7b` 后重启。

**Q：提示「无法连接 Ollama 服务」？**
A：确认 Ollama 已启动（Windows 托盘图标），或 `ollama serve` 手动启动。

**Q：想调整检索参数（TOP_K、温度等）？**
A：在 `.env` 中添加 `TOP_K=4`、`TEMPERATURE=0.4`、`MAX_TOKENS=1200` 等配置；可调整项及默认值见 `app/config.py`。模型达到输出长度上限会明确报错，不把截断文本保存成完整回答。

系统会在回答下方显示本次命中的课程资料。展开来源可以查看片段摘要和相关度；如果没有命中资料，界面会标明“本回答未引用课程资料”，避免把通用回答误认为课程资料结论。

## 验证与使用边界

安装测试依赖：`pip install -r requirements-dev.txt`；执行自动回归检查：`python -m unittest discover -s tests -v`。真实 API 检查：`python -m tools.verify_live`；真实上传与 RAG 检查：`python -m tools.verify_rag`。后两项使用已配置的模型 API，会产生少量正常调用费用，测试数据使用临时数据库。Windows Chrome 页面检查：`python tests/ui_browser_check.py`。

测试记录见 [项目检查与测试记录](docs/项目检查与测试记录.md)。公式组件、字体和 Markdown 组件随项目提供，页面显示不再依赖外部 CDN；云端问答仍需要网络。上传和课程资料检索仍依赖本地向量模型，未连接时可取消勾选知识库进行普通问答。

当前系统面向单机实训演示，没有用户登录和多用户权限隔离。检索参考表示片段被用于提示词，不代表每个结论都已经核实；检索分数不是正确率。模型回答仍需结合原始资料判断。课程安排没有资料依据时应说明无法确认。

对话记录、资料索引在本机保存；选择云端模型时，问题、近期历史和检索命中的资料片段会发送给配置的服务商。需要完全本地处理时，可切换 Ollama 对话模型。
