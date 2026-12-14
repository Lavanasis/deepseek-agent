# 人脸鉴伪对话系统 技术方案

> 版本：v0.3
> 日期：2026-12-12
> 参考工程：EchoMind（多 Agent 客服系统）
> 当前状态：仅算法 1 可用；一个 conversation 最多对应一个 case；本期只实现单算法决策，预留算法 2 融合接口

> 2026-12-14 变更：`cases.status` 收敛为 `analyzing / ready / failed`（创建即 analyzing，取消 registered）；报告不再返回 `mediaId / evidenceIds / basis`；`GET /evidence/{id}` 已下线，证据仅供 Agent 追问上下文使用。

---

## 1. 背景与目标

### 1.1 产品定位

一个"可追问的鉴伪报告系统"，不是"上传后出一段话"的玩具。

用户上传一张图片，或粘贴一个视频链接，系统产出：

1. 算法给出的伪造概率与判定（真 / 假 / 证据不足）；
2. 如果是视频，给出高风险时间段；
3. 每条结论都能点开看到对应证据（热力图、区域占比、时序指标、关键帧）；
4. 用户可以继续追问"为什么是这一段""第 21 秒呢"，系统会调用新的分析工具再回答。

核心卖点不是"接了大模型"，而是**结论可追溯、可复现、会承认不知道**。

### 1.2 当前约束

| 约束 | 影响 | 应对 |
|---|---|---|
| 当前只有算法 1 | 没有交叉验证，判定只能依赖单一模型 | 报告直接按单算法结构输出；措辞标注"单一模型判断"，阈值取保守值 |
| 后续会加入算法 2 | 决策逻辑会从单模型阈值变成多模型融合 | 算法层与决策层分离；本期只实现 `SingleAlgorithmPolicy`，预留 `FusionPolicy` |
| 算法输出只有概率 / logits / 可选热力图 | 不能凭空产出语义区域、身份、跨模型一致率 | Evidence 只记录算法真实可测的事实；没有的字段直接不产生 |
| 算法训练数据是裁剪后的人脸 | 直接对任意原图推理可能失准 | 统一走 `FaceCropper`（face_alignment 检测 + 1.5 倍扩展 + resize），不再要求用户手工裁剪 |
| 输入只有两种：图片上传、视频 URL | 不需要做实时流、摄像头、批量目录 | 两条接入链路分别设计 |
| 大模型为 DeepSeek（纯文本） | 模型看不到像素 | 算法产事实，模型只做语言转换 |
| 一个 conversation 最多一个 case | 追问上下文不会串 | case 与 conversation 一对一；同一会话再次上传媒体时要求新建会话 |

### 1.3 设计原则

1. **不让大模型看图。** 像素由算法负责，模型只把结构化证据翻译成人话。
2. **结论必须是对象，不是字符串。** 报告用 JSON 承载，前端渲染、Agent 回答、评测打分共用同一份真相。
3. **每句话都要有出处。** 解释里的每条结论必须引用 `evidence_id`，否则不允许输出。
4. **先跑通契约，再接模型。** 第一阶段不接 LLM，用固定模板渲染，先验证"算法输出的事实够不够解释"。
5. **单算法就说单算法。** 不制造多模型投票的印象，置信度和措辞都要相应保守。
6. **证据只写能测到的东西。** 语义区域、身份、跨模型一致率等算法 1 不提供的内容，不进入 Evidence schema。
7. **一个 conversation 最多一个 case。** case 是会话内的唯一检测任务，追问自然绑定到该 case，不需要 Agent 猜"你在问哪次检测"。

---

## 2. 系统总览

### 2.1 三层架构

```text
① 接入与登记
   图片上传 / 视频 URL  →  媒体指纹(sha256) + 元数据  →  异步任务(202 + 进度事件)

② 算法与证据
   图片：算法 1 单次推理 → 概率 + 可选热力图 + 元数据
   视频：抽帧 → 逐帧推理 → 聚合 → 时间线（派生能力，不是新模型）
   →  Evidence（只记录概率、热力图统计、元数据、片段分数）

③ 对话与报告
   编排器(选工具) → 解释生成 + 引用校验  → 报告 / 追问 / 流式输出
```

三层之间的交付物：

```text
media_id  →  evidence[]  →  report + 对话
```

### 2.2 一次请求的完整链路

```text
客户端
  │  POST /media/images（上传） 或 POST /media/video-urls（粘贴链接）
  ▼
媒体登记：计算 sha256、ffprobe/Pillow 探测、落盘、去重命中
  │
  │  POST /conversations/{conversation_id}/cases {mediaId}
  ▼
任务入队（P1 进程内队列，视频阶段迁移 Redis Stream） → worker 执行
  │
  ├─ 图片：算法 1 单次推理 → 证据 3~4 条
  └─ 视频：抽帧 → 逐帧推理 → 候选段 → 聚合 → 时间线证据
  │
  ▼
报告生成（结构化 JSON） → SSE 推送 progress / evidence / done
  │
  ▼
用户提问（同一 conversation / 同一 case 内）
  │
  ▼
编排器：能否用现有证据回答？
  ├─ 能 → 解释生成 → 校验 → 回答
  └─ 不能 → 调 analyze_segment 等工具 → 新证据入集 → 再回答
```

### 2.3 谁在做决定

整条链路只有一个原则：**能用确定性代码判断的，不交给模型。**

| 决策 | 由谁决定 | 原因 |
|---|---|---|
| 这是文件还是链接 | 请求形态（multipart / JSON） | HTTP 层面已经确定 |
| 这是图片还是视频 | 文件头 + 真实解码 / ffprobe | 事实问题，不能靠猜 |
| 人脸是否已裁剪 | 统一 `FaceCropper` | 用 face_alignment 检测关键点，按 1.5 倍扩展后裁剪；多人脸取最大人脸 |
| 伪造概率是多少 | 算法 1 | 模型问题 |
| 判真 / 假 / 证据不足 | `DecisionPolicy`（本期单算法阈值策略） | 必须可审计、可调；未来算法 2 只替换策略 |
| 用户问的是哪一段 | 规则优先，Agent 兜底 | 语义问题 |
| 现有证据够不够回答 | Agent | 语义问题 |
| 要不要再调工具、调哪个 | Agent（白名单内） | 语义问题 |
| 这句话该怎么说 | Agent（受证据约束） | 语言问题 |
| 这句话能不能这么说 | 校验器（代码） | 可信度问题，不交给模型 |

Agent 从头到尾**不接触原始输入**，只接触 `case_id` 和证据集。到它出场时，媒体类型早已确定。

### 2.4 报告与回答是两条生成路径

两条路径共用同一份证据，但生成方式不同：

| 路径 | 触发 | 生成方式 |
|---|---|---|
| 首次报告 | `POST /conversations/{id}/cases` 完成分析 | P1 用模板拼装；P2 增加 LLM 摘要 |
| 追问回答 | `POST /conversations/{id}/messages` | Agent 判断 → 可能调工具 → 解释计划 → 校验 → 渲染 |

不要把它们混成一个"什么都答"的聊天接口，否则报告会退化成一段无法校验的文本。

### 2.5 失败路径与降级

| 故障点 | 用户看到 | 系统行为 |
|---|---|---|
| 图片格式伪装 / 解码失败 | `400 INVALID_IMAGE` | 不进算法 |
| 未检测到人脸 | `422 FACE_NOT_FOUND` | `FaceCropper` 返回空；不硬跑分类器 |
| URL 指向内网 | `400 URL_FORBIDDEN` | 下载前拦截 |
| 视频超时长 / 超大 | `422 VIDEO_TOO_LONG` | 不静默截断 |
| 同一 conversation 已有 case | `409 CASE_ALREADY_EXISTS` | 提示新建会话后再上传新媒体 |
| 算法超时或崩溃 | 报告 `status=failed` | 不输出任何结论 |
| LLM 超时 | 仍能看到报告 | 退回模板渲染 |
| 校验拦截某句 | 少一句话 + 证据不足说明 | 局部降级，不是整段失败 |
| 工具调用失败 | "这次没能取到该段数据" | 已有报告不受影响 |

原则：**局部失败不升级为整体失败**，任何情况下都不能编造一个概率或一句没有证据的结论。

---

## 3. 数据契约

四个核心对象。契约定错，后面全返工。

### 3.1 Media

```json
{
  "media_id": "m_01H8Z...",
  "sha256": "9f86d081884c7d65...",
  "kind": "image | video",
  "source": "upload | url",
  "storage_uri": "data/media/9f/9f86d081....jpg",
  "mime": "image/jpeg",
  "size_bytes": 1843200,
  "duration": null,
  "fps": null,
  "resolution": [1080, 1350],
  "probe": { "make": "Canon", "software": "Photoshop 25.0" },
  "status": "ready",
  "created_at": "2026-12-11T10:00:00+08:00"
}
```

规则：

- **数据库只存媒体元数据，不存文件本体。** 文件落在本地磁盘或对象存储，`storage_uri` 是服务端内部指针，不直接暴露给浏览器。
- 用户上传后即使删除本地原图，服务端副本仍在；读取通过 `GET /media/{media_id}/content` 或短期签名 URL。
- `sha256` 是媒体唯一身份，用于去重、缓存、复现；同一文件重复上传复用 `media_id`。
- GPS 等敏感 EXIF 在登记时剥离，但保留 `make / software / 拍摄时间` 作为证据。
- 原始文件默认保留 7 天（可配置），报告中的缩略图与热力图长期保留。

### 3.2 Evidence

**Evidence 不是“算法解释”，而是“算法输出经过确定性代码加工后的一条可引用事实”。**

先区分两层：

```text
AlgoOutput（算法 1 原始输出）
  algorithm_id / version / prob / logits / heatmap / latency_ms

EvidenceBuilder（确定性代码）
  → 概率证据、热力图统计、元数据、局限性说明
```

算法 1 不直接产出语义区域、身份或跨模型一致率，因此这些字段不进入本期 schema。

```json
{
  "evidence_id": "ev_001",
  "case_id": "c_01H9A...",
  "media_id": "m_01H8Z...",
  "source": "algo_a@v1.0.0",
  "type": "global_prob",
  "metric": "fake_probability",
  "value": 0.93,
  "value_type": "number",
  "unit": "probability",
  "threshold": 0.80,
  "region": null,
  "window": null,
  "frame_ts": null,
  "artifact_uri": null,
  "text": "算法 1 输出的伪造概率为 0.93，高于阈值 0.80",
  "created_at": "2026-12-11T10:00:12+08:00"
}
```

字段约定：

| 字段 | 说明 | 是否必需 |
|---|---|---|
| `evidence_id` | 证据唯一 ID | 必需 |
| `case_id` | 所属 case，创建 case 时生成 | 必需 |
| `media_id` | 所属媒体 | 必需 |
| `source` | 算法名 + 版本，如 `algo_a@v1.0.0` | 必需 |
| `type` | 展示类型，见下表 | 必需 |
| `metric` | 机器可读指标名 | 必需 |
| `value` | 数值或字符串 | 必需 |
| `value_type` | `number / string / boolean` | 必需 |
| `unit` | `probability / ratio / px / ms / null` | 可选 |
| `threshold` | 判定阈值；没有校准就填 `null` | 可选 |
| `region` | 本期只允许 `whole_face` 或 `null` | 可选 |
| `window` | 视频时间段 `[start, end]` | 可选 |
| `frame_ts` | 视频单帧时间戳 | 可选 |
| `artifact_uri` | 热力图、关键帧路径 | 可选 |
| `text` | 代码模板生成的事实句子 | 必需 |
| `created_at` | 创建时间 | 必需 |

#### 本期可用的 Evidence 类型

| type | metric 示例 | 来源 | 是否需要额外能力 | threshold |
|---|---|---|---|---|
| `global_prob` | `fake_probability` | `softmax(p_y_given_z)` | 无 | 有，来自配置/校准 |
| `heatmap_metric` | `heat_mean`、`heat_max`、`heat_area_ratio` | Grad-CAM 热力图统计 | 需验证 Grad-CAM target layer | 通常 `null`，除非已校准 |
| `metadata` | `resolution`、`mime`、`software`、`duration_ms`、`fps` | Pillow / ffprobe / EXIF | 无 | `null` |
| `model_limitation` | `single_model` | 代码生成 | 无 | `null` |
| `frame_score` | `frame_fake_probability` | 视频逐帧跑同一算法 | 需视频抽帧 | 有 |
| `segment_score` | `segment_fake_probability` | 帧分数滑窗聚合 | 需视频聚合 | 有 |

**本期不产生的 Evidence：**

- 语义区域（`left_eye / perioral / nose` 等）：算法 1 没有关键点/区域分割；
- 身份/敏感人物匹配：不在算法 1 内；
- 跨模型一致率：只有一个模型；
- 人脸质量/人脸数量：`FaceCropper` 只负责裁剪，不产出质量证据；
- 直接把 `p_y_given_f1_fn_list` 当作“区域伪造概率”：它是 leave-one-region-out 预测，语义不匹配。

#### `region` 的处理

- 本期只支持 `whole_face` 或 `null`；
- 若后续接入人脸关键点，再扩展为几何区域或语义区域；
- 没有区域数据时，不要用 LLM 编造“口鼻区域异常”。

#### `threshold` 的处理

- `global_prob` 的阈值来自配置/验证集；
- `heatmap_metric` 没有校准时填 `null`；
- `metadata` 没有判定语义，填 `null`；
- 不允许为了“看起来完整”而随便写阈值。

### 3.3 Report

```json
{
  "case_id": "c_01H9A...",
  "media_id": "m_01H8Z...",
  "status": "ready",
  "algorithms": [
    {
      "id": "algo_a",
      "name": "算法 1",
      "version": "v1.0.0",
      "fake_probability": 0.93,
      "threshold": 0.80,
      "latency_ms": 1260
    }
  ],
  "decision": {
    "mode": "single",
    "prob": 0.93,
    "threshold": 0.80,
    "verdict": "fake",
    "agreement": null,
    "algorithm_ids": ["algo_a"]
  },
  "timeline": [],
  "evidence_ids": ["ev_001", "ev_002", "ev_003"],
  "confidence_note": "单一模型判断，输入假设为已裁剪人脸",
  "limitations": [
    "仅算法 1 参与判断，未做多模型交叉验证",
    "检测结果不构成身份认定或法律结论"
  ],
  "generated_at": "2026-12-11T10:00:20+08:00"
}
```

说明：

- `algorithms` 是数组；本期只有一个元素，后续算法 2 直接追加，不改结构。
- `decision.mode` 本期固定为 `single`；接入算法 2 后变为 `fusion`。
- `decision.agreement` 本期为 `null`；融合模式下表示两个算法的判定一致程度。
- `decision.algorithm_ids` 记录参与决策的算法，保证可追溯。
- `timeline` 图片 case 为空数组；视频 case 由帧分数聚合得到。
- 本期不包含 `risk` / `watchlist` / 身份匹配字段，避免承诺算法做不到的能力。
- `confidence_note` 必须写明“单一模型”和输入假设。
- `limitations` 由代码生成，不允许 LLM 自由发挥。

判定区间（单算法模式建议更保守）：

| 概率 | verdict | 展示文案 |
|---|---|---|
| ≥ 0.80 | `fake` | 高度疑似伪造 |
| 0.30 ~ 0.80 | `inconclusive` | 证据不足，建议人工复核 |
| ≤ 0.30 | `real` | 未发现伪造迹象 |

阈值要通过验证集上的误报/漏报代价来定，不能拍脑袋。后续如果接入第二个模型，再根据一致率收窄 `inconclusive` 区间。

### 3.4 Case 与对话状态

一个 conversation 最多对应一个 case：

```json
{
  "case_id": "c_01H9A...",
  "conversation_id": "conv_123",
  "media_id": "m_01H8Z...",
  "status": "analyzing | ready | failed",
  "preprocess": {
    "face_crop_box": [120, 80, 420, 430],
    "scale": 1.5,
    "output_size": [320, 320]
  },
  "focus_window": null,
  "mentioned_evidence": [],
  "created_at": "2026-12-11T10:00:05+08:00"
}
```

规则：

- `cases.conversation_id` 唯一，保证一个 conversation 最多一个 case；
- `preprocess.face_crop_box` 记录裁剪框，便于把热力图映射回原图；
- 纯聊天 conversation 可以没有 case；
- 一个 conversation 一旦创建 case，再次上传媒体时返回 `409 CASE_ALREADY_EXISTS`，提示新建 conversation；
- 同一份 media 可以被不同 conversation 引用，每次创建独立 case；
- `focus_window` 可空，只有用户明确提到时间段时才设置；
- `mentioned_evidence` 保存最近被引用的证据，便于“这个证据/刚才那句”的指代。

---

## 4. 输入接入

### 4.1 两种入口，先分叉

图片和视频是**两个独立接口**，不是一个接口带 `type` 参数：

```text
                 ┌── POST /media/images      （multipart 文件）
用户输入 ────────┤
                 └── POST /media/video-urls  （JSON 里的 url）
```

原因：两者的校验规则、限流维度、超时时间、错误码、是否异步都不同，塞进一个接口会让参数校验和并发控制互相纠缠。

分叉只发生在"怎么进来、怎么算"这两步；`Media`、`Evidence`、`Report` 和对话逻辑完全共用。

### 4.2 图片上传

```http
POST /media/images
Content-Type: multipart/form-data
```

处理步骤：

1. 限制大小（建议 ≤ 10 MB）、限制格式（jpg / png / webp，v1 不收 heic）；
2. 用 Pillow 真实解码校验，**不信任扩展名**；
3. 重新编码并剥离 EXIF（保留 `make / software / 拍摄时间` 到 `probe`）；
4. 计算 sha256；同一媒体已存在时复用 `media_id`，分析阶段再按缓存命中推理结果；
5. 落盘到 `data/media/{sha256[:2]}/{sha256}.{ext}`；
6. 返回 `media_id`。

人脸裁剪：**由算法服务在推理前统一调用 `algorithm/algorithm1/preprocessing/face_crop.py`**。使用 `face_alignment` 检测关键点，按 1.5 倍扩展人脸框，裁剪为约定的 `output_size`（默认 320×320），再 resize 到模型输入尺寸；多人脸取面积最大的人脸；未检测到人脸返回 `422 FACE_NOT_FOUND`。后端只负责上传原图/媒体，不直接 import `face_alignment`。算法服务返回裁剪框、scale、output_size，后端写入 case 的 `preprocess`，用于把热力图映射回原图。

### 4.3 视频 URL

```http
POST /media/video-urls
{ "url": "https://example.com/clip.mp4" }
```

**必须区分两类链接：**

| 类型 | 例子 | v1 是否支持 |
|---|---|---|
| 直链 | `https://cdn.example.com/a.mp4` | 支持 |
| 平台页 | `https://www.bilibili.com/video/BVxxx`、抖音分享页 | 不支持，返回 422 与明确提示 |

平台页需要解析、防盗链、Cookie、以及平台条款问题，v1 不要碰。后续要做也用独立的 `yt-dlp` 适配层，单独限流与开关。

安全与限制（这部分是工程分）：

```text
协议：只允许 http / https
SSRF：解析 DNS 后拒绝私有网段、回环、链路本地、云元数据地址（如 169.254.169.254）
重定向：最多 3 次，每次跳转后重新校验目标 IP
大小：≤ 200 MB（可配置）
时长：≤ 180 秒（可配置）
下载超时：60 秒；连接超时 10 秒
类型：以 ffprobe 实际探测为准，Content-Type 只做辅助
并发：同一 IP / 同一用户下载任务限流
```

下载任务的异步状态机：

```text
queued → downloading → probing → ready
                             └──→ failed（附 error_code 与可读原因）
```

前端通过 `GET /media/{media_id}` 轮询，或订阅 SSE 的 `ingest` 事件。

### 4.4 输入形态怎么判定（Agent 不参与）

输入形态是"传输与内容事实"，不是"语义意图"，因此由三层确定性判断完成：

| 层级 | 判断依据 | 结论 |
|---|---|---|
| 1. 请求形态 | `multipart/form-data` 带文件 / `application/json` 带 `url` | 这是文件，还是链接 |
| 2. 内容探测 | 文件头魔数 + Pillow / ffprobe 真实解码 | 这是图片，还是视频 |
| 3. 统一输入框（可选） | 正则抽取 URL，抽不到才由 LLM 兜底 | 走分析，还是走普通对话 |

第 2 层的判定优先级固定为：**文件头 > 真实解码 > Content-Type > 扩展名**。后两者只用于早期快速拒绝，不能作为最终依据。

`kind` 一旦确定就写入 `Media`，之后的流水线、工具白名单、报告渲染全部读这个字段，不再二次猜测。

如果以后把两个入口合并成一个聊天框，路由也应规则优先：

```python
def route_input(req):
    if req.files:                       # 有附件：确定是文件
        return ingest_upload(req.files["file"])
    url = extract_url(req.text)         # 有合法 URL：确定是链接
    if url:
        return ingest_url(url)
    return chat(req.text)               # 都没有：普通对话
```

只有"文本里疑似提到链接但抽不出来"这类歧义才需要 LLM，且模型只输出结构化决策（`action` + `url`），`url` 仍需通过 SSRF 校验后才能下载。

**为什么不让 Agent 判断：** 这件事用文件头判定是 100% 确定、微秒级、零成本、可单测；交给模型则是概率性、有延迟、有成本、错了无法在下游补救。把最确定的事情交给最不确定的组件，是架构倒置。

### 4.5 分叉与汇合

| 环节 | 图片 | 视频 | 是否共用 |
|---|---|---|---|
| 入口接口 | `/media/images` | `/media/video-urls` | 不同 |
| 接入校验 | 解码、EXIF、大小 | SSRF、下载、ffprobe、时长 | 不同 |
| 任务类型 | `image_analysis` | `video_analysis` | 不同 |
| 分析流水线 | 单次推理 | 抽帧 → 逐帧推理 → 候选段 → 加密采样 → 聚合 | 不同 |
| 证据类型 | 全局概率 + 热力图统计 + 元数据 | 增加 `segment_score` / `frame_score` | 部分不同 |
| 任务模型 | 统一 case 异步 | 统一 case 异步 | 共用 |
| Media 结构 | 同一张表 | 同一张表 | 共用 |
| Evidence 结构 | 同一个 schema | 同一个 schema | 共用 |
| Report 结构 | 同一个 schema（`timeline` 为空） | 同一个 schema（`timeline` 有值） | 共用 |
| 判定逻辑 | 同一套阈值 | 同一套阈值 | 共用 |
| 解释与校验 | 同一套 | 同一套 | 共用 |
| 对话状态 | `focus_window` 恒为 null | `focus_window` 可空 | 共用 |

**case 层统一异步。** 图片虽然快，也走 `POST /conversations/{id}/cases → 202 → POST /cases/{caseId}/events`，这样前端只需要一套"提交任务 + 听进度"的逻辑。

**一个 conversation 最多一个 case。** `cases.conversation_id` 唯一；同一会话再次上传媒体时返回 `409 CASE_ALREADY_EXISTS`，前端引导新建 conversation。

差异收敛在接入层和分析层；报告层以下完全统一，否则前端、Agent、评测都要维护两套。

### 4.6 边界情况

用户不会按设计输入，因此必须以**探测结果**为准，而不是以调用了哪个接口为准：

| 用户行为 | 探测结果 | 系统处理 |
|---|---|---|
| 上传 jpg / png / webp | image | 正常走图片链路 |
| 用图片接口上传 mp4 | video | `422 WRONG_ENDPOINT`，提示"视频请粘贴直链" |
| 把 mp4 改名成 .jpg 上传 | video | 同上，解码阶段就会失败 |
| 粘贴 `.mp4` 直链 | video | 正常走视频链路 |
| 粘贴 `.jpg` 直链 | image | `422 WRONG_ENDPOINT`，提示"图片请直接上传" |
| 粘贴 B 站 / 抖音页面 | 非直链 | `422 NOT_DIRECT_MEDIA`，提示只支持直链 |
| 粘贴内网地址 | — | `400 URL_FORBIDDEN`，下载前拦截 |

v1 严格按入口：图片只能上传、视频只能贴直链，不匹配就明确报错。这样少一条"图片 URL 下载"的链路，也少一个 SSRF 面。后续如果要支持图片 URL，直接复用视频下载那套校验即可。

---

## 5. 算法接入层

### 5.1 为什么不做成"直接 import 模型"

把权重加载在 FastAPI 主进程里会有三个具体问题：

1. GPU 显存常驻，Web 进程和推理互相拖累；
2. 推理是同步阻塞调用，会卡住事件循环，视频任务直接让接口假死；
3. 模型崩溃会带走整个 API 进程。

推荐拆成独立推理服务 + 队列：

```text
web（FastAPI）  ──投递──▶  任务队列  ──▶  worker（GPU）
                                          └─ 算法 1
```

### 5.2 算法 1 的封装接口

算法 1 不直接散落在业务代码里，统一封装成一个适配器。目的不是"将来好扩展"，而是隔离权重加载、设备管理、图像预处理和异常处理，让证据层只依赖接口的输出：

```python
from typing import Protocol, Literal
import numpy as np

class AlgoOutput:
    algorithm_id: str               # "algo_a"
    name: str                       # "算法 1"
    version: str                    # "v1.0.0"
    prob: float
    logits: list[float]             # 可选，调试/审计用
    heatmap: np.ndarray | None      # H×W，0~1；Grad-CAM 可用时才有
    face_crop: dict | None          # 裁剪框/scale/output_size，用于热力图映射
    latency_ms: float

class AlgoAdapter(Protocol):
    algorithm_id: str
    version: str
    supports_heatmap: bool

    def supports(self, kind: Literal["image", "video_frame"]) -> bool: ...
    def infer(self, frame: np.ndarray, params: dict) -> AlgoOutput: ...
```

约束：

- 适配器只输出算法真正能给出的东西：`prob / logits / heatmap / version / latency`；
- **不输出语义区域、身份、跨模型一致率，也不输出最终 verdict**；
- `version` 必须进证据，报告才可复现；
- 算法只做“看图出分”，不负责写文案、不负责判定阈值；
- 人脸裁剪在算法服务内部完成，不放进后端 `AlgoAdapter`，避免后端引入 torch/face_alignment 依赖。

### 5.3 推理服务契约

```http
POST /infer
{
  "image_b64": "...",
  "params": { "return_heatmap": true }
}
```

```json
{
  "algorithm_id": "algo_a",
  "name": "算法 1",
  "prob": 0.93,
  "logits": [2.31, -2.07],
  "heatmap_png_b64": "...",
  "face_crop": {
    "box": [120, 80, 420, 430],
    "scale": 1.5,
    "output_size": [320, 320]
  },
  "version": "v1.0.0",
  "latency_ms": 1260
}
```

要求：

- `GET /health` 返回模型版本与显存状态；
- 结果缓存 key = `sha256(media) + algorithm_id + version + params`，重跑直接命中；
- 连续失败触发熔断，避免把 GPU 队列打爆；
- 推理超时时间按视频场景单独配置；
- `heatmap_png_b64` 可为空；没有热力图时，证据层不生成 `heatmap_metric`。

### 5.4 决策层：单算法模式与未来融合

算法层只负责“出分”，**判定统一由 `DecisionPolicy` 负责**。

```python
class DecisionPolicy(Protocol):
    def decide(
        self,
        results: list[AlgoOutput],
        config: DecisionConfig,
    ) -> Decision: ...

class SingleAlgorithmPolicy:
    """本期唯一实现：单算法阈值判定。"""

class FusionPolicy:
    """后续算法 2 接入后实现：多算法联合判定。"""
```

本期：

```text
results = [algo_a]
policy = SingleAlgorithmPolicy()
decision.mode = "single"
decision.algorithm_ids = ["algo_a"]
decision.prob = algo_a.prob
decision.threshold = config.fake_threshold
decision.verdict = fake / inconclusive / real
decision.agreement = null
```

未来接入算法 2 后：

```text
results = [algo_a, algo_b]
policy = FusionPolicy()
decision.mode = "fusion"
decision.algorithm_ids = ["algo_a", "algo_b"]
decision.agreement = 两个算法判定一致程度
```

`FusionPolicy` 到时再实现，建议规则：

- 两个算法都判 fake → `fake`；
- 两个算法都判 real → `real`；
- 一个 fake、一个 real → `inconclusive`；
- 两个都在灰区 → `inconclusive`；
- 可以按验证集表现给两个算法加权，但权重必须落库、可追溯。

**本期明确只实现 `SingleAlgorithmPolicy`。** 报告里不得出现“多模型投票”“交叉验证”等措辞；`confidence_note` 必须写“单一模型判断”。

---

## 6. 分析流水线

### 6.1 按 kind 分发

`Media.kind` 决定走哪条流水线，用注册表分发，而不是在业务代码里堆 if：

```python
PIPELINES = {
    "image": ImagePipeline(),
    "video": VideoPipeline(),
}

def run_case(case):
    pipeline = PIPELINES[case.media.kind]
    results = pipeline.infer(case.media)          # list[AlgoOutput]，本期长度为 1
    evidences = build_evidences(case, results)
    decision = decision_policy.decide(results, config)
    return build_report(case, results, evidences, decision)
```

新增输入形态时只加一个 `Pipeline` 实现；接入算法 2 时只替换 `decision_policy`，报告和证据结构不变。

### 6.2 视频流水线

算法 1 是图片级模型，视频结论必须靠"抽帧 + 滑窗 + 聚合"算出来，并且**如实说明聚合方式**。

| 阶段 | 做什么 | 产物 |
|---|---|---|
| 元数据 | ffprobe 读时长、帧率、编码、旋转 | Media |
| 抽帧 | 2~5 fps 采样，短边缩到 256；总帧数设上限（如 600 帧） | 帧序列 + 时间戳映射 |
| 采样推理 | 用同一个算法 1 跑采样帧 | 粗略分数曲线 |
| 候选段 | 分数 > 阈值的连续区间，前后各扩 1~2 秒 | `[15.0, 20.0]` |
| 加密采样 | 候选段提高采样率，仍用同一个算法 1 | 帧级分数 + 关键帧 |
| 聚合 | 1.5 秒窗口 90 分位 + 中值滤波去抖 | `timeline` |
| 证据化 | 每段生成 1~2 条 `segment_score`，关键帧生成 `frame_score` | Evidence |

关键约定：

- 这里的“采样/加密采样”只是**同一个算法 1 在不同采样率下的两次推理**，不是两个模型；
- 报告中必须写明“分数来自 1.5 秒窗口的 90 分位聚合”，不能暗示逐帧真值；
- `top_frames` 只保留每段分数最高的 2~3 帧，避免产物膨胀；
- 抽帧总量必须封顶，否则长视频会把 GPU 打满；
- 视频总时长超限时，直接返回可读错误，而不是静默截断。

---

## 7. 证据层与解释生成

### 7.1 两段式生成

**第一段：模型只输出结构化"解释计划"，不写散文。**

```json
[
  { "claim": "全局伪造概率为 0.93，高于阈值 0.80", "evidence_ids": ["ev_001"], "confidence": 0.82 },
  { "claim": "热力图在整张人脸上的平均值为 0.41", "evidence_ids": ["ev_002"], "confidence": 0.74 }
]
```

**第二段：把通过校验的 claim 渲染成中文。**

- P1 阶段用固定模板渲染（不接 LLM）；
- P2 阶段用 LLM 润色，但**不允许新增 claim**，只允许改写措辞。

### 7.2 校验器（纯代码，不花钱）

逐条检查：

1. `evidence_id` 是否存在于当前 case 的证据集；
2. 引用的数值与证据是否一致（允许 ±0.01 容差）；
3. `region` 只能是 `null` 或 `whole_face`；本期没有语义区域；
4. 是否出现身份断言（"这就是某某人"）；
5. 是否出现绝对化措辞（"100%"、"确定伪造"、"必然"）；
6. 是否出现医学、法律、名誉类越界结论。

任一条不过：删除该句，并在报告 `limitations` 中追加"部分结论因证据不足未采纳"。

**这套机制让"幻觉率"可以做到 0，因为越界的句子进不了输出。**

### 7.3 置信与措辞

| 情况 | 措辞 |
|---|---|
| prob ≥ 0.80 且证据 ≥ 3 条 | "高度疑似伪造，主要依据如下" |
| 0.30 ~ 0.80 | "证据不足，暂无法判定，建议人工复核" |
| ≤ 0.30 | "未发现明显伪造迹象" |
| 输入不是裁剪人脸 | "当前版本只支持已裁剪的人脸图，请先裁剪或上传人脸区域" |
| 算法超时/失败 | "分析服务暂不可用，请稍后重试"（不输出任何结论） |

所有结论都要带一句"单一模型判断"的限定，不要制造"多模型交叉验证"的印象。

---

## 8. Agent 编排

Agent 的输入是 `case_id` 和证据集，不是原始文件或链接。它不负责判断"用户传了什么"，只负责判断"现有证据够不够回答、不够该取什么"。

### 8.1 三类意图路由标准

固定只有三类意图：

```text
daily_chat          日常对话 / 知识问答
new_detection       新的图片或视频检测
followup_detection  基于当前 case 的追问
```

路由必须**规则优先**，LLM 只处理规则无法判定的语义歧义。

#### 输入事实

| 事实 | 来源 | 说明 |
|---|---|---|
| `has_image_upload` | 请求是否带图片文件 | 确定性的 |
| `has_video_url` | 请求是否带合法视频直链 | 确定性的 |
| `case_exists` | 当前 conversation 是否已有 case | 一对一，查库即可 |
| `refers_to_case` | 文本规则 | 时间词、证据词、指代词 |
| `asks_detection` | 文本规则 | 检测/鉴定/真假/伪造等 |

#### 路由优先级

| 优先级 | 条件 | 结果 | 动作 |
|---|---|---|---|
| R0 | `has_image_upload` 或 `has_video_url` | `new_detection` | 有 case → 409；无 case → 创建 case |
| R1 | `case_exists` 且 `refers_to_case` | `followup_detection` | 读取当前 case 证据 |
| R2 | `case_exists` 且 `asks_detection` | `followup_detection` | 视为对当前 case 的再次提问 |
| R3 | 无 case 且 `asks_detection` | `new_detection`（缺媒体） | 不调模型，提示上传图片或视频直链 |
| R4 | 其他 | `daily_chat` | 普通 DeepSeek 对话 |

补充规则：

- case 已存在时，**同一 conversation 不再接受新媒体**；需要检测新内容必须新建 conversation。
- case 已存在、但用户只说“再检测一次”且没有上传新媒体时，按 `followup_detection` 处理：解释已有结果，不重复跑算法。
- 纯知识问题即使发生在 case conversation 中，也归为 `daily_chat`，不污染 case 证据。

#### `refers_to_case` 规则

满足任意一条即为“指向当前 case”：

- 时间词：
  - `第 15 秒`、`15-20 秒`、`00:15`、`1分20秒`
- 证据词：
  - `证据`、`热力图`、`置信度`、`概率`、`判定`、`结论`
- 指代词：
  - `这个`、`这张图`、`这个视频`、`刚才`、`上面`、`它`
- 追问词：
  - `为什么`、`凭什么`、`哪一段`、`哪一帧`

示例：

| 用户输入 | 判定 |
|---|---|
| 为什么第 15–20 秒被判为高危？ | `followup_detection` |
| 这个结论可信吗？ | `followup_detection` |
| 什么是 Deepfake？ | `daily_chat` |
| 帮我检测这张图 | `new_detection`（缺媒体时提示上传） |
| 今天天气怎么样？ | `daily_chat` |

#### `asks_detection` 规则

命中以下关键词之一：

```text
检测 / 鉴定 / 鉴伪 / 真假 / 是不是 AI / 伪造 / 换脸 / 帮我看看 / 看一下
```

注意：关键词只用于路由，不用于判断媒体类型；媒体类型仍由上传接口/文件头/ffprobe 决定。

#### LLM 兜底

只有下面这种情况才调用 LLM 做意图分类：

- 已有 case；
- 文本没有命中 `refers_to_case` 和 `asks_detection`；
- 但语义上可能在问当前检测（例如“那它到底算不算真的？”）。

LLM 只输出结构化 JSON：

```json
{
  "intent": "followup_detection | daily_chat",
  "confidence": 0.86,
  "focus_window": null,
  "evidence_ids": [],
  "reason": "用户用‘它’指代当前检测结果"
}
```

服务端校验：

- 没有 case 时，`followup_detection` 一律降级为 `daily_chat` 或澄清；
- 有 case 时，`new_detection` 必须来自真实媒体上传，不能由 LLM 编造；
- `focus_window` 必须能在当前 case 的 timeline 或用户原文中找到依据；
- LLM 分类失败时，默认 `daily_chat`，不触发检测。

#### 一对一 case 带来的简化

因为一个 conversation 最多一个 case：

- 追问不需要判断“用户在问哪次检测”；
- `case_exists` 即 `active_case`；
- 新上传媒体直接返回 `409 CASE_ALREADY_EXISTS`，前端引导新建 conversation。

### 8.2 工具清单

| 工具 | 状态 | 作用 | 触发场景 |
|---|---|---|---|
| `probe_media` | P1 | 返回时长、分辨率、编码、EXIF | 接入后摸底 |
| `detect_image` | P1 | 单图跑算法 1 | 图片鉴定 |
| `get_evidence` | P1 | 按 ID 取证据详情 | 解释前取料 |
| `scan_video` | P3 | 返回时间线分数 | 视频首次分析 |
| `analyze_segment` | P3 | 对 `[start,end]` 加密采样并新增证据 | "为什么是 15–20 秒" |
| `compare_segments` | P3 | 两段证据差异统计 | "和第 5 秒比呢" |

所有工具必须满足：

- 只读、幂等（同参数重复调用结果一致）；
- 返回结构化 JSON，不返回自然语言；
- 单次调用有超时，失败返回可读错误，不抛异常给模型；
- 按 `Media.kind` 过滤：图片 case 看不到 `scan_video`，视频 case 才有；
- 工具不返回语义区域，只返回 `whole_face` 级别的热力图统计。

### 8.3 编排循环

```text
最多 4 轮工具调用
  1. 判断能否用现有证据回答
  2. 不能 → 选择工具（一次最多 2 个）→ 执行 → 证据入集
  3. 重新判断，直到能回答或用完轮次
  4. 生成解释计划 → 校验 → 渲染
```

### 8.4 System Prompt 三条铁律

```text
1. 只能陈述证据集中出现过的数值、区域和时间段，不得引入常识推测。
2. 每个结论必须附带 evidence_id；没有证据就直说"当前证据无法判断"。
3. 不得断言人物身份，不得使用"100%""确定""必然"等绝对化措辞。
```

### 8.5 多轮对话

只维护三个关键字段：

```json
{ "case_id": "c_...", "focus_window": [15, 20], "mentioned_evidence": ["ev_007"] }
```

`focus_window` 可空，只有用户明确提到时间段时才设置。

典型追问：

| 用户 | 系统动作 |
|---|---|
| 为什么是 15–20 秒？ | 取该段 `segment_score` 证据 → 解释 |
| 第 21 秒呢？ | `analyze_segment(21, 26)` → 新证据 → 回答 |
| 和第 5 秒比呢？ | `compare_segments([15,20],[4,6])` |
| 能确定是假脸吗？ | 引用 `decision.verdict` 与 `confidence_note`，拒绝绝对化 |

---

## 9. 风险与合规

**当前状态：占位，不实现。**

人脸鉴伪涉及生物特征与名誉风险，必须提前划定边界：

| 项目 | 约定 |
|---|---|
| 身份/敏感人物匹配 | **本期不实现**；算法 1 不提供身份能力，报告不出现身份结论 |
| 策略判断 | 由代码策略层决定是否加风险提示，LLM 只负责措辞 |
| 审计 | 每次检测记录：时间、case_id、模型版本、阈值 |
| 数据留存 | 原始媒体默认 7 天；对外接口不返回人脸 embedding |
| 报告水印 | 导出文件带"仅供技术分析，不作为司法证据"声明 |

---

## 10. API 设计

### 10.1 接口清单

> 以 `Agent.md` 为最高优先级：前缀 `/api/v1`，成功 `{data, meta?}`，失败 `{error}`，SSE 固定 `message / done / error`。

| 方法 | 路径 | 说明 | 阶段 |
|---|---|---|---|
| POST | `/conversations` | 新建 conversation（复用现有接口） | P1 |
| GET | `/conversations` | 会话列表（复用现有接口） | P1 |
| GET | `/conversations/{conversationId}/messages` | 历史消息（复用现有接口） | P1 |
| POST | `/media/images` | 上传图片，201 + `Location` | P1 |
| POST | `/media/video-urls` | 提交视频直链，202 + `Location` | P3 |
| GET | `/media/{mediaId}` | 查接入状态与元数据 | P1 |
| GET | `/media/{mediaId}/content` | 读取媒体或返回短期签名 URL | P1 |
| POST | `/conversations/{conversationId}/cases` | 创建唯一 case，202 + `caseId` + `Location` | P1 |
| GET | `/cases/{caseId}` | 取 case、证据 ID 与 Report | P1 |
| POST | `/cases/{caseId}/events` | SSE：进度、证据、完成 | P1 |
| POST | `/conversations/{conversationId}/messages` | 普通聊天 / case 追问，SSE | P1 |
| GET | `/evidence/{evidenceId}` | 证据详情与图像 | P1 |
| POST | `/cases/{caseId}/export` | 导出报告 | P4 |
| POST | `/evaluations` | 触发评测任务 | P4 |

规则：

- `POST /conversations/{conversationId}/cases` 校验该 conversation 是否已有 case；已有则返回 `409 CASE_ALREADY_EXISTS`。
- 创建 case 返回 `202`，`Location: /api/v1/cases/{caseId}`；case 本身已落库，分析异步执行。
- `POST /conversations/{conversationId}/messages` 复用现有聊天接口；无 case 时行为不变，有 case 时内部走 8.1 的意图路由。
- 媒体上传与 case 创建分离：先拿到 `mediaId`，再在目标 conversation 下创建 case。
- 一个 conversation 只有一个 case，但 messages 可以很多。
- 所有成功响应使用 `DataResponse` / `PagedResponse`；所有错误使用 `AppError` + 已登记错误码。
- `/media/{mediaId}/content` 是二进制/重定向端点，不使用 JSON 信封；其余接口遵守统一信封。

### 10.2 SSE 事件类型

按 `Agent.md`，事件名只能是 `message / done / error`。进度和证据通过 `message` 事件的 `type` 字段区分：

```text
event: message
data: {"type":"progress","stage":"downloading","percent":42}

event: message
data: {"type":"progress","stage":"sampling","percent":60}

event: message
data: {"type":"evidence_added","evidenceId":"ev_007","evidenceType":"segment_score"}

event: message
data: {"type":"tool_call","tool":"analyze_segment","args":{"start":15,"end":20}}

event: message
data: {"type":"tool_result","tool":"analyze_segment","ok":true,"evidenceIds":["ev_012"]}

event: message
data: {"type":"token","text":"这段"}

event: done
data: {"caseId":"c_...","status":"ready","verdict":"fake"}

event: error
data: {"error":{"code":"FACE_NOT_FOUND","message":"未检测到清晰人脸"}}
```

要求：

- `done` 必须是最后一条事件，带终态与 `verdict`。
- 断线重连时，客户端传 `afterSeq` 或复用 `Last-Event-ID`，服务端补发缺失事件。
- 预览/进度事件不得伪造技能结论，只描述流水线状态。

---

## 11. 存储与部署

### 11.1 选型

| 数据 | P1 | P2+ |
|---|---|---|
| 媒体文件本体 | 本地磁盘 `data/media/` | 对象存储（MinIO / S3） |
| 媒体元数据 / Evidence / Report | SQLite | PostgreSQL（JSONB 存 report） |
| 任务队列 | 进程内 asyncio 队列 | Redis Stream |
| 会话状态 | 内存 | Redis |
| 热力图等产物 | 本地 `data/artifacts/` | 对象存储 |

说明：数据库存 `storage_uri`、`sha256` 和元数据，不存图片/视频二进制。用户本地删除原图不影响服务端副本。

**不要把证据存进向量库。** 证据需要精确查询、不可变、可回放，Chroma 不适合。

### 11.2 建议目录结构

```text
app/
  api/          路由与依赖注入
  core/         配置、日志、鉴权
  media/        接入、探测、存储、SSRF 校验
  algo/         算法适配器、推理客户端、决策策略
  analysis/     图片/视频分析流水线、聚合
  evidence/     证据构建与存储
  agent/        编排器、工具、提示词、校验器
  report/       报告 schema 与渲染
  jobs/         队列与 worker
  eval/         数据集与评测脚本
```

统一人脸裁剪位于 `algorithm/algorithm1/preprocessing/face_crop.py`，由算法服务在 `/infer` 内部调用；后端只通过 `AlgoAdapter` 发请求，不复制第二套裁剪逻辑。

### 11.3 关键配置

```dotenv
MAX_IMAGE_BYTES=10485760
MAX_VIDEO_BYTES=209715200
MAX_VIDEO_DURATION_S=180
VIDEO_SAMPLE_FPS=3
VIDEO_MAX_FRAMES=600
URL_DOWNLOAD_TIMEOUT_S=60
URL_MAX_REDIRECTS=3
ALGO_A_ENDPOINT=http://localhost:9001
ALGO_A_VERSION=v1.0.0
ALGO_A_TIMEOUT_S=30
FAKE_THRESHOLD=0.80
REAL_THRESHOLD=0.30
MEDIA_RETENTION_DAYS=7
DATA_DIR=data
MEDIA_DIR=data/media
ARTIFACT_DIR=data/artifacts
CASE_QUEUE_MAX_SIZE=100
```

### 11.4 整体代码架构（新增模块，不破坏现有结构）

#### 设计原则

1. **只做加法，不改现有契约。** 现有注册/登录、会话、消息、DeepSeek 聊天、管理端全部保持可用。
2. **新增功能放独立模块。** 不把 media / case / evidence / agent 塞进现有 auth 或 chat 文件。
3. **遵循 `Agent.md`。** 新接口统一 `/api/v1`，成功 `{data, meta?}`，失败 `{error}`，SSE 固定 `message/done/error`。
4. **算法与业务分离。** 算法 1 独立成推理服务；FastAPI 只通过 `AlgoAdapter` 调用。
5. **决策与算法分离。** 本期 `SingleAlgorithmPolicy`，后续算法 2 只新增 `FusionPolicy`。
6. **一个 conversation 最多一个 case。** `cases.conversation_id` 唯一约束保证。
7. **旧前端聊天不动。** 现有 `features/user/chat/**` 保持；新增 case 页面与组件，按需复用现有消息组件。

#### 运行时结构

```text
浏览器
  ├─ /user/chat            → 现有聊天（保持）
  ├─ /user/detect          → 新增：上传/粘贴视频
  └─ /user/cases/{caseId}  → 新增：报告 + 证据 + 追问

Next.js /api 代理
  ▼
FastAPI
  ├─ 现有：users / sessions / conversations / messages / chat_runs
  ├─ 新增：media / cases / evidence
  ├─ 新增：intent_router / case orchestrator
  └─ 新增：jobs（P1 进程内队列）
       ▼
   AnalysisPipeline
       ├─ AlgoAdapter → 算法服务（/infer）
       │     └─ FaceCropper → 224 预处理 → 模型推理
       ├─ EvidenceBuilder
       ├─ DecisionPolicy（single）
       └─ ReportBuilder
       ▼
   PostgreSQL（media / cases / evidence / case_events / reports）
   本地磁盘 data/media、data/artifacts
```

#### 后端分层

```text
api/routes      只做鉴权、参数、响应信封、SSE
  ↓
services        业务编排：media / case / analysis / evidence / report / agent
  ↓
repositories    数据访问契约 + PostgreSQL 实现
  ↓
db              SQLModel 表与 Alembic 迁移
```

新增模块不得让路由直接访问数据库：

- `api/routes/media.py` → `MediaService`
- `api/routes/cases.py` → `CaseService` / `CaseEventBroker`
- `api/routes/evidence.py` → `EvidenceService`
- `analysis/*` → `AlgoAdapter` / `EvidenceBuilder`
- `agent/*` → 现有 `DeepSeekClient` + 工具白名单

#### 现有文件允许的最小修改

| 文件 | 修改 | 原则 |
|---|---|---|
| `backend/app/api/router.py` | include 新增 media/cases/evidence 路由 | 只追加 |
| `backend/app/db/models.py` | 追加 media/cases/evidence/case_events 表 | 不改旧表 |
| `backend/app/core/config.py` | 追加 media/algo/queue 配置 | 只加字段 |
| `backend/app/core/errors.py` | 追加新错误码 | 先登记 Agent.md |
| `backend/app/deps/providers.py` | 追加新仓储/服务依赖 | 只追加 |
| `backend/app/api/routes/messages.py` | conversation 有 case 时走 case-aware 分支；无 case 时保持原逻辑 | 行为向后兼容 |
| `backend/app/main.py` | lifespan 启动 P1 进程内 worker/broker | 不影响现有启动 |
| `backend/requirements.txt` | 追加 `httpx`、`Pillow`、`python-multipart` | 只追加 |
| `Agent.md` | 登记新错误码与新接口 | 遵循最高规范 |
| `frontend/src/features/user/chat/user-shell.tsx` | 增加「新建检测」入口 | 只加链接 |
| `frontend/src/app/user/chat/**` | 不修改 | 保持现有聊天 |

**禁止修改：**

- `app/api/routes/users.py`、`sessions.py`、`conversations.py` 的现有路径与响应结构；
- 现有 `messages.py` 在无 case conversation 下的行为；
- `frontend/src/features/user/chat/chat-view.tsx` 的现有 props 与消息状态机；
- `algorithm/algorithm1/models/**` 的模型结构；
- 现有管理端 `app/admin/**` 与 `features/admin/**`。

### 11.5 新增文件清单与职责

#### 后端新增文件

| 文件 | 职责 | 主要依赖 |
|---|---|---|
| `app/api/routes/media.py` | `POST /media/images`、`POST /media/video-urls`、`GET /media/{id}`、`GET /media/{id}/content` | `MediaService`、`get_current_user` |
| `app/api/routes/cases.py` | `POST /conversations/{id}/cases`、`GET /cases/{id}`、`POST /cases/{id}/events` | `CaseService`、`CaseEventBroker` |
| `app/api/routes/evidence.py` | `GET /evidence/{id}`，返回证据与 artifact | `EvidenceService` |
| `app/schemas/media.py` | 上传/视频 URL/媒体详情请求响应 | `schemas.common` |
| `app/schemas/case.py` | Case、Report、Decision、SSE 事件 payload | `schemas.common` |
| `app/schemas/evidence.py` | Evidence 响应与 artifact 字段 | `schemas.common` |
| `app/repositories/media.py` | Media 仓储契约 | 无 |
| `app/repositories/cases.py` | Case 仓储契约，按 user_id 查询 | 无 |
| `app/repositories/evidence.py` | Evidence / CaseEvent 仓储契约 | 无 |
| `app/repositories/postgres/media.py` | Media 表读写 | SQLModel |
| `app/repositories/postgres/cases.py` | Case 表读写、`conversation_id` 唯一校验 | SQLModel |
| `app/repositories/postgres/evidence.py` | Evidence / CaseEvent 读写与重放 | SQLModel |
| `app/services/media_service.py` | 图片解码、EXIF 剥离、sha256、存储、ffprobe | Pillow、`core/storage.py` |
| `app/services/case_service.py` | 创建/读取 case、1:1 校验、状态机、归属校验 | `CaseRepository` |
| `app/services/analysis_service.py` | 编排 Pipeline → Evidence → Decision → Report | `analysis/*`、`algo/*` |
| `app/services/evidence_service.py` | 从 `AlgoOutput` 生成 global_prob/metadata/heatmap/limitation 证据 | `AlgoOutput` |
| `app/services/report_service.py` | 调 `DecisionPolicy`、组装 Report、模板渲染 | `DecisionPolicy`、`EvidenceService` |
| `app/services/case_event_broker.py` | P1 内存 pub/sub；按 case 推送/补发事件 | `CaseEventRepository` |
| `app/services/case_chat_service.py` | 有 case 的追问分支：调 intent router / 工具 / DeepSeek | 现有 `ChatService`、`DeepSeekClient` |
| `app/analysis/base.py` | `Pipeline` 协议 | `AlgoAdapter` |
| `app/analysis/image_pipeline.py` | 图片：调用 AlgoAdapter（算法服务内部裁剪）→ 证据 | `AlgoAdapter` |
| `app/analysis/video_pipeline.py` | 视频：抽帧 → AlgoAdapter（内部裁剪）→ 聚合 | `Aggregator` |
| `app/analysis/aggregator.py` | 1.5s 窗口 90 分位、中值滤波、top frames | 无 |
| `app/algo/base.py` | `AlgoOutput` / `AlgoAdapter` 协议 | 无 |
| `app/algo/client.py` | 调算法服务 `/infer`、超时、熔断、缓存 key | `httpx` |
| `app/algo/algorithm1.py` | 算法 1 适配器，读取 endpoint/version | `AlgoClient` |
| `app/algo/registry.py` | 算法注册表，本期只注册 algo_a | 无 |
| `app/algo/decision/base.py` | `DecisionPolicy` 协议 | 无 |
| `app/algo/decision/single.py` | 单算法阈值判定 | 配置 |
| `app/algo/decision/fusion.py` | P5 占位：算法 2 融合策略 | 暂不实现 |
| `app/agent/intent_router.py` | 三类意图路由（daily_chat/new_detection/followup_detection） | 规则 + LLM 兜底 |
| `app/agent/orchestrator.py` | 证据不足时调工具、生成解释计划、校验、渲染 | 工具、校验器 |
| `app/agent/tools/base.py` | 工具协议：超时、幂等、结构化返回 | 无 |
| `app/agent/tools/registry.py` | 工具白名单与按 `Media.kind` 过滤 | 无 |
| `app/agent/tools/detect_image.py` | 对单张图片跑算法 1（主要给内部编排用） | `AnalysisService` |
| `app/agent/tools/probe_media.py` | 读取媒体元数据 | `MediaService` |
| `app/agent/tools/get_evidence.py` | 按 ID 取证据 | `EvidenceService` |
| `app/agent/tools/scan_video.py` | 视频首次分析，返回时间线 | `VideoPipeline` |
| `app/agent/tools/analyze_segment.py` | 对时间段加密采样并新增证据 | `VideoPipeline` |
| `app/agent/tools/compare_segments.py` | 两段证据差异统计 | `EvidenceService` |
| `app/agent/validator.py` | 引用存在性、数值一致、越界措辞校验 | 无 |
| `app/agent/templates.py` | 报告与解释的固定模板 | 无 |
| `app/jobs/queue.py` | P1 进程内 `asyncio.Queue`；后续可换 Redis Stream | 无 |
| `app/jobs/worker.py` | 消费 case 分析任务，更新状态与事件 | `AnalysisService` |
| `app/core/storage.py` | 本地磁盘/对象存储抽象，生成内部 URI | 无 |
| `app/core/media_probe.py` | Pillow / ffprobe 探测与安全校验 | Pillow、ffprobe |
| `app/analysis/__init__.py`、`app/algo/__init__.py`、`app/algo/decision/__init__.py`、`app/agent/__init__.py`、`app/agent/tools/__init__.py`、`app/jobs/__init__.py` | 新包初始化 | 无 |
| `alembic/versions/20261212_create_case_tables.py` | 新增 media/cases/evidence/case_events 表 | Alembic |

#### 后端追加的表

| 表 | 主要字段 | 说明 |
|---|---|---|
| `media_assets` | id, user_id, sha256, kind, source, storage_uri, mime, size, probe, status | 文件本体不入库 |
| `cases` | id, conversation_id UNIQUE, user_id, media_id, status, preprocess, focus_window | 一个 conversation 一个 case |
| `evidences` | id, case_id, media_id, type, metric, value_num/value_text, threshold, region, window, artifact_uri, text | 只存可测事实 |
| `case_events` | id, case_id, seq, event_type, payload | SSE 补发 |
| `case_reports` | case_id, status, algorithms_json, decision_json, report_json | 报告快照 |

#### 新增错误码（先登记 `Agent.md`，再写入 `core/errors.py`）

| code | HTTP | 场景 |
|---|---|---|
| `MEDIA_TOO_LARGE` | 413 | 图片/视频超过大小限制 |
| `MEDIA_TYPE_UNSUPPORTED` | 422 | MIME/文件头不支持 |
| `VIDEO_TOO_LONG` | 422 | 视频超过时长限制 |
| `URL_FORBIDDEN` | 400 | SSRF / 协议 / 内网地址被拒 |
| `FACE_NOT_FOUND` | 422 | `FaceCropper` 未检测到人脸 |
| `CASE_ALREADY_EXISTS` | 409 | conversation 已有 case |
| `CASE_NOT_READY` | 409 | 报告尚未完成 |
| `ALGORITHM_UNAVAILABLE` | 503 | 算法服务不可用 |
| `ALGORITHM_TIMEOUT` | 504 | 算法推理超时 |

#### 前端新增文件

| 文件 | 职责 |
|---|---|
| `src/app/user/detect/page.tsx` | 新建检测入口：上传图片 / 粘贴视频直链 |
| `src/app/user/cases/[caseId]/page.tsx` | Case 报告、证据、追问页面 |
| `src/features/user/media/detect-view.tsx` | 检测入口页面组装 |
| `src/features/user/media/components/media-uploader.tsx` | 图片上传、进度、失败重试 |
| `src/features/user/media/components/video-url-form.tsx` | 视频直链输入与格式提示 |
| `src/features/user/media/components/media-preview.tsx` | 图片/视频预览 |
| `src/features/user/media/hooks/use-media-upload.ts` | 上传状态机 |
| `src/features/user/case/case-view.tsx` | 报告页组装 |
| `src/features/user/case/case-header.tsx` | 状态、模型版本、新建检测 |
| `src/features/user/case/analysis-progress.tsx` | 采样/裁剪/推理/证据进度 |
| `src/features/user/case/case-chat-panel.tsx` | 复用现有 MessageList/Composer 的追问面板 |
| `src/features/user/case/hooks/use-case.ts` | 读取 case/report |
| `src/features/user/case/hooks/use-case-events.ts` | POST SSE 订阅进度与证据 |
| `src/features/user/report/report-view.tsx` | 概率、判定、算法、局限性 |
| `src/features/user/report/verdict-badge.tsx` | fake/real/inconclusive |
| `src/features/user/report/probability-gauge.tsx` | 概率展示 |
| `src/features/user/report/limitations.tsx` | 局限性/免责声明 |
| `src/features/user/report/timeline.tsx` | 视频时间线 |
| `src/features/user/report/segment-card.tsx` | 可疑片段与关键帧 |
| `src/features/user/evidence/evidence-panel.tsx` | 证据面板 |
| `src/features/user/evidence/evidence-list.tsx` | 证据列表 |
| `src/features/user/evidence/evidence-detail.tsx` | 证据详情 |
| `src/features/user/evidence/heatmap-viewer.tsx` | 热力图叠加/切换 |
| `src/features/user/chat/case-context-banner.tsx` | 在 case 追问时显示当前 case 上下文 |
| `src/api/user/media.ts` | 上传、视频 URL、媒体详情 |
| `src/api/user/cases.ts` | 创建/读取 case、报告 |
| `src/api/user/evidence.ts` | 证据详情 |
| `src/api/user/case-events.ts` | POST SSE 订阅，复用现有 `sse-parser.ts` |
| `src/types/user/media.ts` | Media 类型 |
| `src/types/user/case.ts` | Case / Report / Decision / SSE 事件类型 |
| `src/types/user/evidence.ts` | Evidence 类型 |
| `src/types/user/report.ts` | 报告展示类型 |
| `src/stores/case-store.ts` | `Map<caseId, CaseDetail>` + `Map<evidenceId, Evidence>`，选择器输出数组 |

#### 前端修改

| 文件 | 修改 |
|---|---|
| `src/features/user/chat/user-shell.tsx` | 增加「新建检测」入口，链接 `/user/detect` |

#### 算法服务新增文件

| 文件 | 职责 |
|---|---|
| `algorithm/algorithm1/service/main.py` | FastAPI：`GET /health`、`POST /infer` |
| `algorithm/algorithm1/service/__init__.py` | 算法服务包初始化 |
| `algorithm/algorithm1/service/adapter.py` | 加载权重、调用预处理、执行模型、返回 `AlgoOutput` |
| `algorithm/algorithm1/service/model_loader.py` | 权重路径、`strict=True` 加载、模型版本 |
| `algorithm/algorithm1/service/preprocessing.py` | 224 resize、ImageNet 归一化、BGR/RGB 转换 |
| `algorithm/algorithm1/service/schemas.py` | `/infer` 请求/响应 |
| `algorithm/algorithm1/service/settings.py` | 权重路径、device、版本 |
| `algorithm/algorithm1/service/requirements.txt` | torch、torchvision、opencv、face-alignment 等 |
| `algorithm/algorithm1/service/Dockerfile` | 独立算法服务镜像 |
| `algorithm/algorithm1/tests/test_infer_contract.py` | 固定样本的推理契约测试 |
| `algorithm/algorithm1/preprocessing/face_crop.py` | 已存在，统一裁剪入口 |
| `algorithm/algorithm1/weights/` | 已存在，权重目录 |

#### 基础设施与测试

| 文件 | 修改/新增 | 说明 |
|---|---|---|
| `docker-compose.yml` | 修改 | 增加 `algorithm` 服务（GPU profile），P3 增加 worker |
| `backend/requirements.txt` | 修改 | 增加 httpx、Pillow、python-multipart |
| `deploy/nginx.conf` | 保持不变 | 已关闭 `/api/` 缓冲，SSE 可复用 |
| `backend/tests/test_media_api.py` | 新增 | 上传、格式、大小、归属 |
| `backend/tests/test_cases_api.py` | 新增 | 1:1 case、409、状态、SSE |
| `backend/tests/test_intent_router.py` | 新增 | 三类意图与边界 |
| `backend/tests/test_decision_policy.py` | 新增 | 单算法阈值、灰区 |
| `backend/tests/test_evidence_builder.py` | 新增 | 只生成支持的 evidence |
| `frontend/e2e/case-flow.spec.ts` | 新增 | 上传 → 报告 → 追问（P1 可先用 Fake 算法） |

#### 实施顺序（建议）

```text
1. 数据契约 + 数据库迁移 + 媒体/证据 schema
2. Media 上传 + Case 创建/读取 + Fake AlgoAdapter
3. EvidenceBuilder + SingleAlgorithmPolicy + 模板报告
4. 前端 /user/detect + /user/cases/{caseId} + 报告/证据 UI
5. case-aware intent router + 现有聊天追问
6. 接真实算法 1 权重 → 替换 FakeAdapter
7. P3 视频 + P5 算法 2 + FusionPolicy
```

---

## 12. 评测

### 12.1 三层指标

| 层 | 指标 | 目标 |
|---|---|---|
| 检测 | 图片 AUC / EER；视频 AP、时序 IoU；概率校准 ECE | 与算法原始指标一致，不虚报 |
| 解释 | 引用存在率、数值一致率、Judge 有用性 1~5 分 | 引用存在率必须 100% |
| 行为 | 弃权率、算法失败降级成功率、越界断言拦截率 | 拦截率 100% |

### 12.2 数据集构成

- 真脸：不同肤色、光照、遮挡、低分辨率；
- 伪造：换脸、GAN、扩散生成；
- 干扰：二次压缩、截图、低光、低分辨率；
- 一期输入约定为已裁剪人脸，因此不把“多人脸/无人脸”算作算法 1 的评测项；
- 每类单独报告指标，不给一个混在一起的"准确率"。

### 12.3 回归

保持一份固定的评测集 + 基线分数，每次改阈值、改聚合规则、改提示词都跑一次对比。

---

## 13. 实施阶段与验收标准

| 阶段 | 内容 | 验收标准 |
|---|---|---|
| P1 基座 | 图片上传 + 统一 `FaceCropper` 裁剪 + 算法 1 适配器 + 证据集 + **模板报告（不接 LLM）** | 上传一张含人脸的图，30 秒内返回结构化报告与页面渲染；证据 ≥ 3 条（全局概率、元数据、局限性；热力图可选）；重复上传命中缓存 |
| P2 解释层 | 两段式生成 + 校验器 + 三态判定 | 回答中 100% 引用真实存在的证据；人为注入越界 claim 能被拦截 |
| P3 视频 | URL 接入 + 异步任务 + 同一模型多次采样 + 时间线 + 分段追问 | 粘贴直链能完成分析并给出时间段；追问某段能触发新证据 |
| P4 评测与可观测 | 三层评测 + 可观测 + 报告导出 | 输出评测报告；异常路径全部有可读错误码 |
| P5 双算法融合（后续） | 算法 2 适配器 + `FusionPolicy` + 一致率/分歧区间 | 两个算法结果都进入 `algorithms[]`；`decision.mode=fusion`；分歧时输出 `inconclusive` |

**P1 不接 LLM 是刻意的。** 这一阶段会暴露“算法没输出的关键事实”，补算法比补提示词有效得多。  
**P1 使用统一 `FaceCropper`。** 图片、视频帧都走 `algorithm/algorithm1/preprocessing/face_crop.py`，不再要求用户手工裁剪。

---

## 14. 风险清单与对策

| 风险 | 影响 | 对策 |
|---|---|---|
| 单算法无交叉验证 | 误判无人兜底 | 放宽 `inconclusive` 区间，措辞保守，报告写明"单一模型" |
| 算法 1 只在特定域有效 | 跨域输入准确率骤降 | 报告中写明适用域；对超域样本返回"不适用" |
| 算法只接受裁剪人脸 | 任意原图直接推理可能失准 | 统一走 `FaceCropper`；需验证 face_alignment 在低分辨率/遮挡场景的漏检率 |
| 平台视频链接无法直下 | 用户粘贴后失败 | v1 明确限制直链，错误文案给出可操作建议 |
| 长视频 GPU 成本 | 队列堆积 | 抽帧封顶 + 同一模型多次采样 + 结果缓存 |
| LLM 编造结论 | 可信度崩塌 | 两段式 + 引用校验 + 越界拦截 |
| 人脸数据隐私 | 合规风险 | 留存 TTL、剥离 GPS、不对外返回 embedding |
| 结论被当作司法证据 | 法律风险 | 报告水印与免责声明 |

---

## 15. 与 EchoMind 的对应关系

| EchoMind 能力 | 本项目态度 | 说明 |
|---|---|---|
| 三路意图融合 | 收缩 | 固定为 daily_chat / new_detection / followup_detection；媒体类型由请求形态和内容探测决定，不交给模型 |
| 主辅 Agent 并行 | 不用 | 单域场景，串行更清晰 |
| AgentToolSpec + 工具治理 | 抄 | 超时、熔断、缓存、幂等，直接照搬思路 |
| 分层记忆（Redis + Chroma） | 部分抄 | 会话状态用 Redis；证据用关系库，不进向量库 |
| Skills（Markdown 热加载） | 抄 | 解释规范、受众口吻、免责话术写成文件 |
| 评测任务队列 + Judge | 抄 | 视频异步任务与报告评测可复用 |
| 幂等回执与请求追踪 | 抄 | 每个 case 的结论必须可复现、可追溯 |
| MCP 外部工具 | 不用 | 当前没有外部数据源需求 |

---

## 16. 术语

| 术语 | 含义 |
|---|---|
| 证据（Evidence） | 算法输出经过确定性加工后的一条可引用事实 |
| 解释计划（Plan） | 模型输出的 claim + evidence_id 列表，尚未渲染成文 |
| 引用校验 | 用代码逐条核对 claim 与证据是否一致 |
| 三态判定 | fake / real / inconclusive |
| 采样与加密采样 | 视频先用低采样率定位候选段，再对候选段提高采样率，仍使用同一个算法 |
| 弃权 | 证据不足或算法失败时明确表示无法判断 |
