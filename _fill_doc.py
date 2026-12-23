# -*- coding: utf-8 -*-
"""把实习报告内容填进《计算机工程实习报告模板.doc》，另存为 .docx。"""
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import win32com.client

NAME = "李文杰"

CONTENT_OVERALL = """本次《计算机工程》实习以“基于LLM的校园课程问答系统的设计与实现”为课题，目标是综合运用课堂所学的软件工程与计算机专业知识，独立完成一个软件系统从需求分析、系统设计、编码实现到测试与文档撰写的完整流程，进而达成专业培养要求中的多项毕业能力目标。
第一，通过本课题锻炼“能正确采集、整理实验数据，对实验结果进行分析和解释，获得合理有效结论”的能力（对应毕业要求4.4）。在开发过程中，我需要采集并整理大模型输出的各类回答，分析本地小模型复述网页、产生幻觉等问题，并通过对比实验（更换云端大模型、加入检索增强、增加输出清理等）得出有效结论，进而持续改进系统。
第二，锻炼“能够开发、选择与使用恰当的技术、资源、现代工程工具和信息技术工具，对计算机领域复杂工程问题进行预测与模拟，并能够分析其局限性”的能力（对应毕业要求5.3）。本课题涉及FastAPI后端框架、SQLite数据库、Ollama本地推理、DeepSeek云端API、向量化检索、SSE流式通信等多类工具与技术的选型与集成，要求我在有限资源下权衡各方案优劣并作出合理决策。
第三，理解“计算机工程及产品的成本构成，理解其中涉及的工程管理与经济决策问题”（对应毕业要求11.2）。在模型选型时，我需要在云端API按量计费与本地模型免费但效果较差之间进行经济决策，体会成本与质量之间的平衡。
第四，培养“自主学习的能力、创新意识和开拓精神”（对应毕业要求12.2）。大模型、RAG等均为课堂较少覆盖的新技术，需要我查阅大量资料自学，并在遇到问题时独立分析、归纳与解决。通过完成上述目标，我期望系统性地提升自己从工程实践中发现问题、分析问题和解决问题的综合能力。"""

CONTENT_BG = """本课题涉及的核心背景技术主要包括大语言模型（LLM）、检索增强生成（RAG）、文本向量化与相似度检索，以及Web后端开发与流式通信技术。
大语言模型[1][3]是基于海量文本预训练得到的深度神经网络，能够理解自然语言并生成流畅、连贯的文本，是当前人工智能领域最具代表性的成果之一。本系统采用DeepSeek的deepseek-chat模型作为默认对话引擎，其语义理解与生成能力接近GPT-4级别，能够高质量地完成课程答疑任务。
检索增强生成（RAG）[2]是一种将信息检索与大模型生成相结合的技术范式。大模型虽具备强大的语言能力，但存在知识时效性差、易产生幻觉、无法感知私有数据等问题。RAG先从外部知识库中检索与问题相关的文本片段，再将这些片段作为上下文注入提示词，引导模型基于真实资料生成回答，从而显著提升回答的准确性与可追溯性。
文本向量化是将自然语言文本映射为高维向量表示的技术[4]，本系统使用nomic-embed-text嵌入模型将课程资料切片编码为向量，并通过余弦相似度衡量语义相关性，实现轻量级的语义检索，无需依赖独立的向量数据库。相比于传统的关键词匹配，向量检索能够捕捉近义词和语义层面的相关性，检索结果更贴合用户意图。
在工程实现层面，系统后端采用Python的FastAPI框架，具备高性能与自动生成接口文档等优点；数据存储采用SQLite轻量数据库；前后端通过HTTP接口与SSE（Server-Sent Events）流式协议交互，实现回答的实时逐字渲染；前端采用原生HTML/CSS/JavaScript，并引入marked与KaTeX实现Markdown与数学公式的渲染。"""

CONTENT_PROSPECT = """基于大语言模型的智能问答系统具有广阔的应用前景，正在深刻改变教育、客服、办公、医疗等多个领域的信息交互方式。
在教育领域，本课题所实现的技术可直接推广为各类课程的智能答疑助手。除校园课程问答外，还可应用于在线教育平台的自动答疑、作业辅导、知识点讲解等场景，缓解师资资源紧张的问题，实现个性化、全天候的学习辅导。结合RAG技术[2]，系统能够接入教材、课件、讲义等私有教学资料，为不同院校、不同课程提供定制化的知识库问答，这是传统通用问答机器人难以做到的。
在客户服务领域，LLM问答系统可替代传统按键式客服，提供自然、准确的咨询解答，并通过接入企业产品手册、规章制度等知识库，实现7×24小时的高质量智能客服，大幅降低人力成本。
在办公与知识管理领域，企业可将内部文档、制度、技术资料构建为私有知识库，员工通过自然语言提问即可快速获取所需信息，提升组织的知识检索与共享效率。
在医疗、法律、金融等垂直领域，结合领域知识库的RAG问答系统可为从业者提供专业辅助，降低专业门槛、提升决策效率。
在智慧校园建设方面，本系统还可作为校园信息化的重要组成模块，与教务系统、图书馆、学生社区等平台对接，形成统一的智能服务入口，为师生提供一站式、自然语言交互的信息获取与业务办理体验。
随着大模型能力的持续提升与推理成本的不断下降，基于“LLM+RAG”的问答系统正成为企业智能化转型的基础能力[5]。未来，该技术还将进一步与多模态（图像、语音）、实时数据、智能体（Agent）等结合，从单纯的“问答”走向“能理解、能检索、能执行”的智能助手，应用空间将更加广阔。"""

CONTENT_PLAN = """本次实习的工程计划围绕“基于LLM的校园课程问答系统”的完整开发流程展开，从设计目标、技术、人员、时间、成本五个方面进行规划。
1. 设计目标：实现一套面向学生的课程智能问答系统，具备课程知识点答疑、多轮上下文对话、基于RAG的课程私有资料问答、问答记录管理等核心功能，并配套简洁易用的Web界面。
2. 技术规划：后端采用Python + FastAPI框架，数据存储使用SQLite，前端采用原生HTML/CSS/JavaScript；对话生成采用可插拔的双后端设计——默认调用DeepSeek云端API以保证可靠性，同时保留本地Ollama模型以兼顾私有化；知识库检索采用nomic-embed-text向量化与NumPy余弦相似度计算。
3. 人员规划：本次实习为单人独立完成，本人承担需求分析、系统设计、编码实现、测试与文档撰写的全部角色。
4. 时间规划：将两周实习期划分为十个阶段，每天完成一个阶段任务，依次为需求分析与选题、开发环境搭建、后端框架与数据库设计、大模型接入、RAG知识库实现、多轮对话记忆、前端界面开发、流式输出与公式渲染、模型可靠性优化、整体测试与文档整理。
5. 成本规划：在模型成本上，对比云端API按量计费与本地模型免费两种方案，最终采用“云端为主、本地为辅”的策略，在保证回答质量的同时控制成本；其余软件均为开源免费，总体经济成本极低。
6. 风险管理：针对大模型服务可能不稳定、课程资料格式多样、检索质量难以保证等风险，制定了“云端为主、本地兜底”、多格式文本抽取、固定答案兜底与输出清理等应对措施，确保系统在异常情况下仍能给出合理回复。
通过以上规划，确保实习任务有序推进、按期完成。"""

CONTENT_PROCESS = """本次实习的实施过程可概括为“环境搭建—后端开发—核心功能实现—前端与体验优化—可靠性提升”五个阶段，历时两周。下面从设计方案、计划执行与变更、与预期的差距、本工程的特点与优势四个方面进行说明。
（一）设计方案
系统采用前后端分离的B/S架构。后端基于FastAPI，按照“配置层—数据层—LLM调用层—RAG检索层—路由层”进行模块划分：config.py集中管理模型、检索参数与提示词，支持环境变量覆盖；db.py封装SQLite的会话、消息、文档三张表的增删改查；llm.py抽象统一的对话接口，屏蔽DeepSeek云端与本地Ollama的差异；rag.py实现文档加载、文本切片、向量化与余弦相似度检索；routers目录下的chat、knowledge、history、meta分别对应问答、知识库、记录与健康检查接口。前端为原生HTML/CSS/JavaScript单页应用，通过fetch调用后端接口，并借助SSE实现流式渲染。
在核心的RAG问答流程上，采用“离线建库+在线检索”两段式设计：上传资料后先抽取文本、按字符窗口切片（带重叠以保证语义完整）、经nomic-embed-text向量化后持久化到本地文件；问答时先将问题向量化，与库内向量计算余弦相似度并取Top-K相关片段，再注入系统提示词交由大模型生成回答，最终标注来源文档。
在数据层，SQLite数据库设计了会话表（conversations）、消息表（messages）与文档表（documents）三张表：会话表记录每次对话的基本信息，消息表保存用户与助手的多轮对话内容，文档表保存已上传课程资料的元信息，三张表通过外键相互关联，共同支撑起问答记录与知识库的管理功能。
（二）计划执行与变更
开发过程基本按预先规划的十个阶段推进。环境搭建阶段，遇到Ollama服务因端口冲突无法启动的问题，通过修改默认端口解决；数据库设计阶段，解决了外键关联与JSON字段存储的技术细节。在完成大模型接入后，测试暴露出一个重要问题：本地7b小模型回答不稳定，遇到常识性问题会复述网页内容、甚至产生幻觉（例如把“嬴政”写错、编造不存在的证明方法）。这与预期的“系统能可靠回答”存在明显差距，是本次实习中最关键的一次计划变更——我将对话引擎从本地小模型切换为DeepSeek云端API，同时加入固定答案兜底、网页垃圾过滤与“题库式复述”拦截三层防护。这一变更不仅显著提升了回答质量，也让我深刻理解了“系统可靠性不能只依赖模型本身，还需工程兜底”的道理。此外，为改善生成较慢的等待体验，还追加了SSE流式输出与KaTeX公式渲染两项优化。在前端开发阶段，我还完成了界面布局、消息气泡、多轮对话历史展示与知识库上传等交互功能，并对流式输出进行了渲染测试，确保长回答能够平滑地逐字显示；整体测试阶段则逐项验证了课程问答、RAG检索、多轮对话、记录管理等功能的正确性。
（三）与预期的差距
主要差距体现在两个方面。其一，对本地小模型的能力预估过于乐观，初期以为7b模型足以满足通用问答，实际其存在明显的知识复述与幻觉问题，促使我重新审视模型选型。其二，对向量检索的判别能力预估不足，实践中发现nomic-embed-text对短查询与领域文本的余弦相似度普遍偏高，难以通过简单阈值区分相关与不相关内容，最终采用“固定答案不检索+来源标注”的方式规避误导。这些差距让我认识到，方案设计阶段应更充分地评估技术选型的实际边界。
（四）本工程的特点与优势
1. 双后端可插拔：将LLM调用层抽象为统一接口，云端与本地模型一键切换，兼顾可靠性与私有化，体现了“依赖可替换”的工程思想。
2. RAG检索增强：支持上传txt、md、pdf课程资料，先检索再生成，回答可溯源、贴合课程内容。
3. 良好的交互体验：流式输出实现边生成边显示，Markdown与数学公式正确渲染，界面简洁美观。
4. 多层可靠性保障：可靠的云端大模型、RAG注入真实资料、高频题固定答案兜底、输出清理四层协同，保证回答质量。
5. 低成本与可扩展：向量检索采用NumPy实现、零额外依赖，配置集中化，检索参数与模型均可灵活调整。"""

CONTENT_SUMMARY = """为期两周的《计算机工程》实习已经结束。回顾本次实习，我以“基于LLM的校园课程问答系统的设计与实现”为载体，完整地走完了从需求分析、系统设计到编码实现、测试与文档撰写的软件开发全流程，收获颇丰。
在技术层面，我系统掌握了FastAPI后端开发、SQLite数据建模、RAG检索增强、文本向量化与余弦相似度检索、SSE流式通信、前端Markdown与公式渲染等多项技术，对“检索增强生成”这一前沿范式有了从原理到实现的理解。
在工程层面，我深刻体会到软件开发不能只看“功能能否跑通”，还要关注可靠性、用户体验与成本：正是通过对比本地小模型与云端大模型的差异，我理解了模型选型与工程兜底的重要性。
在能力层面，本次实习有效锻炼了我分析问题与解决问题的能力。面对模型幻觉、网页复述、向量检索判别困难等一系列具体问题，我学会了先定位根因、再制定方案、最后验证改进的科学工作方法。同时，大模型、RAG等课堂较少涉及的新技术，也促使我养成了查阅官方文档、自主学习的习惯。
此外，单人独立完成整个项目，让我体验了从设计到交付的全角色视角，也让我认识到自己在系统设计与文档规范性上仍有提升空间。未来，我计划进一步学习向量数据库与多模态检索等进阶技术，并将本系统扩展为更完善的智能助教，持续提升自身的工程实践与创新能力。这次实习也让我认识到，面对日新月异的人工智能技术，唯有保持持续学习的习惯，才能在未来的职业生涯中不断适应和成长。"""

REFS = [
    "[1] Vaswani A, Shazeer N, Parmar N, et al. Attention Is All You Need[C]. Advances in Neural Information Processing Systems (NeurIPS), 2017: 5998-6008.",
    "[2] Lewis P, Perez E, Piktus A, et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks[C]. Advances in Neural Information Processing Systems (NeurIPS), 2020: 9459-9474.",
    "[3] Brown T B, Mann B, Ryder N, et al. Language Models are Few-Shot Learners[C]. Advances in Neural Information Processing Systems (NeurIPS), 2020: 1877-1901.",
    "[4] 刘知远, 孙茂松, 林衍凯, 等. 知识表示学习研究进展[J]. 计算机研究与发展, 2016, 53(2): 247-261.",
    "[5] 赵鑫, 李军毅, 周昆, 等. 大语言模型[M]. 北京: 高等教育出版社, 2023.",
]

TARGETS = [
    ("填写与专业认证相关的目标", CONTENT_OVERALL),
    ("介绍、总结使用的背景技术", CONTENT_BG),
    ("介绍此种技术现在与未来趋势", CONTENT_PROSPECT),
    ("设计或者实施目标", CONTENT_PLAN),
    ("本工程的特点与优势", CONTENT_PROCESS),
    ("对2周实习及企业活动", CONTENT_SUMMARY),
]


def set_para_text(p, text):
    """替换整段文本（含末尾段落标记），保持段落格式。"""
    rng = p.Range
    rng.Text = text.replace("\n", "\r") + "\r"


def find_para(doc, marker):
    for i in range(1, doc.Paragraphs.Count + 1):
        p = doc.Paragraphs(i)
        if marker in p.Range.Text:
            return p
    return None


word = win32com.client.DispatchEx("{000209FF-0000-0000-C000-000000000046}")  # 强制 Microsoft Word，绕过 WPS 的 ROT 劫持
word.Visible = False
word.DisplayAlerts = 0          # wdAlertsNone，抑制弹窗
try:
    word.AutomationSecurity = 3  # msoAutomationSecurityForceDisable，禁用宏
except Exception:
    pass

doc = word.Documents.Open(
    r"D:\Desktop\project\计算机工程实习报告模板.doc",
    ConfirmConversions=False,
    ReadOnly=False,
    AddToRecentFiles=False,
)
print("opened")

# 1) 封面姓名
for table in doc.Tables:
    for r in range(1, table.Rows.Count + 1):
        try:
            c0 = table.Cell(r, 1).Range.Text.replace("\r\x07", "").replace("\r", "").strip()
        except Exception:
            continue
        if "姓名" in c0.replace(" ", ""):
            table.Cell(r, 2).Range.Text = NAME
            print("cover name set")
            break
    else:
        continue
    break

# 2) 正文占位符替换（每次重新扫描，避免集合失效）
for marker, content in TARGETS:
    p = find_para(doc, marker)
    if p is not None:
        set_para_text(p, content)
        print("filled:", marker)
    else:
        print("MISS:", marker)

# 3) 清除残留说明文字（每次重新扫描，避免集合失效）
def clear_para(marker):
    p = find_para(doc, marker)
    if p is not None:
        p.Range.Text = ""
        print("cleared:", marker)
        return True
    return False

clear_para("（大于500字）")
clear_para("（至少5篇）")

# 3.5) 正文引用上标处理（在替换参考文献之前执行，避免文献列表也被上标）
def superscript_citations():
    import re
    for i in range(1, doc.Paragraphs.Count + 1):
        p = doc.Paragraphs(i)
        base = p.Range.Start
        for m in re.finditer(r"\[\d\]", p.Range.Text):
            r = doc.Range(base + m.start(), base + m.end())
            r.Font.Superscript = True

superscript_citations()
print("superscript done")

# 4) 参考文献：替换示例 [1][2][3]，[3] 段内追加 [4][5]
def replace_ref(prefix, new_text):
    for i in range(1, doc.Paragraphs.Count + 1):
        p = doc.Paragraphs(i)
        if p.Range.Text.strip().startswith(prefix):
            set_para_text(p, new_text)
            print("replaced ref:", prefix)
            return True
    return False

replace_ref("[1]", REFS[0])
replace_ref("[2]", REFS[1])
replace_ref("[3]", REFS[2] + "\n" + REFS[3] + "\n" + REFS[4])

out = r"D:\Desktop\project\计算机工程实习报告-李文杰.docx"
doc.SaveAs(out, FileFormat=16)  # 16 = docx
print("saved")
doc.Close(False)
word.Quit()
print("DONE ->", out)
