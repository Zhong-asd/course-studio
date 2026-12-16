# 04 — Python Technical Depth and Code Quality

## Code Structure and Module Responsibilities
项目由 7 个 Python 模块组成。课程材料先在本机处理，确认后再调用 AI。

| 模块 | 职责 | 核心函数 / 类 |
| --- | --- | --- |
| `project/app.py` | Flask 应用工厂、三页路由（`/`、`/lab`、`/history`）、AI 状态接口、统一 JSON 错误处理 | `create_app(store_path=None)`, `home()`, `lab()`, `history()`, `ai_status()`, `http_error()`, `internal_error()` |
| `project/learning.py` | Blueprint 路由、预览与发送校验、引用过滤、内置示例课、小测评分与答案隐藏 | `privacy_preview()`, `confirmed_fields()`, `filter_grounded_topics()`, `verify_lesson()`, `public_lesson()` |
| `project/table_grounding.py` | 使用 HTMLParser 处理合并单元格和同列文本，检查教学相关性 | `make_matcher()`, `teaching_candidate()` |
| `project/privacy.py` | 用正则表达式替换标识符，统计命中，用本机进程密钥及 HMAC 校验操作和文本是否与预览一致 | `redact()`, `preview()`, `preview_token()`, `matches_preview()` |
| `project/lesson_store.py` | 课堂与测验记录的本地 JSON 持久化、FIFO 容量淘汰、原子写入、删除与 Markdown 导出 | `LessonStore`（`save`, `get`, `delete`, `list_summaries`, `record_attempt`, `export_markdown`, `clear`, `_read`, `_write`） |
| `project/tracer.py` | 循环累加与递归阶乘的单步执行状态计算 | `TraceStep` (`@dataclass`), `iter_trace()`, `build_trace()` |
| `project/ai_service.py` | 读取 `.env`/环境变量、使用标准库调用 DeepSeek JSON Mode 接口、统一封装异常 | `AIError`, `config()`, `ask_json()` |

## Architecture and Module Call Diagrams
- **系统架构图**：见 `project/docs/evidence/architecture/diagrams.md` 第 2 节。
- **模块调用图**（含入参类型与返回值结构）：见 `project/docs/evidence/architecture/diagrams.md` 第 3 节。

## Key Python Features Used (With Exact Code Locations)
1. **生成器 `yield` + `@dataclass` + `asdict`**（`project/tracer.py`：`TraceStep`、`iter_trace`、`build_trace`）：
   - 用 `@dataclass` 清晰建模每一步的状态 `(label, stack, value, line)`；
   - `iter_trace()` 用 `yield` 惰性产出每一步状态，将「状态推导逻辑」与「列表序列化」解耦；
   - 参数校验使用 `type(n) is not int` 而非 `isinstance(n, int)`，精确拦截 `bool`（因为 Python 中 `bool` 是 `int` 子类，`isinstance(True, int)` 为 `True`）。
2. **自定义异常继承 + 异常链控制 `from None` / `from error`**（`project/ai_service.py`：`AIError`、`ask_json`；`project/lesson_store.py`：`_read`）：
   - `class AIError(ValueError)` 区分外部 AI/网络故障（HTTP 502）与用户输入错误 `ValueError`（HTTP 400）；
   - `raise AIError(...) from None` 在面向用户隐藏底层网络堆栈与请求头的同时保留清晰错误提示；文件损坏则用 `from error` 保留诊断上下文。
3. **高阶函数（函数作为参数）+ 字符串转换表 `str.maketrans` + 正则表达式**（`project/learning.py`：`filter_grounded_topics`、`normalize_for_grounding`）：
   - `filter_grounded_topics(items, material, normalizer=None)` 默认调用课表匹配器。显式传入归一化函数可复现历史版本，便于 `tests/benchmark_grounding.py` 在完全相同的输入上切换 v1/v2 策略做客观对比。
4. **上下文管理器 `with` + `pathlib.Path` + 原子文件替换 `os.replace`**（`project/lesson_store.py`：`_write`；`project/ai_service.py`：`ask_json`）：
   - 写 `data/lessons.json` 时先写入同目录 `NamedTemporaryFile`，写完后再 `os.replace()` 原子替换，并在 `finally` 中 `unlink(missing_ok=True)` 清理残留临时文件，防止半写入破坏数据。
5. **列表/字典推导式 + `zip()` + 应用工厂模式**（`project/learning.py`：`public_lesson`、`quiz`；`project/app.py`：`create_app`）：
   - `zip(answers, questions)` 同步校验并判分；`create_app(store_path=None)` 使 `tests/test_learning.py` 能注入隔离临时目录而不污染真实数据。

## Key Library Choice and Justification
- **Flask (`3.1.3`)**：轻量级 Web 框架，提供 Blueprint 模块化路由、JSON 序列化、统一错误处理和 `app.test_client()` 无服务器集成测试能力。若移除 Flask，需要用标准库 `http.server` 手写路由分发、请求体解析、状态码与模板渲染，代码冗余且易出错。
- **标准库 `urllib.request` 替代 OpenAI SDK**：项目仅调用标准的 Chat Completions JSON 接口，使用标准库可将第三方依赖控制在仅 1 个（Flask），大幅减小项目体积（远低于 10 MB 限制，最终体积在打包时统一核验）并极易在任意环境复现。

## Before-and-After Optimization Records
- **优化 A（算法级：主题引用校验 v1 → v2）**：详见 `project/tests/benchmark_grounding.py` 与 `project/docs/evidence/testing/test-records.md` 第 3 节（合理引用通过率从 4/8 提升至 8/8，虚构拦截保持 3/3）。
- **优化 B（工程级：内存字典 → JSON 原子持久化）**：详见 `project/tests/test_store_and_tracer.py`（`test_restart_preserves_lesson_attempt_and_export`、`test_corrupt_json_reports_error_without_overwrite`）与 `project/docs/evidence/testing/test-records.md` 第 3 节。

## 当前课表匹配与回归检查

`learning.py` 在一次请求中只构建一次匹配器，逐条检查最多 20 个候选。`table_grounding.py` 通过 HTMLParser 解析表格并恢复同列的文本，再由 `teaching_candidate()` 筛选。规则仍可能漏掉特殊排版的引用。运行 `python tests/benchmark_tables.py` 可复现两份课表的对比。31 项单元测试和三个离线对比脚本分开计数。
