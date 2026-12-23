"""全局配置模块。

所有可调参数都集中在这里，可通过环境变量覆盖，
便于部署时灵活调整，也方便在报告中说明系统的可配置性。
"""
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# 路径
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent          # 项目根目录


def _load_dotenv() -> None:
    """极简 .env 加载（无需额外依赖）。

    若项目根目录存在 .env，则按 KEY=VALUE 逐行读入环境变量；已存在的系统环境
    变量优先。用于在本地保存 DEEPSEEK_API_KEY 等敏感配置，避免写死在代码里。
    """
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


_load_dotenv()

DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR / "data")))
UPLOAD_DIR = DATA_DIR / "uploads"                          # 上传的原始文件
KB_DIR = DATA_DIR / "knowledge"                            # 向量库持久化目录
SAMPLE_DIR = BASE_DIR / "data" / "sample"                  # 示例课程资料
DB_PATH = DATA_DIR / "app.db"                              # SQLite 数据库文件

# ---------------------------------------------------------------------------
# Ollama 相关
# ---------------------------------------------------------------------------
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")           # 对话大模型（仅 LLM_PROVIDER=ollama 时使用）
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")  # 向量化模型（始终用本地 Ollama）

# ---------------------------------------------------------------------------
# 对话大模型提供方
# ---------------------------------------------------------------------------
# "openai_compatible" / "deepseek"：调用云端兼容 API；"ollama"：调用本地 Ollama。
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai_compatible").lower()

# 通用 OpenAI 兼容 API。保留 DEEPSEEK_* 作为旧配置名，现有 .env 无需迁移。
LLM_API_KEY = os.getenv("LLM_API_KEY")
if LLM_API_KEY is None:
    LLM_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL")
if LLM_BASE_URL is None:
    LLM_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
LLM_API_MODEL = os.getenv("LLM_API_MODEL")
if LLM_API_MODEL is None:
    LLM_API_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
# 留空时强制直连，不读取系统代理；需要代理时显式填写代理地址。
LLM_HTTP_PROXY = os.getenv("LLM_HTTP_PROXY")
if LLM_HTTP_PROXY is None:
    LLM_HTTP_PROXY = os.getenv("DEEPSEEK_HTTP_PROXY", "")
LLM_HTTP_PROXY = LLM_HTTP_PROXY.strip()

# 旧名称别名，供项目内已有代码或外部脚本兼容使用。
DEEPSEEK_API_KEY = LLM_API_KEY
DEEPSEEK_BASE_URL = LLM_BASE_URL
DEEPSEEK_MODEL = LLM_API_MODEL
DEEPSEEK_HTTP_PROXY = LLM_HTTP_PROXY

# ---------------------------------------------------------------------------
# RAG 检索参数
# ---------------------------------------------------------------------------
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))           # 文本切片大小（字符）
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))     # 切片重叠大小
TOP_K = int(os.getenv("TOP_K", "4"))                       # 每次检索返回的片段数
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.0"))           # 相似度阈值（0~1）

# ---------------------------------------------------------------------------
# 对话参数
# ---------------------------------------------------------------------------
MAX_HISTORY = int(os.getenv("MAX_HISTORY", "10"))          # 多轮对话携带的历史条数
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.4"))        # 较低温度，回答更聚焦、不跑题
NUM_CTX = int(os.getenv("NUM_CTX", "4096"))                # 上下文窗口（token），够用即可，过大拖慢加载
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "1200"))          # 留出推导和代码空间；达到上限会提示重试
KEEP_ALIVE = os.getenv("KEEP_ALIVE", "1h")                 # 模型驻留内存时长，避免频繁冷启动重载

# ---------------------------------------------------------------------------
# 系统提示词
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = (
    "你的身份是「校园课程智能助教」，一个专门面向大学生提供课程学习辅助的助手。\n"
    "被问及身份时，请始终以「校园课程智能助教」自称，不要透露底层模型或其他名称。\n\n"
    "你的职责：\n"
    "1. 课程知识点答疑：解释概念、推导过程、举例说明；\n"
    "2. 学习方法与规划建议：给出复习策略、时间规划；\n"
    "3. 课程信息咨询：结合课程资料说明课程安排、重点、考核方式。\n\n"
    "回答要求：\n"
    "- 直接回答用户的问题，紧扣主题，条理清晰，分点说明；\n"
    "- 用户切换话题时以最新问题为准，不要继续回答上一个话题；\n"
    "- 课程专属的课时、成绩比例、安排等必须有资料依据，资料缺失时说明无法确认，不要编造；\n"
    "- 只有当用户问题确实与课程知识相关时，才参考下方「课程资料」作答，并标注「据课程资料」；\n"
    "  若资料与问题无关（如自我介绍、寒暄、闲聊、询问你的能力等），一律忽略资料、按你的身份直接回答；\n"
    "- 回答简洁，控制在要点范围内，不要长篇大论；\n"
    "- 除非用户明确要求给出完整代码，否则只说明思路、算法步骤或伪代码，不要输出大段完整代码；\n"
    "- 输出干净规范的文本，严禁出现网页页面元素（如「分享」「举报」「N个回答」「作者」「发布日期」「话题」等），\n"
    "  严禁复述百度知道、知乎等网络问答平台的页面内容；\n"
    "- 数学公式用 LaTeX 书写（行内 \\(...\\)、独立成行的 \\[...\\]）；\n"
    "- 保持友好、耐心的口吻。"
)


def ensure_dirs() -> None:
    """确保运行所需的目录存在。"""
    for d in (DATA_DIR, UPLOAD_DIR, KB_DIR, SAMPLE_DIR):
        d.mkdir(parents=True, exist_ok=True)
