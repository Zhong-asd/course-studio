# 05 — Innovation and Distinctive Highlights

## Comparison with Common Practice

| 维度 | 常见做法（直接用通用 AI 聊天 / 简单套壳脚本） | Course Studio 的针对性改进 | 代码与证据位置 |
| --- | --- | --- | --- |
| **AI 幻觉控制** | 直接展示模型生成的主题列表，容易夹带课件未提及的内容；或做严格原文子串比对，遇到 Markdown 符号就误杀 | 引入「原文引用 + Markdown/标点/大小写归一化核验」，展示出处并统计已过滤的候选数 | `project/learning.py` (`normalize_for_grounding`, `filter_grounded_topics`)；`project/tests/benchmark_grounding.py`；`project/docs/evidence/testing/test-records.md` |
| **自测防偷看与留存** | 题目和答案同时输出，或课堂仅存内存重启即失效 | `public_lesson()` 在下发前端前严格剥离 `correct` 和 `explanation`；交卷后由服务端判分并原子写入 `data/lessons.json`，支持重启回看与一键导出无答案 `.md` 复习笔记 | `project/learning.py` (`public_lesson`, `quiz`)；`project/lesson_store.py` (`LessonStore`)；`project/tests/test_learning.py` |
| **动态过程可视化与安全边界** | 要么纯静态文字讲循环/递归，要么直接 `exec()` 执行模型代码带来严重安全隐患 | 采用「后端纯 Python 生成器计算状态 + 前端独立 `/lab` 页面安全单步播放」解耦架构，绝不执行 AI 生成代码，前端全程 `textContent` 防 XSS | `project/tracer.py` (`iter_trace`, `TraceStep`)；`project/templates/base.html`, `lab.html` |
| **可复现性与零门槛体验** | 依赖重（大量 SDK）、无 API Key 就完全无法演示 | 仅依赖 `Flask==3.1.3`，内置人工示例课 + 交互实验室 + 历史回看与导出均可**零 API Key 端到端运行** | `project/requirements.txt`；`project/README.md`；`project/tests/test_learning.py` |

## Measurable Effects
1. **引用核验误拒率下降**：在 `project/samples/sample_python_loops.md` 的 11 条固定样本中，v2 归一化策略将合理引用误拒数从 4 条降至 0 条（通过率 4/8 → 8/8），同时保持 3/3 虚构引用 100% 拦截（详见 `project/docs/evidence/testing/test-records.md`）。
2. **重启容错与数据安全**：模拟进程重启后历史课堂、最高分与 Markdown 导出 100% 保留；人为损坏 JSON 文件时明确报错且不覆盖原文件（详见 `project/tests/test_store_and_tracer.py`）。
3. **发送前核对**。用户可以在本机修改材料、知识点和提问。模拟请求验证了更改内容后旧凭据失效。五份真实大纲的本地检查保留了全部 24 个 HTML 表格，见[测试记录第 5 节](evidence/testing/test-records.md)。
4. **跨行的课表引用**。CPS 3320 的“列表、文件与循环”和 BIO 1300 的“细胞周期”在 v2 中被过滤，当前版本可在同列找到依据。两份样本合计覆盖 34/34 个参考项，详见[测试记录第 7 节](evidence/testing/test-records.md)。覆盖数不能衡量讲解质量。
