# 06 — Academic Integrity and Defense Mastery Outline

> 本文件按课程要求覆盖口头答辩的 7 个核心主题，每个主题均标明对应的源码文件、函数/类、图示与实测证据，便于现场演示与代码定位。

## 1. Code Structure（代码结构）
- **入口文件**：`project/app.py`（`create_app()` 应用工厂与 `app.run(debug=False)`）。
- **分模块原因**。入口、路由、隐私检查、课表引用匹配、课堂存储、轨迹计算和外部 AI 客户端可分别测试。
- **文件对应**：
  - `project/app.py`：应用组装与统一 JSON 错误兜底
  - `project/learning.py`：Blueprint 路由、参数校验、引用过滤、小测判分
  - `project/table_grounding.py`：解析课表同列文本并筛选教学候选
  - `project/privacy.py`：识别常见隐私字段，统计替换次数，核对预览凭据
  - `project/lesson_store.py`：JSON 原子持久化、容量淘汰、Markdown 导出
  - `project/tracer.py`：循环/递归单步执行生成器
  - `project/ai_service.py`：DeepSeek 配置读取与 HTTP 请求封装
  - `project/templates/base.html` + `studio.html` / `lab.html` / `history.html`：基于 Jinja2 模板继承的三页前端界面（课程讲解、交互实验室、历史课堂）

## 2. Workflow Diagram（工作流程图讲解）
- **图示位置**：`project/docs/evidence/architecture/diagrams.md` 第 1 节。
- **现场演示路径**（无密钥即可稳定跑通，对应 `project/README.md` 5 步操作）：
  1. 点击「循环示例」（或「递归示例」「字典示例」三堂离线示例课之一）→ `POST /api/learn/demo` → `LessonStore.save()` 落盘 → `public_lesson()` 剥离答案渲染；
  2. 提交小测答案 `A, C, B` → `POST /api/learn/quiz` 校验答案数量与类型（展示边界：缺题/越界/布尔值均返回 400；未知课堂 ID 返回 404）→ 服务端判分 3/3 并持久化；
  3. 切换到「历史课堂（`/history`）」重新打开课堂（跳回 `/?lesson=<id>`）或点击「导出 Markdown 笔记」下载 `.md`；
  4. 切换到「交互实验室（`/lab`）」演示 `loop`（n=3 → 6）与 `recursion`（n=3 调用栈压栈/出栈 → 6）；说明 `n=0` 或 `n=9` 触发 400 错误提示；
  5. 说明 AI 路径的 502 错误处理（无密钥、超时、HTTP 错、输出截断 `finish_reason == 'length'`）。

## 3. System Architecture Diagram（系统架构图讲解）
- **图示位置**：`project/docs/evidence/architecture/diagrams.md` 第 2 节。
- **分层说明**：
  - 接收输入与展示：`templates/base.html` + `studio.html` / `lab.html` / `history.html` → `app.py` → `learning.py`；
  - 核心处理：`learning.py`（过滤与判分）、`privacy.py`（预览确认）、`table_grounding.py`（课表匹配）、`tracer.py`（步进计算）；
  - 数据持久层：`lesson_store.py` 原子读写 `data/lessons.json`；
  - 外部服务调用层：仅 `ai_service.py` 通过标准库 `urllib.request` 调用 DeepSeek API，密钥仅在后端通过环境变量或本地 `.env` 读取。

## 4. Implementation Process（迭代实现过程）
1. **最小端到端版本（v1）**：先完成单机版 Course Studio 原型（内存字典 `LESSONS = {}` + 严格去空白引用过滤 + 固定循环/递归演示 + 5 个接口单测）。
2. **迭代优化（v2）**：
   - 移除早期课程排期原型废代码，重构为 5 个职责清晰模块 + `create_app()` 应用工厂；
   - 解决重启丢失问题：新增 `lesson_store.py` 实现 JSON 原子存储、历史课堂列表与 Markdown 导出；
   - 解决格式化课件引用误杀问题：新增 `normalize_for_grounding()`；
   - 扩展至 22 项覆盖正常/边界/异常（含多页路由、白名单防路径穿越、删除与行号校验）的单元测试，并编写 `tests/benchmark_grounding.py` 客观对比 v1/v2。

3. **当前版本（v3）**。新增隐私预览和课表匹配两个模块，现有 7 个 Python 模块、31 项单元测试。用 `tests/benchmark_tables.py` 回放两门课程，参考项覆盖数从 27/34 增至 34/34。

**本机预览**。展示 README 中的虚构样本，点击“一键脱敏”，再编辑邮箱并重新检查。解释为何无法仅靠正则表达式保证匿名，以及 `confirmed_fields()` 如何拒绝与预览不符的内容。

## 5. Module Call Diagram（模块调用链讲解）
- **图示位置**：`project/docs/evidence/architecture/diagrams.md` 第 3 节。
- **核心调用链示例（以 `POST /api/learn/quiz` 为例）**：
  - 前端发送 JSON `{"id": str, "answers": list[int]}` → `learning.quiz()` 调用 `json_input()` 解析 `dict` → 调用 `store().get(lesson_id)` 返回 `dict | None` → 校验答案长度与类型后用 `zip(answers, questions)` 计算 `feedback: list[dict]` 与 `score: int` → 调用 `store().record_attempt(lesson_id, score, total)` 落盘 → 返回 `{"score": int, "total": int, "feedback": list[dict]}`。

## 6. Use of Python Features（Python 特性定位与优势）
1. **生成器 `yield` + `@dataclass`**（`project/tracer.py`：`TraceStep`, `iter_trace`, `build_trace`）——结构清晰、状态计算与列表转换解耦；`type(n) is not int` 拦截 `bool` 子类陷阱。
2. **自定义异常 `AIError(ValueError)` + `from None`**（`project/ai_service.py`）——精确区分 502（外部服务故障）与 400（参数错误），避免泄露请求头与内部堆栈。
3. **高阶函数参数注入**（`project/learning.py`：`filter_grounded_topics(..., normalizer=...)`）——无需复制过滤逻辑即可直接切换 v1/v2 归一化策略做公平对比。
4. **上下文管理器 `with` + 原子写 `os.replace`**（`project/lesson_store.py`：`_write`；`project/ai_service.py`：`ask_json`）——防止文件句柄泄漏和写入中断导致 JSON 损坏。

## 7. Optimization and Verification（优化与实测验证）
- **优化 A（引用核验）**：`project/tests/benchmark_grounding.py` 在 `project/samples/sample_python_loops.md` 的 11 条样本上实测：v1 接受 4/8、误拒 4 条；v2 接受 8/8、误拒 0 条，且 3 条虚构引用 100% 拦截。
- **优化 B（重启持久化）**：`project/tests/test_store_and_tracer.py` 中 `test_restart_preserves_lesson_attempt_and_export` 模拟重启后验证课堂、成绩与导出全部完整保留。
- **完整测试证据**见 `project/docs/evidence/testing/test-records.md`。请区分 12 月 15 日真实 API 验收和增加隐私预览后的 31 项自动化测试。

## Declarations of Authorship, Prior Work, and AI Assistance
- 本项目的原创声明、历史原型说明（早期在本课程内尝试过任务排期原型，最终提交聚焦为 Course Studio 主线并彻底移除旧排期代码）及 AI 辅助开发披露，均已如实填写于提交根目录 `00-submission.json` 与项目报告相应章节。
- Antigravity 协助设计与审阅，Codex 协助实现、测试、回放和双语文档整理，Gemini 与 Codex 协助制作演示文稿。
