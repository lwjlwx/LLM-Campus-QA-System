/* 校园课程智能问答系统 —— 前端逻辑 */
const API = "/api";

let currentConversationId = null;
let isSending = false;

const $ = (id) => document.getElementById(id);
const messagesEl = $("messages");
const inputEl = $("input");
const sendBtn = $("send");

/* ---------------- 工具 ---------------- */
function toast(msg) {
  const t = $("toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(t._timer);
  t._timer = setTimeout(() => t.classList.remove("show"), 3200);
}

async function api(path, options = {}) {
  const resp = await fetch(API + path, options);
  let data = {};
  try { data = await resp.json(); } catch (_) { /* ignore */ }
  if (!resp.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "请求失败";
    throw new Error(detail);
  }
  return data;
}

function scrollBottom() {
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function autoResize(el) {
  el.style.height = "auto";
  el.style.height = Math.min(el.scrollHeight, 160) + "px";
}

function setSidebar(open) {
  document.querySelector(".sidebar")?.classList.toggle("open", open);
  $("sidebar-backdrop")?.classList.toggle("open", open);
}

function updateCharCount() {
  const count = $("char-count");
  if (count) count.textContent = `${inputEl.value.length} / 2000`;
}

function showView(name) {
  document.querySelectorAll(".page-view").forEach((view) => view.classList.remove("active"));
  document.querySelectorAll(".nav-button").forEach((button) => button.classList.toggle("active", button.dataset.view === name));
  const target = $(name + "-view");
  if (target) target.classList.add("active");
  if (name === "dashboard") refreshDashboard();
  if (name === "knowledge") loadDocuments();
  setSidebar(false);
}

function formatBytes(bytes) {
  if (!bytes) return "—";
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

async function refreshDashboard() {
  try {
    const [health, conversations, feedback] = await Promise.all([api("/health"), api("/conversations"), api("/feedback/summary")]);
    $("stat-llm").textContent = health.llm_status === "installed" ? "模型已安装" : health.llm_ready ? "配置已填写" : "未就绪";
    $("stat-provider").textContent = health.llm_model || health.provider;
    $("stat-docs").textContent = health.kb_documents?.length ?? 0;
    $("stat-chunks").textContent = health.kb_chunks ?? 0;
    $("stat-chats").textContent = conversations.length;
    $("stat-feedback").textContent = (feedback.helpful || 0) + (feedback.needs_work || 0);
  } catch (_) {
    $("stat-llm").textContent = "暂不可用";
    toast("概览数据读取失败，请检查后端服务");
  }
}

/* ---------------- Markdown + 数学公式渲染 ---------------- */
function renderMarkdown(text) {
  if (window.marked) {
    // 先保护公式，避免 Markdown 把公式中的下划线、反斜杠当作格式。
    const formulas = [];
    const prefix = `MATH${Math.random().toString(36).slice(2)}PLACEHOLDER`;
    const protectedText = text.replace(/(```[\s\S]*?```|`[^`\n]+`)|(\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)|\$\$[\s\S]*?\$\$|\$[^$\n]+\$)/g,
      (match, code, math) => {
        if (code) return code;
        const key = `${prefix}${formulas.length}END`;
        formulas.push(math);
        return key;
      });
    const container = document.createElement("div");
    const escapeHtml = (value) => value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    const renderer = new marked.Renderer();
    renderer.html = (html) => escapeHtml(html);
    renderer.image = (href, title, alt) => escapeHtml(alt || "");
    container.innerHTML = marked.parse(protectedText, { breaks: true, gfm: true, renderer });
    // 仅保留展示文本需要的 HTML。模型输出不允许加载图片、脚本或事件属性。
    const allowed = new Set("P BR STRONG EM DEL BLOCKQUOTE PRE CODE UL OL LI H1 H2 H3 H4 H5 H6 TABLE THEAD TBODY TR TH TD HR A".split(" "));
    for (const el of [...container.querySelectorAll("*")]) {
      if (!allowed.has(el.tagName)) { el.replaceWith(document.createTextNode(el.textContent)); continue; }
      const href = el.tagName === "A" ? el.getAttribute("href") : null;
      for (const attr of [...el.attributes]) el.removeAttribute(attr.name);
      if (href && /^(https?:\/\/|mailto:)/i.test(href)) {
        el.setAttribute("href", href);
        el.setAttribute("rel", "noopener noreferrer");
        el.setAttribute("target", "_blank");
      }
    }
    let html = container.innerHTML;
    formulas.forEach((formula, i) => {
      const escaped = formula.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
      html = html.replace(`${prefix}${i}END`, () => escaped);
    });
    return html;
  }
  // 回退：CDN 未加载时按纯文本显示
  const esc = text.replace(/&/g, "&amp;").replace(/</g, "&lt;")
                  .replace(/>/g, "&gt;");
  return esc.replace(/\n/g, "<br>");
}

function typesetMath(el) {
  if (window.renderMathInElement) {
    try {
      renderMathInElement(el, {
        delimiters: [
          { left: "\\[", right: "\\]", display: true },
          { left: "\\(", right: "\\)", display: false },
          { left: "$$", right: "$$", display: true },
          { left: "$", right: "$", display: false },
        ],
        throwOnError: false,
      });
    } catch (_) { /* 忽略数学渲染错误 */ }
  }
}

/* ---------------- 消息渲染 ---------------- */
function clearWelcome() {
  const w = messagesEl.querySelector(".welcome");
  if (w) w.remove();
}

function renderSources(wrap, sources) {
  const old = wrap.querySelector(".sources");
  if (old) old.remove();
  const box = document.createElement("div");
  box.className = "sources";
  const seen = new Set();
  (sources || []).forEach((source) => {
    const item = typeof source === "string" ? {doc_name: source} : source;
    const name = item.doc_name || item.filename || "课程资料";
    const key = name + "\n" + (item.text || "");
    if (seen.has(key)) return;
    seen.add(key);
    if (item.text) {
      const detail = document.createElement("details");
      detail.className = "source-detail";
      const summary = document.createElement("summary");
      summary.className = "source-chip";
      summary.textContent = `▣ 检索参考：${name}${item.score != null ? ` · 检索分数 ${item.score.toFixed(3)}` : ""}`;
      const excerpt = document.createElement("p");
      excerpt.textContent = item.text;
      detail.append(summary, excerpt);
      box.appendChild(detail);
    } else {
      const chip = document.createElement("span");
      chip.className = "source-chip";
      chip.textContent = "▣ " + name;
      box.appendChild(chip);
    }
  });
  if (!(sources || []).length) {
    const note = document.createElement("span");
    note.className = "source-note";
    note.textContent = "本回答未引用课程资料";
    box.appendChild(note);
  }
  wrap.appendChild(box);
}

async function submitFeedback(messageId, value, buttons) {
  if (!messageId) return;
  try {
    await api(`/messages/${messageId}/feedback`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({value}),
    });
    buttons.forEach((button) => button.classList.toggle("selected", button.dataset.feedback === value));
    toast(value === "helpful" ? "已记录：回答有帮助" : "已记录：我们会继续改进");
  } catch (error) {
    toast("反馈提交失败：" + error.message);
  }
}

function renderMessageActions(wrap, content, messageId, feedbackValue = null) {
  if (wrap.querySelector(".message-actions")) return;
  const actions = document.createElement("div");
  actions.className = "message-actions";
  const copy = document.createElement("button");
  copy.type = "button";
  copy.className = "icon-action copy-answer";
  copy.title = "复制回答";
  copy.setAttribute("aria-label", "复制回答");
  copy.textContent = "⧉";
  copy.onclick = async () => {
    try { await navigator.clipboard.writeText(content); toast("回答已复制"); }
    catch (_) { toast("复制失败，请检查浏览器权限"); }
  };
  actions.appendChild(copy);
  if (messageId) {
    [
      ["helpful", "有帮助", "✓"],
      ["needs_work", "需要改进", "!"],
    ].forEach(([value, title, icon]) => {
      const button = document.createElement("button");
      button.type = "button"; button.className = "icon-action feedback-action";
      button.dataset.feedback = value; button.title = title; button.setAttribute("aria-label", title); button.textContent = icon;
      if (feedbackValue === value) button.classList.add("selected");
      button.onclick = () => submitFeedback(messageId, value, actions.querySelectorAll("[data-feedback]"));
      actions.appendChild(button);
    });
  }
  wrap.appendChild(actions);
}

function exportConversation() {
  if (isSending) { toast("请等待回答完成后再导出"); return; }
  const rows = [...messagesEl.querySelectorAll(".msg")].map((row) => {
    const role = row.classList.contains("user") ? "学生" : "助教";
    // 导出原始 Markdown，保留 LaTeX 和代码缩进；不导出未完成的回答。
    const body = typeof row._rawContent === "string" ? row._rawContent : "";
    const sources = [...row.querySelectorAll(".source-chip")].map((s) => s.innerText.trim());
    return body ? `## ${role}\n\n${body}${sources.length ? `\n\n来源：${sources.join("、")}` : ""}` : "";
  }).filter(Boolean);
  if (!rows.length) {
    toast("当前没有可导出的对话");
    return;
  }
  const title = $("chat-title").textContent || "课程问答";
  const blob = new Blob([`# ${title}\n\n${rows.join("\n\n---\n\n")}`], {type:"text/markdown;charset=utf-8"});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${title.replace(/[\\/:*?"<>|]/g, "_")}.md`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function updateExportState() {
  const button = $("export-chat");
  if (button) button.disabled = !messagesEl.querySelector(".msg");
}

function appendMessage(role, content, sources, messageId = null, feedbackValue = null) {
  const wrap = document.createElement("div");
  wrap.className = "msg " + role;
  wrap._rawContent = content;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  if (role === "assistant") {
    bubble.innerHTML = renderMarkdown(content);
    typesetMath(bubble);
  } else {
    bubble.textContent = content;
  }
  wrap.appendChild(bubble);

  if (role === "assistant") renderSources(wrap, sources);
  if (role === "assistant") renderMessageActions(wrap, content, messageId, feedbackValue);
  messagesEl.appendChild(wrap);
  updateExportState();
  scrollBottom();
  return wrap;
}

// 创建一个带「思考中」动画的空回答气泡，供流式输出逐步填充
function appendAssistantStreaming() {
  const wrap = document.createElement("div");
  wrap.className = "msg assistant";
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML =
    '<div class="typing"><span></span><span></span><span></span></div>';
  wrap.appendChild(bubble);
  messagesEl.appendChild(wrap);
  scrollBottom();
  return { wrap, bubble };
}

/* ---------------- 发送（流式） ---------------- */
async function sendMessage() {
  const text = inputEl.value.trim();
  if (!text || isSending) return;
  if (text.length > 2000) {
    toast("问题不能超过 2000 个字符");
    return;
  }
  const useKb = $("kb-toggle").checked;

  clearWelcome();
  const userWrap = appendMessage("user", text);
  const wasNew = !currentConversationId;
  inputEl.value = "";
  autoResize(inputEl);
  updateCharCount();
  sendBtn.disabled = true;
  isSending = true;
  $("export-chat").disabled = true;

  const { wrap, bubble } = appendAssistantStreaming();
  let acc = "";
  let sources = [];
  let messageId = null;
  let started = false;
  let completed = false;
  let reader;
  bubble.classList.add("streaming-text");

  try {
    const resp = await fetch(API + "/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: text,
        conversation_id: currentConversationId,
        use_kb: useKb,
      }),
    });
    if (!resp.ok) {
      let detail = "请求失败";
      try { const d = await resp.json(); detail = d.detail || detail; } catch (_) {}
      throw new Error(detail);
    }

    if (!resp.body) throw new Error("浏览器不支持流式响应，请使用新版浏览器");
    reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      let idx;
      while ((idx = buffer.indexOf("\n\n")) >= 0) {
        const chunk = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        for (const line of chunk.split("\n")) {
          if (!line.startsWith("data: ")) continue;
          let evt;
          try { evt = JSON.parse(line.slice(6)); } catch (_) { continue; }

          if (evt.type === "meta") {
            currentConversationId = evt.conversation_id;
            sources = evt.sources || [];
          } else if (evt.type === "delta") {
            if (!started) { bubble.innerHTML = ""; started = true; }
            // 保留真实增量，避免损坏 Python 字符串及 LaTeX 的 \nu 等命令。
            acc += evt.content;
            bubble.textContent = acc;   // 流式阶段纯文本实时显示
            scrollBottom();
          } else if (evt.type === "done") {
            if (evt.content !== undefined) acc = evt.content;  // 采用清理后的最终文本
            messageId = evt.message_id || messageId;
            completed = true;
          } else if (evt.type === "error") {
            throw new Error(evt.message);
          }
        }
      }
    }
    if (buffer.trim()) {
      const line = buffer.split("\n").find((part) => part.startsWith("data: "));
      if (line) {
        try {
          const evt = JSON.parse(line.slice(6));
          if (evt.type === "done") {
            if (evt.content !== undefined) acc = evt.content;
            messageId = evt.message_id || messageId;
            completed = true;
          }
          if (evt.type === "error") throw new Error(evt.message);
        } catch (error) {
          if (error instanceof SyntaxError) { /* 忽略不完整的 SSE 尾帧 */ }
          else throw error;
        }
      }
    }

    if (!completed) throw new Error("连接中断，回答尚未完成，请重新提问");

    // 流式结束后做完整渲染（markdown + 公式）
    bubble.innerHTML = renderMarkdown(acc);
    wrap._rawContent = acc;
    bubble.classList.remove("streaming-text");
    typesetMath(bubble);
    renderSources(wrap, sources);
    renderMessageActions(wrap, acc, messageId);
    if (wasNew) $("chat-title").textContent = text.slice(0, 20) || "课程智能问答";
    $("chat-sub").textContent = "当前对话进行中";
    loadConversations();
  } catch (e) {
    bubble.textContent = acc ? acc + "\n\n（出错了：" + e.message + "）" : "";
    {
      const errorState = document.createElement("div");
      errorState.className = "error-state";
      const message = document.createElement("span");
      message.textContent = "本次回答未完成：" + e.message;
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "btn btn-ghost retry-btn";
      retry.textContent = "重新尝试";
      retry.onclick = () => {
        wrap.remove();
        userWrap.remove();
        inputEl.value = text;
        updateCharCount();
        sendMessage();
      };
      errorState.append(message, retry);
      bubble.appendChild(errorState);
    }
    toast("出错了：" + e.message);
  } finally {
    if (reader) {
      if (!completed) await reader.cancel().catch(() => {});
      reader.releaseLock();
    }
    sendBtn.disabled = false;
    isSending = false;
    updateExportState();
  }
}

/* ---------------- 会话列表 ---------------- */
async function loadConversations() {
  let data;
  try {
    data = await api("/conversations");
  } catch (error) {
    $("conversation-list").innerHTML = '<li class="empty">记录加载失败，请刷新重试</li>';
    toast("对话记录加载失败：" + error.message);
    return;
  }
  const list = $("conversation-list");
  const count = $("conversation-count");
  if (count) count.textContent = data.length;
  list.innerHTML = "";
  if (!data.length) {
    list.innerHTML = '<li class="empty">暂无对话记录</li>';
    return;
  }
  data.forEach((c) => {
    const li = document.createElement("li");
    if (c.id === currentConversationId) li.classList.add("active");

    const span = document.createElement("span");
    span.className = "item-text";
    span.textContent = c.title;
    span.title = c.title;
    span.onclick = () => openConversation(c.id);
    li.appendChild(span);

    const del = document.createElement("button");
    del.className = "del";
    del.textContent = "✕";
    del.title = "删除对话";
    del.onclick = (e) => {
      e.stopPropagation();
      deleteConversation(c.id);
    };
    li.appendChild(del);
    list.appendChild(li);
  });
}

async function openConversation(id) {
  if (isSending) { toast("请等待当前回答完成后再切换或删除会话"); return; }
  let data;
  try {
    data = await api("/conversations/" + id + "/messages");
  } catch (error) {
    toast("打开对话失败：" + error.message);
    return;
  }
  currentConversationId = id;
  messagesEl.innerHTML = "";
  data.forEach((m) => appendMessage(m.role, m.content, m.sources, m.id, m.feedback));
  if (!data.length) {
    messagesEl.innerHTML = '<div class="welcome"><h2>新对话</h2></div>';
  }
  updateExportState();
  loadConversations();
  setSidebar(false);
  const firstUser = data.find((m) => m.role === "user");
  if (firstUser) {
    $("chat-title").textContent = firstUser.content.slice(0, 20);
    $("chat-sub").textContent = "查看历史对话";
  }
}

async function deleteConversation(id) {
  if (isSending) { toast("请等待当前回答完成后再切换或删除会话"); return; }
  try {
    await api("/conversations/" + id, { method: "DELETE" });
    toast("对话已删除");
  } catch (e) {
    toast("删除失败：" + e.message);
    return;
  }
  if (id === currentConversationId) {
    currentConversationId = null;
    resetChatView();
  }
  loadConversations();
}

function resetChatView() {
  messagesEl.innerHTML =
    '<div class="welcome"><div class="welcome-icon">学</div>' +
    '<div class="welcome-kicker">COURSE ASSISTANT</div>' +
    "<h2>把课程问题交给我</h2>" +
    "<p>围绕知识点、考试重点和课程资料进行提问，获得清晰、可追问的学习辅助。</p>" +
    '<div class="welcome-capabilities">' +
    '<div><strong>多轮追问</strong><span>保持上下文</span></div>' +
    '<div><strong>资料溯源</strong><span>展示引用来源</span></div>' +
    '<div><strong>公式渲染</strong><span>支持 LaTeX</span></div></div>' +
    '<div class="section-label">从一个问题开始</div>' +
    '<div class="suggestions" id="suggestions"></div></div>';
  $("chat-title").textContent = "课程智能问答";
  $("chat-sub").textContent = "输入课程相关问题，获得 AI 答疑";
  updateExportState();
  renderSuggestions();
}

/* ---------------- 知识库 ---------------- */
async function loadDocuments() {
  let data;
  try {
    data = await api("/knowledge/documents");
  } catch (error) {
    $("document-list").innerHTML = '<li class="empty">资料列表加载失败，请刷新重试</li>';
    $("knowledge-meta").textContent = "知识库状态暂不可用";
    return;
  }
  const list = $("document-list");
  const meta = $("knowledge-meta");
  const totalChunks = data.reduce((sum, item) => sum + (item.chunk_count || 0), 0);
  if (meta) meta.textContent = data.length ? `${data.length} 份资料 · ${totalChunks} 个知识片段` : "暂无资料 · 可导入示例开始";
  const viewMeta = $("knowledge-view-meta");
  if (viewMeta) viewMeta.textContent = `${data.length} 份资料 · ${totalChunks} 个片段`;
  const tbody = $("document-table-body");
  if (tbody) {
    tbody.innerHTML = "";
    if (!data.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="table-empty">知识库为空，上传资料或导入示例课程资料即可开始。</td></tr>';
    } else {
      data.forEach((doc) => {
        const tr = document.createElement("tr");
        const name = document.createElement("td");
        const fileMark = document.createElement("span");
        fileMark.className = "document-name-mark";
        fileMark.textContent = (doc.filename.split(".").pop() || "FILE").slice(0, 4).toUpperCase();
        name.appendChild(fileMark);
        const nameText = document.createElement("strong");
        nameText.className = "document-name";
        nameText.textContent = doc.filename;
        name.appendChild(nameText);
        const chunks = document.createElement("td"); chunks.textContent = `${doc.chunk_count || 0} 个片段`;
        const size = document.createElement("td"); size.textContent = formatBytes(doc.size);
        const date = document.createElement("td"); date.textContent = doc.created_at || "—";
        const action = document.createElement("td"); action.className = "document-action";
        const del = document.createElement("button"); del.className = "table-delete"; del.type = "button"; del.title = "删除资料"; del.setAttribute("aria-label", `删除 ${doc.filename}`); del.textContent = "删除";
        del.onclick = async () => {
          try { await api("/knowledge/documents/" + doc.id, {method:"DELETE"}); toast("资料已删除"); await loadDocuments(); refreshDashboard(); }
          catch (error) { toast("删除失败：" + error.message); }
        };
        action.appendChild(del); tr.append(name, chunks, size, date, action); tbody.appendChild(tr);
      });
    }
  }
  list.innerHTML = "";
  if (!data.length) {
    list.innerHTML = '<li class="empty">尚未上传课程资料</li>';
    return;
  }
  data.forEach((d) => {
    const li = document.createElement("li");
    const span = document.createElement("span");
    span.className = "item-text";
    span.textContent = d.filename;
    span.title = `${d.filename}（${d.chunk_count} 个片段）`;
    li.appendChild(span);

    const del = document.createElement("button");
    del.className = "del";
    del.textContent = "✕";
    del.title = "删除文档";
    del.onclick = async (e) => {
      e.stopPropagation();
      try {
        await api("/knowledge/documents/" + d.id, { method: "DELETE" });
        toast("已删除：" + d.filename);
        await loadDocuments();
      } catch (error) {
        toast("删除失败：" + error.message);
      }
    };
    li.appendChild(del);
    list.appendChild(li);
  });
}

async function uploadFile(file) {
  const fd = new FormData();
  fd.append("file", file);
  toast("正在解析并向量化《" + file.name + "》…");
  try {
    const data = await api("/knowledge/upload", { method: "POST", body: fd });
    toast(`已入库《${data.filename}》，切分为 ${data.chunk_count} 个片段`);
    await loadDocuments();
    refreshDashboard();
  } catch (e) {
    toast("上传失败：" + e.message);
  }
}

async function importSample() {
  toast("正在导入示例课程资料…");
  try {
    const data = await api("/knowledge/import-sample", { method: "POST" });
    if (!data.imported.length) {
      toast("示例资料已导入过，无需重复导入");
    } else {
      toast(`已导入 ${data.imported.length} 份示例资料`);
    }
    if (data.failed?.length) toast(`部分导入失败：${data.failed.map((item) => item.filename).join("、")}；请检查向量服务后重试`);
    await loadDocuments();
    refreshDashboard();
  } catch (e) {
    toast("导入失败：" + e.message);
  }
}

/* ---------------- 状态与初始化 ---------------- */
async function checkHealth() {
  try {
    const h = await api("/health");
    const llm = $("llm-status");
    const rag = $("rag-status");
    const hint = $("status-hint");
    llm.className = "service-status " + (h.llm_ready ? "ready" : "offline");
    const statusLabel = h.llm_status === "installed" ? "本地模型已安装" : h.llm_ready ? "配置已填写" : "未就绪";
    llm.lastElementChild.textContent = `问答模型：${statusLabel} · ${h.llm_model}`;
    rag.className = "service-status " + (h.embed_ready ? "ready" : "offline");
    rag.lastElementChild.textContent = `知识库检索：${h.embed_ready ? "已就绪" : "向量模型未连接"}`;
    hint.textContent = !h.embed_ready
      ? `课程资料检索暂不可用。启动 Ollama 并安装 ${h.embed_model} 后即可恢复；普通问答仍可使用。`
      : `${h.kb_documents?.length || 0} 份课程资料 · ${h.kb_chunks || 0} 个知识片段`;
    $("export-chat").title = "导出当前对话为 Markdown";
    const badge = document.querySelector(".provider-badge");
    if (badge) badge.textContent = `${h.llm_model} · ${h.embed_ready ? "RAG 已就绪" : "RAG 待连接"}`;
  } catch (_) {
    $("llm-status").className = "service-status offline";
    $("llm-status").lastElementChild.textContent = "问答模型：无法连接后端";
    $("rag-status").className = "service-status offline";
    $("rag-status").lastElementChild.textContent = "知识库检索：状态未知";
    $("status-hint").textContent = "请确认服务已启动后刷新页面。";
  }
}

/* ---------------- 运行时模型配置 ---------------- */
function updateSettingsProviderFields() {
  const useCloud = $("setting-provider").value === "openai_compatible";
  $("cloud-settings").hidden = !useCloud;
  $("ollama-model-field").hidden = useCloud;
  $("setting-base-url").required = useCloud;
  $("setting-api-model").required = useCloud;
  $("setting-ollama-model").required = !useCloud;
}

async function openModelSettings() {
  const dialog = $("model-settings-dialog");
  const message = $("model-settings-message");
  message.textContent = "";
  message.classList.remove("show");
  try {
    const settings = await api("/settings/llm");
    $("setting-provider").value = settings.provider;
    $("setting-base-url").value = settings.base_url || "";
    $("setting-api-model").value = settings.api_model || "";
    $("setting-ollama-model").value = settings.ollama_model || "";
    $("setting-ollama-host").value = settings.ollama_host || "http://localhost:11434";
    $("setting-api-key").value = "";
    $("setting-http-proxy").value = "";
    $("setting-api-key").placeholder = settings.api_key_configured
      ? "已保存密钥；留空保持不变"
      : "粘贴服务商提供的 API Key";
    $("api-key-state").textContent = settings.api_key_configured
      ? "已保存密钥，不会回显；输入新密钥可替换。"
      : "尚未配置云端 API Key。";
    $("proxy-state").textContent = settings.proxy_configured
      ? "已有代理配置；留空保持不变，勾选下方选项可清除。"
      : "留空表示直连，并忽略系统代理设置。";
    $("setting-clear-api-key").checked = false;
    $("setting-clear-api-key").disabled = false;
    $("setting-api-key").disabled = false;
    $("setting-clear-proxy").checked = false;
    $("setting-clear-proxy").disabled = false;
    $("setting-http-proxy").disabled = false;
    updateSettingsProviderFields();
    dialog.showModal();
    $("setting-provider").focus();
  } catch (error) {
    toast("读取模型设置失败：" + error.message);
  }
}

async function saveModelSettings(event) {
  event.preventDefault();
  if (isSending) {
    const message = $("model-settings-message");
    message.textContent = "当前回答生成中，请完成后再切换模型。";
    message.classList.add("show");
    return;
  }

  const button = $("model-settings-save");
  const message = $("model-settings-message");
  let saved = false;
  button.disabled = true;
  button.textContent = "正在保存…";
  message.textContent = "";
  message.classList.remove("show");
  try {
    const result = await api("/settings/llm", {
      method: "PUT",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        provider: $("setting-provider").value,
        base_url: $("setting-base-url").value.trim(),
        api_model: $("setting-api-model").value.trim(),
        api_key: $("setting-api-key").value,
        clear_api_key: $("setting-clear-api-key").checked,
        http_proxy: $("setting-http-proxy").value.trim(),
        clear_proxy: $("setting-clear-proxy").checked,
        ollama_model: $("setting-ollama-model").value.trim(),
        ollama_host: $("setting-ollama-host").value.trim(),
      }),
    });
    saved = true;
    $("setting-api-key").value = "";
    $("setting-api-key").placeholder = result.api_key_configured
      ? "已保存密钥；留空保持不变"
      : "粘贴服务商提供的 API Key";
    $("api-key-state").textContent = result.api_key_configured
      ? "密钥已保存且不会回显。"
      : "尚未配置云端 API Key。";
    $("proxy-state").textContent = result.proxy_configured
      ? "代理已保存；留空保持不变，勾选下方选项可清除。"
      : "留空时直连，并忽略系统代理设置。";
    message.textContent = "配置已保存，正在测试模型连接…";
    message.classList.add("show", "success");
    await checkHealth();
    if ($("dashboard-view").classList.contains("active")) await refreshDashboard();
    await api("/settings/llm/test", {method: "POST"});
    message.textContent = `连接测试成功：${result.llm_model}。新问题将立即使用此配置。`;
    message.classList.add("show", "success");
    await checkHealth();
    if ($("dashboard-view").classList.contains("active")) await refreshDashboard();
  } catch (error) {
    message.textContent = saved
      ? `配置已保存，但连接测试失败：${error.message}`
      : error.message;
    message.classList.add("show");
    message.classList.remove("success");
  } finally {
    button.disabled = false;
    button.textContent = "保存并测试连接";
  }
}

function renderSuggestions() {
  const box = $("suggestions");
  if (!box) return;
  const items = [
    "什么是二叉树的遍历方式？",
    "数据结构期末考试重点有哪些？",
    "如何高效复习算法？",
    "介绍一下课程考核方式",
  ];
  items.forEach((q) => {
    const btn = document.createElement("button");
    btn.className = "suggestion";
    btn.textContent = q;
    btn.onclick = () => {
      inputEl.value = q;
      updateCharCount();
      sendMessage();
    };
    box.appendChild(btn);
  });
}

function bindEvents() {
  sendBtn.onclick = sendMessage;
  $("export-chat").onclick = exportConversation;
  $("new-chat").onclick = () => {
  if (isSending) { toast("请等待当前回答完成后再切换或删除会话"); return; }
    currentConversationId = null;
    resetChatView();
    loadConversations();
    setSidebar(false);
  };
  $("new-chat").setAttribute("aria-label", "新建对话");
  $("sidebar-toggle").onclick = () => setSidebar(true);
  $("sidebar-backdrop").onclick = () => setSidebar(false);
  $("import-sample").onclick = importSample;
  $("knowledge-import-main").onclick = importSample;
  $("dashboard-refresh").onclick = refreshDashboard;
  $("go-knowledge").onclick = () => showView("knowledge");
  $("model-settings-open").onclick = openModelSettings;
  $("model-settings-close").onclick = () => $("model-settings-dialog").close();
  $("model-settings-cancel").onclick = () => $("model-settings-dialog").close();
  $("model-settings-form").addEventListener("submit", saveModelSettings);
  $("setting-provider").addEventListener("change", updateSettingsProviderFields);
  $("setting-clear-api-key").addEventListener("change", (event) => {
    $("setting-api-key").disabled = event.target.checked;
    if (event.target.checked) $("setting-api-key").value = "";
  });
  $("setting-clear-proxy").addEventListener("change", (event) => {
    $("setting-http-proxy").disabled = event.target.checked;
    if (event.target.checked) $("setting-http-proxy").value = "";
  });
  $("model-settings-dialog").addEventListener("click", (event) => {
    if (event.target === $("model-settings-dialog")) $("model-settings-dialog").close();
  });
  document.querySelectorAll(".nav-button").forEach((button) => button.addEventListener("click", () => showView(button.dataset.view)));
  document.querySelectorAll(".demo-step").forEach((button) => button.addEventListener("click", () => {
    showView("chat"); inputEl.value = button.dataset.question; updateCharCount(); sendMessage();
  }));
  $("file-input").onchange = (e) => {
    if (e.target.files[0]) uploadFile(e.target.files[0]);
    e.target.value = "";
  };
  $("file-input-main").onchange = (e) => {
    if (e.target.files[0]) uploadFile(e.target.files[0]);
    e.target.value = "";
  };
  const dropzone = document.querySelector(".upload-dropzone");
  dropzone?.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragging"); });
  dropzone?.addEventListener("dragleave", () => dropzone.classList.remove("dragging"));
  dropzone?.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragging");
    const file = e.dataTransfer?.files?.[0];
    if (file) uploadFile(file);
  });

  inputEl.addEventListener("input", () => { autoResize(inputEl); updateCharCount(); });
  inputEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      sendMessage();
    }
  });
  updateCharCount();
}

(function init() {
  bindEvents();
  renderSuggestions();
  updateExportState();
  checkHealth();
  loadConversations();
  loadDocuments();
})();
