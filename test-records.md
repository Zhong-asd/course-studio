# 测试与优化对比实测记录

> 采集时间：2026-12-11
> 运行环境：Windows，Python 3.13（项目 `.venv`），Flask `3.1.3`
> 运行目录：`project/`
> 说明：所有自动化单元测试使用 `tempfile.TemporaryDirectory` 隔离数据文件，AI 接口使用 `unittest.mock.patch` 模拟响应，**不包含任何编造的真实 API 测试结果**。

---

## 1. 单元测试用例覆盖矩阵（正常 / 边界 / 异常）

| 编号 | 模块 / 接口 | 测试类别 | 输入示例 | 预期结果 | 实测结果 | 对应测试函数 |
| --- | --- | --- | --- | --- | --- | --- |
| TC-01 | `POST /api/learn/demo` & `POST /api/learn/quiz` | 正常 | 内置示例课；小测答案 `[0, 2, 1]` | 课堂响应不含 `correct` 和 `explanation`；交卷返回 `score=3/3` 与逐题解析 | **PASS** | `test_demo_hides_answers_and_quiz_scores` |
| TC-02 | `POST /api/learn/quiz` | 异常 | 缺题 `[0]`、越界 `[0, 2, 9]`、布尔值 `[True, 2, 1]` | 全部返回 HTTP 400 并提示完整作答 | **PASS** | `test_incomplete_and_invalid_quiz_answers` |
| TC-03 | `GET /api/learn/lessons*` | 正常 | 保存示例课并提交小测 `[0, 0, 1]` → 查列表 → 独立新实例重开 → 导出 Markdown | 列表含 `attempt_count=1, best_score=2`；导出 `.md` 不含答案解析 | **PASS** | `test_history_reload_and_markdown_export` |
| TC-04 | `GET /api/learn/lessons/<id>` 等 | 异常 | 不存在的 `lesson_id` | 返回 HTTP 404 `课堂不存在` | **PASS** | `test_unknown_lesson_returns_404` |
| TC-05 | `POST /api/learn/topics` | 正常+异常 | 含 Markdown 格式引用 + 虚构幻觉引用（mock） | Markdown 合理引用保留，虚构引用被过滤并计入 `rejected` | **PASS** | `test_grounded_topics_and_hallucinations` |
| TC-06 | `POST /api/learn/lesson` | 正常 | mock 合法讲解结构 | 校验通过、落盘且公开视图隐藏 `correct` | **PASS** | `test_generated_lesson_is_validated_and_hides_answers` |
| TC-07 | `POST /api/learn/lesson` | 异常 | mock `AIError` / 缺失字段 / `finish_reason='length'` 截断 | 均返回 HTTP 502，不写入脏数据 | **PASS** | `test_ai_failure_and_missing_fields_return_502`, `test_truncated_ai_response_returns_502` |
| TC-08 | `POST /api/learn/lesson` & `topics` | 边界+异常 | 空字符串、超过长度上限（151 / 80001 字符） | 返回 HTTP 400 | **PASS** | `test_empty_and_overlong_inputs_return_400` |
| TC-09 | `tracer.py` & `/api/learn/trace` | 正常+边界 | `loop` `n=1, 3, 8`；`recursion` `n=1, 3, 5` | 累加为 `n(n+1)/2`，阶乘为 `1, 6, 120`，调用栈变化准确 | **PASS** | `test_loop_values`, `test_recursion_values_and_boundaries`, `test_trace_endpoint` |
| TC-10 | `tracer.py` | 边界+异常 | `n=0, 9, 1.5, True, '3'`、未知 `kind='sort'` | 全部抛出 `ValueError`（接口返回 HTTP 400） | **PASS** | `test_invalid_inputs` |
| TC-11 | `LessonStore`（优化 B：重启持久化） | 正常+边界 | 保存课堂与成绩 → 新建第二个 `LessonStore(同一路径)` 模拟重启 | 重启后课堂、历史最高分与 Markdown 导出全部保留 | **PASS** | `test_restart_preserves_lesson_attempt_and_export` |
| TC-12 | `LessonStore` | 边界+异常 | 超出 `max_items` 容量；`lessons.json` 内容损坏为非 JSON | 超容量按 FIFO 淘汰最早课堂；损坏 JSON 抛出 `ValueError` 且不覆盖原文件 | **PASS** | `test_evicts_oldest_and_orders_recent_first`, `test_corrupt_json_reports_error_without_overwrite` |
| TC-13 | `POST /api/learn/demo` & `GET /api/learn/samples/<name>` | 正常+安全 | 3 堂离线示例课（`loop`/`recursion`/`dict`）与非法 `topic_key`；白名单样本读取与路径穿越尝试 | 3 堂示例课均隐藏答案；非法 `topic_key` 返回 400；白名单返回 200，路径穿越返回 404 | **PASS** | `test_demo_variants_and_invalid_key`, `test_sample_allowlist_and_path_traversal` |
| TC-14 | `DELETE /api/learn/lessons/<id>` & `TraceStep.line` | 正常+异常 | 删除已存在/不存在课堂；检查循环与递归每步 `line` 行号 | 存在返回 200 且从持久化移除，不存在返回 404；每步均返回合法整数行号 | **PASS** | `test_delete_lesson_endpoint`, `test_delete_persists_and_missing_preserves_file`, `test_line_numbers_match_displayed_code` |

---

## 2. 单元测试原始终端输出

执行命令：`python -m unittest discover -s tests -v`

```text
test_ai_failure_and_missing_fields_return_502 (test_learning.LearningTests.test_ai_failure_and_missing_fields_return_502) ... ok
test_delete_lesson_endpoint (test_learning.LearningTests.test_delete_lesson_endpoint) ... ok
test_demo_hides_answers_and_quiz_scores (test_learning.LearningTests.test_demo_hides_answers_and_quiz_scores) ... ok
test_demo_variants_and_invalid_key (test_learning.LearningTests.test_demo_variants_and_invalid_key) ... ok
test_empty_and_overlong_inputs_return_400 (test_learning.LearningTests.test_empty_and_overlong_inputs_return_400) ... ok
test_generated_lesson_is_validated_and_hides_answers (test_learning.LearningTests.test_generated_lesson_is_validated_and_hides_answers) ... ok
test_grounded_topics_and_hallucinations (test_learning.LearningTests.test_grounded_topics_and_hallucinations) ... ok
test_history_reload_and_markdown_export (test_learning.LearningTests.test_history_reload_and_markdown_export) ... ok
test_home_and_ai_status (test_learning.LearningTests.test_home_and_ai_status) ... ok
test_incomplete_and_invalid_quiz_answers (test_learning.LearningTests.test_incomplete_and_invalid_quiz_answers) ... ok
test_sample_allowlist_and_path_traversal (test_learning.LearningTests.test_sample_allowlist_and_path_traversal) ... ok
test_trace_endpoint (test_learning.LearningTests.test_trace_endpoint) ... ok
test_truncated_ai_response_returns_502 (test_learning.LearningTests.test_truncated_ai_response_returns_502) ... ok
test_unknown_lesson_returns_404 (test_learning.LearningTests.test_unknown_lesson_returns_404) ... ok
test_corrupt_json_reports_error_without_overwrite (test_store_and_tracer.LessonStoreTests.test_corrupt_json_reports_error_without_overwrite) ... ok
test_delete_persists_and_missing_preserves_file (test_store_and_tracer.LessonStoreTests.test_delete_persists_and_missing_preserves_file) ... ok
test_evicts_oldest_and_orders_recent_first (test_store_and_tracer.LessonStoreTests.test_evicts_oldest_and_orders_recent_first) ... ok
test_restart_preserves_lesson_attempt_and_export (test_store_and_tracer.LessonStoreTests.test_restart_preserves_lesson_attempt_and_export) ... ok
test_invalid_inputs (test_store_and_tracer.TracerTests.test_invalid_inputs) ... ok
test_line_numbers_match_displayed_code (test_store_and_tracer.TracerTests.test_line_numbers_match_displayed_code) ... ok
test_loop_values (test_store_and_tracer.TracerTests.test_loop_values) ... ok
test_recursion_values_and_boundaries (test_store_and_tracer.TracerTests.test_recursion_values_and_boundaries) ... ok

----------------------------------------------------------------------
Ran 22 tests in 0.170s

OK
```

---

## 3. 优化前后真实对比记录

### 优化 A：主题原文引用校验（v1 严格去空白 vs v2 Markdown 归一化）

执行命令：`python tests/benchmark_grounding.py`（样本：`project/samples/sample_python_loops.md`，共 11 条人工标注测试候选：8 条有原文依据、3 条虚构幻觉）

```text
Grounding benchmark (fixed, manually labelled synthetic examples)
Cases: 11; valid: 8; fabricated: 3
Method       Valid accepted  Valid rejected  Fabricated blocked
v1 strict                 4               4                   3
v2 markdown               8               0                   3

Case                          Expected    v1       v2
verbatim / for loop          valid      accept   accept
verbatim / output            valid      accept   accept
format removed / bold        valid      reject   accept
format removed / backticks   valid      reject   accept
format removed / heading     valid      accept   accept
format removed / list        valid      accept   accept
case variation / loop        valid      reject   accept
punctuation / call stack     valid      reject   accept
fabricated / wrong output    fake       reject   reject
fabricated / wrong rule      fake       reject   reject
fabricated / absent topic    fake       reject   reject

Counts describe only these examples; substring matching does not prove semantic truth.
```

**结论（客观边界）**：
- 在同一份 Markdown 课程样本的 11 条固定用例中，v1（`normalize_strict`）因仅去除空白字符，导致去掉 `**`、`` ` ``、大小写或中英文标点变化后的 4 条合理引用被误拒（合理引用通过率 4/8 = 50%）；
- v2（`normalize_for_grounding`）将合理引用通过率提升至 8/8（100%），误拒数从 4 降至 0，同时 3 条虚构引用保持 3/3（100%）拦截；
- 上述数据仅反映该固定样本集表现，子串匹配不能替代语义真实性判断。

### 优化 B：课堂存储持久化（v1 纯内存字典 vs v2 JSON 原子存储）

| 对比维度 | v1（内存字典 `LESSONS = {}`） | v2（`LessonStore` + `data/lessons.json`） | 验证方式 |
| --- | --- | --- | --- |
| 服务重启后提交小测/回看课堂 | 内存清空，接口返回 HTTP 404，需重新生成 | 重启后新实例自动读取 `lessons.json`，课堂、历史最高分与导出均正常 | `test_restart_preserves_lesson_attempt_and_export`（PASS） |
| 写入中断容错 | 无持久化 | 同目录临时文件写入 + `os.replace` 原子替换；损坏文件报 `ValueError` 不静默覆盖 | `test_corrupt_json_reports_error_without_overwrite`（PASS） |

## 4. 2026-12-15 补充验收记录

### 离线课堂与重启

学生在浏览器中确认了循环示例课的三道题、提交前隐藏答案、A/C/B 得 3 分及逐题解析，并确认了循环和递归演示、历史重开、Markdown 下载、临时课堂删除与两份样本载入。以上为学生口头反馈，未附屏幕截图。

Codex 重启本机 Flask 服务，前后分别请求 `GET /api/learn/lessons`。两次课堂摘要完全相同，均有 3 堂课、8 次作答，最近一堂课的最高分为 3/3。重启前后存储文件的 SHA-256 相同。

### 真实 DeepSeek 接口与课堂流程

Codex 通过 Flask 测试客户端调用项目路由，使用独立临时存储。模型配置为 `deepseek-chat`，应用实际向 DeepSeek 发起请求。此次验收独立于 22 项单元测试。受限环境首次请求无法联网，返回 502。允许联网后得到下表结果，时间为本次本地路由耗时。

| 操作与输入 | 预期 | 本次观察 |
| --- | --- | --- |
| 载入 `project/samples/sample_syllabus_cs101.md`，提交至 `POST /api/learn/topics` | 教学主题有原文依据，排除日期与评分政策 | HTTP 200，1.22 秒。返回 10 条，10 条引用均逐字出现在样本中。没有日期或评分政策。过滤器拒绝 0 条。 |
| 选择「for 循环与 range」，使用同一份大纲，提问「为什么 range(1, 4) 不包含 4？请用累加例子逐轮解释 total 的变化。」 | 有讲解、示例、易错点和三道题，提交前隐藏答案 | HTTP 200，2.71 秒。讲解中的累加值为 0 → 1 → 3 → 6。三道题均只返回题干与选项。 |
| 根据题意独立选择 B/B/C，再把第一题改成 A，分别提交至 `POST /api/learn/quiz` | 第一次全对，第二次仅第一题错误 | 两次均为 HTTP 200。得分依次为 3/3、2/3，反馈与预期一致。 |
| 新建应用实例读取同一临时文件，再请求课堂详情和导出接口 | 历史成绩保留，导出含题目和选项且不附答案解析 | 记录 2 次作答，最高分 3/3。公开课堂与初次响应相同。导出 HTTP 200，含标题、讲解、示例、易错点和全部题目选项，未含三条答案解析。 |

本次三题分别考查 `range(1, 4)` 的取值、累加结果和如何包含 4，对应答案为 1、2、3 组成的序列，总和 6，以及 `range(1, 5)`。复测时应按新题目判断答案，模型可能改变题目和选项顺序。此次只核对了一个主题，未执行生成的代码，也未进行跨浏览器测试。

## 5. 2026-12-16 本机隐私检查

本节记录由 Codex 执行的验证。项目使用 Python 3.13 和 Flask 3.1.3。新增的 9 项测试位于 `project/tests/test_privacy.py`。在 `project/` 运行 `python -m unittest discover -s tests -v`，原有 22 项和新增 9 项全部通过。AI 路径使用模拟响应。本次未向 DeepSeek 发送任何大纲。

| 验证 | 预期 | 观察 |
| --- | --- | --- |
| 混合中英文样本 | 替换 2 处姓名、2 处学号、1 处邮箱、3 处电话，第二次处理保持文本不变 | 各项数量和输出逐字匹配 |
| 课程名称、编号、日期、评分比例、ISBN、装饰器 | 不误删 | 测试字符串保持不变 |
| 材料长度 | 80,000 字符允许，80,001 字符拒绝 | HTTP 200 和 400 |
| 只预览，不确认 | 不调用模型或保存课堂 | 模拟调用次数为 0，临时存储文件未创建 |
| 修改材料、知识点或提问后沿用旧凭据，或跨接口使用 | 拒绝提交 | HTTP 400，未调用模型 |
| 两条 AI 路径确认后提交 | 只向模拟模型传入预览文本 | 逐字段比对通过 |

浏览器复核使用临时课堂存储和模拟 AI。粘贴 README 的虚构示例后显示四处替换，取消保留原文，确认应用仅更新材料框。整理主题返回模拟的 Functions。生成讲解前修改提问并重新检查，新增的邮箱被替换成 `[EMAIL]`，模拟讲解回显了最终确认的字段。

### 真实大纲的本机检查

对本机五份课程大纲转换得到的 Markdown 分别运行 `privacy.redact(text)`，仅记录汇总。表中各项均为替换次数，重复出现分别计数。原件及预览文本未加入提交包。

| 课程 | 邮箱 | 电话 | 姓名 | 学号 | 逐字保留的 HTML 表格 |
| --- | ---: | ---: | ---: | ---: | ---: |
| CPS 3320 | 13 | 3 | 3 | 0 | 3 |
| CPS 3440 | 13 | 3 | 3 | 0 | 2 |
| CPS 4150 | 13 | 3 | 3 | 0 | 9 |
| MATH 2526 | 13 | 2 | 2 | 0 | 9 |
| BIO 1300 | 14 | 2 | 3 | 0 | 1 |

初版只识别带标签的姓名，遗漏正文中紧邻邮箱的 Dr. 联系人。增加该规则后，每份大纲各多替换一处。五份结果均未保留原始 Instructor Name 行中出现的完整姓名或 @ 符号，全部 24 个 HTML 表格原样保留。再次处理同一输出时结果不变。

没有逐条人工标注所有个人信息，无法据此推算脱敏准确率或保证无遗漏。表格中的个人信息也需要人工检查。本次未测试五门课的主题提取质量，也未收集用户试用反馈。

## 6. 2026-12-16 五份真实大纲节选的主题提取

在第 5 节的离线检查之后，另取课程表及评分节选，完成五次真实 DeepSeek 主题请求。模型输出 80 个候选，当时的 v2 保留 59 个，覆盖预设的 92 个参考项中的 60 个。详见[实测汇总和限制](syllabus-20261216/README.md)及[逐条记录](syllabus-20261216/review.md)。在 `project/` 下运行 `python tests/benchmark_syllabus.py` 可离线复算。本节保留当时的输出。脚本中的两种实验规则与当前 v3 不同。

## 7. 2026-12-16 当前版本的离线复测

在 `project/` 运行 `python -m unittest discover -s tests -v`，共 31 项通过，末行 `OK`。测试中的 AI 接口使用模拟响应。第 2 节的输出是早期版本留档。三个 benchmark 脚本单独运行，不算入 31 项。

运行 `python tests/benchmark_tables.py`。脚本校验材料的 SHA-256，使用第 6 节的原始候选及参考标注，先确认能重现 v2 输出，再调用当前默认过滤流程。不调用模型，不修改原始记录。

| 课程 | 候选数 | v2 保留 | v3 保留 | v2 覆盖 | v3 覆盖 |
| --- | ---: | ---: | ---: | ---: | ---: |
| CPS 3320 | 17 | 13 | 15 | 12/18 | 18/18 |
| BIO 1300 | 16 | 15 | 16 | 15/16 | 16/16 |
| 合计 | 33 | 28 | 31 | 27/34 | 34/34 |

一条候选可以对应多个参考知识点。每门课对保留候选关联的参考编号取并集，再合计两门课的覆盖数。新版恢复了 CPS 3320 的“列表、文件与循环”“条件语句与筛选”“字典与频率分析”，同时排除了依据较弱的“函数：进阶主题”。BIO 1300 恢复了“细胞周期”。这里只验证固定样本的覆盖情况，不能推算模型准确率或学生学习效果。
