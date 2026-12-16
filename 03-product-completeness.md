# 03 — Product Completeness

## Core Features Implemented
导入材料后可用“一键脱敏”预览并编辑副本。两条 AI 路径都会先调用 `POST /api/learn/privacy`，确认后才向模型发送预览字段。见 `project/README.md` 的“本机隐私检查”及 `project/tests/test_privacy.py`。

1. **课程材料导入与防幻觉主题提取（`POST /api/learn/topics`、`GET /api/learn/samples/<name>`）**：支持上传 `.md/.txt`、一键载入白名单去标识化样本或粘贴课程文本，调用 DeepSeek 提取知识主题并用 `filter_grounded_topics()` 过滤无原文依据候选，前端明确显示原文出处与已过滤数量。
2. **结构化知识讲解与 3 堂离线示例课（`POST /api/learn/lesson`、`POST /api/learn/demo`）**：支持针对特定知识点和学生困惑请求生成「分步讲解 + 代码例 + 易错点 + 3 道单选题」（校验允许 1 至 5 题）；同时内置循环、递归、字典 3 堂人工示例课，无需 API Key 即可完整运行。
3. **服务端小测评分、历史持久化、学习统计与 Markdown 导出（`POST /api/learn/quiz`、`GET/DELETE /api/learn/lessons*`）**：下发前端前剥离答案索引与解析；交卷后由服务端判分、记录历史得分并原子写入 `data/lessons.json`（上限 30 堂，重启保留）；`/history` 页面提供学习概览统计、重新打开、确认删除与一键下载 `.md` 复习笔记。
4. **循环与递归交互式单步实验室（`POST /api/learn/trace`、`/lab`）**：支持 `loop`（1 到 n 累加）与 `recursion`（`factorial(n)` 调用栈）在整数 `1 <= n <= 8` 范围内的逐步状态计算，并支持**代码行同步高亮**与**自动播放 / 暂停**。

## Workflow Diagram Location
- 工作流程图（含边界校验与 400 / 404 / 502 错误处理分支）：见 `project/docs/evidence/architecture/diagrams.md` 第 1 节。

## Steps to Reproduce a Core Task (No API Key Required)
- 完整的 5 步无密钥端到端复现操作与每一步预期结果，详见 `project/README.md` 的「无需 API Key 的完整核心任务」章节。
- 自动化回归验证与实测结果见 `project/docs/evidence/testing/test-records.md`。

## Known Issues and Boundaries
1. **AI 内容正确性边界**：AI 生成的讲解、题目及答案可能存在偏差，需结合原课件核对；模型调用受网络、密钥和配额影响。
2. **引用核验语义边界**：`normalize_for_grounding()` 与 `table_grounding.make_matcher()` 共同核对普通文本和表格引用，可以过滤部分找不到出处的引用，但不能等价于语义真实性证明。
3. **演示范围边界**：交互实验室仅提供固定的循环累加和递归阶乘（`n ∈ [1, 8]`），不支持对任意 AI 生成代码动态执行（有意为之的安全设计）。
4. **文件格式与并发边界**：不直接解析 PDF（需先用外部工具如 MinerU 转为 Markdown）；`data/lessons.json` 面向单进程本地使用，不提供多进程并发锁；JSON 文件人为损坏时主动报错而不静默覆盖。
5. **验证范围**。自动化测试模拟 AI 响应。12 月 15 日的 DeepSeek 实测早于本地预览功能。新版验证见[测试记录第 5 节](evidence/testing/test-records.md)。正则规则可能漏掉未标注的个人信息，需人工核对。
