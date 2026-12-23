# API 配置与故障排查

本项目支持在网页左下角「模型与 API 设置」中直接修改服务类型、API Key、Base URL、模型名和代理。点击「保存并测试连接」后，新发起的问答会立即使用新配置，无需重启；配置会保存到项目根目录的 `.env`。也可以手动编辑 `.env`，手动修改后需要重启 FastAPI。

## 找到并编辑配置

网页内修改是推荐方式。需要手动管理时：

1. 打开 `D:\Desktop\project` 文件夹。
2. 找到 `.env` 文件。若资源管理器没有显示它，在「查看」中打开「隐藏的项目」。
3. 用记事本或 VS Code 打开 `.env`，按下面的配置填写：

```env
LLM_PROVIDER=openai_compatible
LLM_API_KEY=服务商提供的API密钥
LLM_BASE_URL=https://服务商提供的API根地址
LLM_API_MODEL=服务商提供的模型名称
LLM_HTTP_PROXY=
```

DeepSeek 的常用配置是：

```env
LLM_PROVIDER=openai_compatible
LLM_API_KEY=你的密钥
LLM_BASE_URL=https://api.deepseek.com
LLM_API_MODEL=deepseek-chat
LLM_HTTP_PROXY=
```

每个配置项单独占一行，等号前后不要加空格或引号。Base URL 填服务商文档提供的地址，不要附加 `/chat/completions`；程序会自动补上。是否需要 `/v1`，以服务商文档为准。服务商还必须兼容 OpenAI Chat Completions 格式。

旧配置也继续可用：`DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL`、`DEEPSEEK_HTTP_PROXY`。若通用配置和旧配置同时存在，优先使用 `LLM_*` 通用配置。

## 重启并检查

在运行项目的终端窗口按 `Ctrl+C` 停止服务，再打开 PowerShell 执行：

```powershell
Set-Location D:\Desktop\project
python -m tools.start_project
```

浏览器打开 `http://127.0.0.1:8000/api/health`，检查 `provider`、`llm_model`、`llm_status`、`ollama_host`。云端显示“配置已填写”只表示存在密钥，需点击「保存并测试连接」验证实际连通性。网页内保存设置后可直接发送问题验证；手动修改 `.env` 后需要重启后端。修改页面文件后按 `Ctrl+F5` 强制刷新。

也可以双击项目根目录 `run.bat`。启动器读取原有模型目录；当前电脑模型在 D 盘，当 11434 的服务未加载模型时可复用 11435 的服务。若自行运行 uvicorn，请把 `.env` 中的 `OLLAMA_HOST` 配成实际模型服务地址。

## 代理设置

`LLM_HTTP_PROXY=` 留空时，云端请求直连，并忽略 Windows 的 `HTTP_PROXY`、`HTTPS_PROXY`、`ALL_PROXY` 环境变量。截图中出现 `127.0.0.1:9`，说明曾有程序将系统代理指向本机 9 端口，但该端口没有服务。

确实需要代理时，先启动代理软件，再将地址改成软件显示的 HTTP 代理地址，例如：

```env
LLM_HTTP_PROXY=http://127.0.0.1:7890
```

端口号仅为示例，必须使用代理软件实际显示的端口。查看当前 PowerShell 窗口代理变量：

```powershell
Get-ChildItem Env:HTTP_PROXY,Env:HTTPS_PROXY,Env:ALL_PROXY -ErrorAction SilentlyContinue
```

清除当前 PowerShell 窗口中的代理变量：

```powershell
Remove-Item Env:HTTP_PROXY,Env:HTTPS_PROXY,Env:ALL_PROXY -ErrorAction SilentlyContinue
```

## 切换本地 Ollama

如果希望不调用云端 API，在 `.env` 中设置：

```env
LLM_PROVIDER=ollama
LLM_MODEL=qwen2.5:7b
```

确保 Ollama 正在运行且已安装该模型。RAG 向量检索仍使用 Ollama 的 `EMBED_MODEL`，需要保留 `nomic-embed-text`。

## 常见返回错误

- `401`：检查 Key 是否正确、是否已撤销，以及是否带有该模型的访问权限。
- `402`：查看服务商账户余额或套餐状态。
- `404`：检查 Base URL 和模型名称；部分服务要求 Base URL 以 `/v1` 结尾。
- `429`：服务商限流或额度不足，按其控制台提示处理。
- `ProxyError`：留空 `LLM_HTTP_PROXY` 直连，或填写一个正在运行的有效代理地址。
- `ConnectionError`：检查网络能否访问 Base URL 对应的域名。

API Key 只应保存在本机 `.env` 文件中。不要将 Key 发到聊天、截图、报告或公开代码仓库；如果曾经公开分享过，应在服务商控制台撤销旧 Key 并创建新 Key。
