# 01 — Project Overview

## Intended Users
高校本科生（尤其是 Python 编程入门课程学习者），以及需要在复习阶段快速梳理课程大纲与核心概念的自学者。

## Context of Use
学生在课前预习、课后复习或备考阶段，手头通常有课程大纲（Syllabus）或由 PDF 转换得到的 Markdown 课件笔记。学生可以在本地启动 Course Studio（Web 工作台），在浏览器中导入材料、聚焦具体困惑获取结构化讲解、用交互实验室观察循环与递归的逐步执行状态，并通过小测检验理解、导出 Markdown 笔记留存复习。

## Project Purpose
构建一个轻量、可离线体验、架构清晰且具备防幻觉与安全边界的本地学习工作台 **Course Studio**：
1. 在本机预览并确认脱敏后的内容，再从材料和课表中提取带原文引用的知识主题；
2. 针对学生具体困惑生成结构化讲解、代码示例、易错点与 3 道单选题（同时提供零 API Key 的内置示例课）；
3. 通过纯 Python 后端计算的步进实验室，直观展示 `for` 循环累加与递归 `factorial(n)` 调用栈变化；
4. 服务端隐藏答案判分，并将课堂与测验成绩持久化到本地 JSON，支持重启后回看与一键导出 Markdown 复习笔记。

## Basic Project Details
- 项目名称：Course Studio（AI 课程讲解与交互演示助手）
- 技术栈：Python 3.13（兼容 3.10+）、Flask `3.1.3`、Python 标准库（`urllib.request`、`json`、`re`、`pathlib`、`dataclasses`、`tempfile`、`unittest`）、原生 HTML/CSS/JavaScript
- 项目基本声明与提交人信息详见提交根目录 `00-submission.json`。
- 安装与运行步骤详见 `project/README.md`。
