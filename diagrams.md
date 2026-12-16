# Course Studio — 系统三图（工作流程图、系统架构图、模块调用图）

> 这三张 Mermaid 图包含本机预览流程。页面交互见 `project/static/privacy.js`，输入和确认检查见 `project/learning.py`，替换规则与凭据校验见 `project/privacy.py`。同目录 PNG 为演示用摘要图，详细分支见下文。

---

## 1. 工作流程图（Workflow Diagram，含边界与错误处理分支）

```mermaid
flowchart TD
    Start([用户访问 http://127.0.0.1:5000]) --> Mode{选择使用路径}

    %% 路径 A：内置示例课 / 历史课堂（无 API Key）
    Mode -->|无密钥体验| Demo["点击「打开内置示例课」<br/>POST /api/learn/demo"]
    Demo --> SaveDemo["LessonStore.save()<br/>原子写入 data/lessons.json"]
    SaveDemo --> PublicView["public_lesson() 剥离 correct 与 explanation<br/>渲染讲解与 3 道单选题"]

    %% 路径 B：AI 课程材料整理与讲解
    Mode -->|上传/粘贴课件材料| Upload["读取 .md/.txt 或文本"]
    Upload --> ValidMat{材料长度 1~80000 字符?}
    ValidMat -->|否| Err400A["返回 HTTP 400<br/>前端红色提示参数错误"]
    ValidMat -->|是| Review["本机 POST /api/learn/privacy<br/>编辑后重新检查"]
    Review -->|取消或仅应用到材料框| Local([不调用 AI])
    Review -->|确认整理主题| Topics["POST /api/learn/topics<br/>校验预览凭据"]
    Topics -->|失败| Err400A
    Topics -->|通过| CallAI1["ai_service.ask_json()<br/>调用 DeepSeek JSON 接口"]
    CallAI1 --> AIStatus1{API 调用与 JSON 解析成功?}
    AIStatus1 -->|否：缺密钥/超时/HTTP错误/截断| Err502A["抛出 AIError → 返回 HTTP 502<br/>不写入任何无效数据"]
    AIStatus1 -->|是| Filter["filter_grounded_topics()<br/>table_grounding.make_matcher()<br/>普通文本和课表同列引用核对"]
    Filter --> ShowTopics["展示有原文依据的主题<br/>并显示已过滤的候选数"]
    ShowTopics --> CheckLessonInputs["本机预览材料、知识点与提问<br/>POST /api/learn/privacy"]
    Mode -->|直接填写知识点| CheckLessonInputs
    CheckLessonInputs -->|取消| Local
    CheckLessonInputs -->|确认| CheckToken["POST /api/learn/lesson<br/>校验预览凭据"]
    CheckToken -->|失败| Err400A
    CheckToken -->|通过| GenLesson["ai_service.ask_json()"]
    GenLesson --> Verify{"verify_lesson()<br/>校验字段与 4 选项/答案索引"}
    Verify -->|不通过| Err502B["抛出 AIError → 返回 HTTP 502"]
    Verify -->|通过| SaveDemo

    %% 小测评分与持久化
    PublicView --> SubmitQuiz["用户提交答案<br/>POST /api/learn/quiz"]
    SubmitQuiz --> CheckLesson{课堂 ID 存在?}
    CheckLesson -->|否| Err404["返回 HTTP 404 课堂不存在"]
    CheckLesson -->|是| CheckAns{"答案数量匹配且为<br/>0~3 整数 (非 bool)?"}
    CheckAns -->|否| Err400B["返回 HTTP 400 请回答每一道题"]
    CheckAns -->|是| Grade["服务端 zip() 逐题判分<br/>record_attempt() 持久化成绩"]
    Grade --> ShowFeedback["返回得分、正确答案与逐题解析<br/>可在「历史课堂 /history」回看"]
    ShowFeedback --> Export["点击「导出 Markdown 笔记」<br/>GET /api/learn/lessons/&lt;id&gt;/export"]
    Export --> Download([浏览器下载 lesson-&lt;id&gt;.md])

    %% 路径 C：交互实验室
    Mode -->|交互实验室 /lab| TraceReq["选择 loop / recursion 与 n<br/>POST /api/learn/trace"]
    TraceReq --> CheckN{"kind 合法且<br/>type(n) is int 且 1 <= n <= 8?"}
    CheckN -->|否| Err400C["抛出 ValueError → 返回 HTTP 400"]
    CheckN -->|是| BuildTrace["tracer.build_trace()<br/>iter_trace() yield 逐步状态"]
    BuildTrace --> Replay([前端「上一步 / 下一步」单步播放])
```

---

## 2. 系统架构图（System Architecture Diagram）

```mermaid
flowchart LR
    subgraph Client["表现层（Browser / Jinja2 多页模板）"]
        HTML["templates/base.html<br/>studio.html (/) · lab.html (/lab) · history.html (/history)<br/>(textContent 防 XSS / Blob 导出)"]
    end

    subgraph WebLayer["Web 入口与路由层（Flask）"]
        APP["app.py<br/>create_app() 应用工厂<br/>/ · /lab · /history · /api/ai/status<br/>统一 JSON 错误兜底"]
        ROUTE["learning.py<br/>Blueprint('learning')<br/>参数校验 · 引用过滤<br/>课堂公开视图 · 小测判分"]
    end

    subgraph CoreLayer["核心业务与数据层（Pure Python）"]
        TABLE["table_grounding.py<br/>课表引用与教学候选筛选"]
        PRIV["privacy.py<br/>本机替换、计数与预览凭据"]
        STORE["lesson_store.py<br/>LessonStore<br/>JSON 原子读写 · 容量淘汰<br/>成绩记录 · Markdown 导出"]
        TRACER["tracer.py<br/>TraceStep (@dataclass)<br/>iter_trace() 生成器<br/>build_trace() 序列构建"]
        AI["ai_service.py<br/>config() · ask_json()<br/>AIError 自定义异常<br/>urllib.request 客户端"]
    end

    subgraph External["存储与外部服务"]
        FILE[("data/lessons.json<br/>本地持久化存储")]
        ENV[(".env / 环境变量<br/>仅后端读取密钥")]
        DS(("DeepSeek Chat API<br/>HTTPS JSON Mode"))
    end

    HTML <-->|HTTP GET / POST JSON| APP
    APP --> ROUTE
    APP --> STORE
    APP --> AI
    ROUTE --> STORE
    ROUTE --> TRACER
    ROUTE --> AI
    ROUTE --> PRIV
    ROUTE --> TABLE
    STORE <-->|临时文件 + os.replace| FILE
    AI -->|读取配置| ENV
    AI <-->|HTTPS POST| DS
```

---

## 3. 模块调用图（Module Call Diagram）

以下以核心闭环「**AI 生成课堂 → 持久化保存 → 服务端小测判分 → 导出笔记**」及「**单步执行演示**」为例，展示精确的函数调用链、入参类型与返回值结构：

```mermaid
sequenceDiagram
    autonumber
    participant UI as Browser UI<br/>(studio / lab / history.html)
    participant APP as app.py<br/>(Flask WSGI)
    participant LR as learning.py<br/>(Blueprint)
    participant PR as privacy.py
    participant AI as ai_service.py
    participant LS as lesson_store.py<br/>(LessonStore)
    participant TR as tracer.py

    Note over UI,LS: 链路 1：生成讲解并保存课堂
    UI->>APP: POST /api/learn/privacy (mode=lesson)
    APP->>LR: privacy_preview()
    LR->>PR: preview(fields), preview_token(mode, fields)
    PR-->>LR: fields: dict, counts: dict, token: str
    LR-->>UI: 展示可编辑预览，编辑后重查，取消则结束
    UI->>APP: POST /api/learn/lesson {topic, material, question, confirmed: true, token}
    APP->>LR: lesson()
    LR->>LR: confirmed_fields('lesson') 校验输入与确认标记
    LR->>PR: matches_preview(mode, fields, token)
    PR-->>LR: bool，失败则 HTTP 400 并停止
    LR->>AI: ask_json(system: str, data: dict)
    AI->>AI: config() -> dict[str, str]
    AI-->>LR: dict (AI 返回的 JSON 字典) 或 raise AIError
    LR->>LR: verify_lesson(result: dict) -> None
    LR->>LS: save(result: dict) -> dict (含 id, created_at, attempts)
    LS->>LS: _read() -> list[dict]<br/>_write(lessons[-30:]) 原子替换
    LR->>LR: public_lesson(record: dict) -> dict (剥离 correct/explanation)
    LR-->>UI: HTTP 200 JSON (公开课堂视图)

    Note over UI,LS: 链路 2：服务端小测判分与成绩持久化
    UI->>APP: POST /api/learn/quiz {id: str, answers: list[int]}
    APP->>LR: quiz()
    LR->>LS: get(lesson_id: str) -> dict | None
    LR->>LR: zip(answers, questions) 逐题比对并计算 score
    LR->>LS: record_attempt(lesson_id: str, score: int, total: int) -> dict
    LS->>LS: _write(lessons) 落盘
    LR-->>UI: HTTP 200 JSON {score, total, feedback}

    Note over UI,TR: 链路 3：循环 / 递归单步执行演示
    UI->>APP: POST /api/learn/trace {kind: str, n: int}
    APP->>LR: trace()
    LR->>TR: build_trace(kind: str, n: int) -> list[dict]
    TR->>TR: iter_trace(kind, n) yield TraceStep(label, stack, value, line)
    TR-->>LR: list[dict] (asdict 转换)
    LR-->>UI: HTTP 200 JSON {steps: list[dict], kind: str}
```
