# 02 — Problem Definition and Practical Value

## Existing Approach and Its Limitations
学生在复习 Python 课程时，通常采用两种常见做法，均存在明显痛点：
1. **直接阅读静态大纲/讲义**：面对 `for` 循环变量更新、递归调用栈压栈/出栈等动态过程，静态文字与代码片段难以直观展示每一步状态变化。
2. **直接向通用 AI 聊天窗口提问**：
   - **容易产生脱离课件的幻觉**：模型常引入课程未讲过的概念或虚构「大纲要求」，学生难以核对出处；
   - **答案与题目同时暴露**：聊天窗口直接把选项和答案解析一起输出，缺乏先独立作答再反馈的自测闭环；
   - **记录零散难复用**：对话关闭或刷新后难以结构化回看历史得分与整理复习笔记；
   - **直接运行 AI 代码存在安全风险**。

## What Course Studio Improves
1. **原文引用归一化核验**（`project/learning.py`：`normalize_for_grounding`、`filter_grounded_topics`）：要求 AI 提取主题时附带原文引用，后端对 Markdown 格式、大小写和常见标点做归一化后与原始材料比对，自动拦截无原文依据的虚构主题，同时显著降低格式化课件上的误拒率。
2. **服务端防偷看小测 + 本地持久化**（`project/learning.py`：`public_lesson`、`quiz`；`project/lesson_store.py`：`LessonStore`）：下发前端时剥离正确答案与解析，交卷后由后端统一判分并将历史课堂与最佳成绩原子写入 `data/lessons.json`，重启后可随时重做并导出 `.md` 笔记。
3. **安全解耦的步进执行实验室**（`project/tracer.py`：`iter_trace`、`build_trace`）：Python 后端通过生成器逐步计算变量与调用栈状态，浏览器仅做安全播放，绝不 `eval`/`exec` 任何 AI 生成代码。
4. **零依赖门槛与无密钥体验**：仅需安装 `Flask==3.1.3`，无需配置 API Key 即可完整体验内置示例课、小测、交互实验室、历史回看与 Markdown 导出。

## Evidence and De-identified Samples
- [五门课的真实大纲节选测试](evidence/testing/syllabus-20261216/README.md)使用 `project/samples/real-world/` 中的课程表和考核信息。归档时的 v2 在五次有效调用中保留 59 个主题，覆盖 60/92 个预设参考项。CPS 4150 的复杂表格导致多条引用无法连续匹配。该测试仅评估主题提取。
- 去标识化课程样本：
  - `project/samples/sample_python_loops.md`（含 Markdown 粗体、行内代码、标题与列表的循环/递归笔记样本）
  - `project/samples/sample_syllabus_cs101.md`（含课程目标、每周主题及非教学日期/评分段落的虚构大纲样本）
- [测试记录](evidence/testing/test-records.md)第 3 至 5 节分别记录引用核验对比、虚构样本的真实 API 验收、五份真实大纲的本地脱敏检查。后者仅验证本地替换及表格保留情况，未评估这些课程的 AI 讲解质量。

当前版本用 `table_grounding.py` 按主题列核对跨行引用。对同一批已保存的候选做离线回放，CPS 3320 与 BIO 1300 合计覆盖的参考项从 27/34 增至 34/34。计算方法见[测试记录第 7 节](evidence/testing/test-records.md)。
