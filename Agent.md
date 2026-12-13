# 开发范式 · 接口设计

> 每次开始写代码前先读本文件。本文件是本项目接口设计的最高优先级规范，与旧文档、旧代码冲突时以本文件为准。
>
> 旧版 `{ code, message, data }` 信封、禁止 204、所有接口返回 200、整数错误码等约定已全部失效。

## 0. 30 秒决策

1. 是实体的增删改查？→ **REST**。
2. 能否用“把某个字段改成某个值”表达？→ **REST（PATCH）**。
3. 有副作用、有流程、有外部调用、触发异步任务？→ **RPC：`POST .../{action}`**。
4. 需要流式返回 / 长连接？→ **RPC + SSE**。

## 1. 硬性规则（MUST）

- 所有接口以 `/api/v1` 开头；只有不兼容变更才升版本。
- 资源用复数名词，层级不超过 3 层；动作用小写短横线、动词原形、统一词表。
- 禁止“全返 200 + 业务 code”；HTTP 状态码必须表达协议结果，业务错误码放 body。
- 成功响应只允许 `data` / `meta`；失败响应只允许 `error`。
- 列表接口只用一种分页方式，分页信息放 `meta`；过滤、排序放 query。
- 身份只从登录态取；任何资源操作必须先校验归属；越权统一返回 404。
- 所有写操作必须考虑幂等；流式触发类接口必须同时具备幂等键与状态机校验。
- token、隐私、完整对话内容禁止放 URL、query 或日志。
- SSE 一律用 POST，事件固定为 `message` / `done` / `error`。
- 新增错误码必须先登记，再实现；禁止在路由内裸写错误码字符串。

## 2. URL 与命名

- 资源：复数名词，不用动词、不用单数。
- 动作：`POST /api/v1/{资源}/{资源id}/{动作}`；资源 ID 放路径，其它参数放 body。
- 层级：从属关系最多 3 层；更深时扁平化 + query 过滤。
- 统一动作词表：`stop`、`retry`、`regenerate`、`cancel`（仅可撤销流程）、`approve`、`reject`、`generate-title`、`summarize`、`export`。
- 禁止：驼峰动作、单数资源、无资源上下文的动作、`cancel/stop/abort` 混用。

## 3. 状态码

| 状态码 | 使用场景 |
| --- | --- |
| 200 | 查询成功、PATCH/PUT 成功、同步 RPC 成功 |
| 201 | POST 创建成功，带 `Location` 头 |
| 204 | DELETE 成功，无 body |
| 400 | 参数缺失 / 格式错误 |
| 401 | 未登录、token 无效 / 过期 |
| 403 | 已登录但无权限（资源越权用 404） |
| 404 | 资源不存在 / 越权访问 |
| 409 | 重复创建、状态冲突 |
| 422 | 业务校验失败（格式对、规则不满足） |
| 429 | 限流，必须带 `Retry-After` |
| 500 | 未捕获异常 |

可按语义补充：`202` 异步任务已受理；`503` 上游不可用；`504` 上游超时。

- 2xx 只代表协议成功；业务失败必须用 4xx / 5xx。
- 201 必须带 `Location`；204 不允许返回 body。
- 错误响应不得包含堆栈、SQL、内部路径、密钥、Cookie。

## 4. 响应结构

### 4.1 成功

`{ "data": <object | array | null>, "meta"?: <object> }`

- 单资源：`data` 为对象。
- 列表：`data` 为数组，分页信息放 `meta`。
- 无 `meta` 时可省略；顶层禁止出现 `code`、`message`、`requestId`。

### 4.2 失败

`{ "error": { "code": <string>, "message": <string>, "details"?: <object> } }`

- `code`：大写下划线，必须在第 4.5 节登记。
- `message`：面向用户 / 开发者的可读信息，禁止只写“系统错误”。
- `details`：可选，字段级错误或上下文；不得含敏感信息。
- 顶层只允许 `error`。

### 4.3 分页

- 优先 cursor：`?limit=20&cursor=xxx`，响应 `meta.nextCursor`，`null` 表示没有更多。
- 数据量小且需跳页时可用 offset：`?page=1&limit=20`，响应 `meta.total`。
- 同一接口只能使用一种分页方式，不得混用。

### 4.4 过滤 / 排序

- 过滤：query，如 `?status=active`。
- 排序：`?sort=field` 升序，`?sort=-field` 降序。
- 分页、过滤、排序不写进 body。

### 4.5 错误码登记

规则：大写下划线字符串；新增先登记；同一错误码不得一码多义；错误码与 HTTP 状态码必须匹配。

| code | HTTP | 场景 |
| --- | --- | --- |
| `AUTH_REQUIRED` | 401 | 未登录 |
| `AUTH_INVALID` | 401 | 凭证 / token 无效或过期 |
| `FORBIDDEN` | 403 | 已登录但无权限 |
| `ACCOUNT_DISABLED` | 403 | 账号被禁用 |
| `ORIGIN_NOT_ALLOWED` | 403 | 来源 / Origin 校验失败（CSRF 防护） |
| `RESOURCE_NOT_FOUND` | 404 | 资源不存在或越权 |
| `METHOD_NOT_ALLOWED` | 405 | 请求方法不被允许 |
| `CONFLICT` | 409 | 重复创建或状态冲突 |
| `RUN_IN_PROGRESS` | 409 | 已有生成中任务 |
| `USERNAME_TAKEN` | 409 | 用户名已被占用 |
| `PAYLOAD_TOO_LARGE` | 413 | 请求体超过大小上限 |
| `VALIDATION_FAILED` | 422 | 参数 / 业务校验失败 |
| `INVALID_TITLE` | 422 | 标题为空 / 超长 / 非法 |
| `RATE_LIMITED` | 429 | 触发限流 |
| `LLM_RATE_LIMITED` | 429 | 上游模型限流 |
| `LLM_UNAVAILABLE` | 503 | 上游模型不可用 |
| `LLM_TIMEOUT` | 504 | 上游模型超时 |
| `LLM_CONFIG_ERROR` | 500 | 上游模型配置缺失或鉴权失败 |
| `INTERNAL_ERROR` | 500 | 未捕获异常 |
| `INVALID_IMAGE` | 400 | 图片解码失败或文件损坏 |
| `WRONG_ENDPOINT` | 422 | 媒体类型与入口不匹配（视频走图片上传等） |
| `NOT_DIRECT_MEDIA` | 422 | 链接不是可下载的媒体直链 |
| `MEDIA_TOO_LARGE` | 413 | 媒体超过大小限制 |
| `MEDIA_TYPE_UNSUPPORTED` | 422 | MIME / 文件头不支持 |
| `VIDEO_TOO_LONG` | 422 | 视频超过时长限制 |
| `URL_FORBIDDEN` | 400 | SSRF / 协议 / 内网地址被拒绝 |
| `FACE_NOT_FOUND` | 422 | 未检测到可裁剪的人脸 |
| `CASE_ALREADY_EXISTS` | 409 | conversation 已存在 case |
| `CASE_NOT_READY` | 409 | 报告尚未完成 |
| `ALGORITHM_UNAVAILABLE` | 503 | 算法服务不可用 |
| `ALGORITHM_TIMEOUT` | 504 | 算法推理超时 |

## 5. 请求规范

- JSON 请求统一 `Content-Type: application/json`。
- 参数位置：
  - 路径：资源 ID（`{conversationId}`、`{messageId}`）。
  - query：过滤、排序、分页、游标。
  - body：REST 创建 / 更新字段；RPC 动作的全部业务参数。
- JSON 字段统一 camelCase；时间 ISO 8601 UTC；ID 统一字符串。
- 布尔 / 空值用原生 `true / false / null`，禁止 `"0" / "1"`。

## 6. 幂等

- REST：GET / PUT / DELETE 天然幂等；DELETE 已删除资源返回 204 或 404，不报 500；PUT 传全量；PATCH 只接受绝对值，禁止增量式 PATCH。
- RPC：所有 POST 创建类 / 动作类接口至少满足一项：
  1. `Idempotency-Key` header（UUID，建议服务端缓存 24h，重复 key 返回首次结果）；
  2. 数据库唯一约束；
  3. 状态机校验（如已停止不能再停止、生成中不能重复发送）。
- 高风险接口（支付、不可逆、流式触发）必须同时满足 1 + 3。

## 7. 鉴权与归属

- 身份只从登录态取：当前项目为 Cookie Session（`session_id`，HttpOnly + SameSite=Lax）；若使用 Bearer，则从 `Authorization` 头取。
- 禁止从 URL、query、body 读取 userId 作为身份依据。
- 资源操作前校验 `resource.ownerId === currentUserId`。
- 子资源必须校验路径从属关系（如 `message.conversationId` 必须属于路径中的会话）。
- 越权统一返回 404 `RESOURCE_NOT_FOUND`，不返回 403。
- 资源 ID 使用不可枚举随机值，禁止自增整数。
- Cookie 鉴权的写接口必须校验 Origin / Referer + SameSite；Bearer 浏览器直连时同样校验来源。

## 8. SSE

- 发消息、生成回复等流式场景一律 POST，归为 RPC。
- 响应头：`text/event-stream; charset=utf-8`、`Cache-Control: no-cache, no-transform`、`X-Accel-Buffering: no`。
- 事件固定为：
  - `message`：增量内容；首条可带 `messageId` / `conversationId`。
  - `done`：终态与结束原因。
  - `error`：错误结构（`error.code/message/details`）。
- 允许 `: heartbeat` 注释保活。
- 流建立前的前置错误返回普通 JSON + 对应状态码，不进入 SSE。
- 连接建立后出错用 `event: error`，保留已生成内容。
- 断线重连需支持 `Last-Event-ID` 或客户端消息 ID 续传。
- 任何生成流程必须收敛到明确终态，前端断开后服务端要有清理兜底。

## 9. 写代码前自检

- [ ] 接口类型按第 0 节判断正确：REST 还是 RPC。
- [ ] URL 以 `/api/v1` 开头，资源复数，动作 kebab-case。
- [ ] 状态码语义正确，没有“全 200”。
- [ ] 成功只有 `data` / `meta`，失败只有 `error`。
- [ ] 列表只用一种分页，分页在 `meta`。
- [ ] 过滤 / 排序在 query，RPC 参数在 body。
- [ ] 写接口有幂等方案。
- [ ] 身份来自登录态，归属校验完整，越权 404。
- [ ] SSE 使用 `message / done / error`，有心跳与终态。
- [ ] 新错误码已登记。
- [ ] 日志 / 响应不含 token、Cookie、密钥、完整对话正文。

## 10. 契约迁移状态（2026-12-11）

后端 `app/api/routes/*`、`app/schemas/common.py`、`app/core/errors.py` 与前端 `src/api/*` 已按本文件完成迁移，以下旧契约已全部下线，禁止回归：

| 旧契约 | 现契约 |
| --- | --- |
| `{ code, message, data }` 信封 | 成功 `{ data, meta? }`、失败 `{ error }` |
| 整数业务码（10000 / 30005 …） | 大写下划线字符串（`VALIDATION_FAILED` / `RUN_IN_PROGRESS` …） |
| 删除会话 `200 + data:null` | `DELETE /conversations/{id}` → `204` |
| `POST /conversations/create` | `POST /conversations` → `201` + `Location` |
| `POST /messages/{id}/cancel` | `POST /messages/{id}/stop` |
| `/auth/login`、`/auth/register`、`/auth/logout`、`/auth/session` | `POST /sessions`、`POST /users`、`DELETE /sessions/current`、`GET /sessions/current` |
| SSE `meta / delta / done / error` | SSE `message / done / error` |
| 列表 `{ items, nextCursor }` 放在 `data` 内 | `data` 为数组，`meta.nextCursor` 分页 |
| 流式触发仅靠 `clientMessageId` | `Idempotency-Key` 头 + `clientMessageId` 唯一约束 + 状态机 |

新增接口一律照此实现；如再出现旧结构，视为缺陷处理。

## 11. 人脸鉴伪扩展接口（本期登记）

媒体先登记、再创建 case，分析异步执行；一个 conversation 最多一个 case。

| 方法 | 路径 | 成功 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/v1/media/images` | 201 + `Location` | `multipart/form-data`，字段名 `file` |
| GET | `/api/v1/media/{mediaId}` | 200 | 媒体元数据与接入状态 |
| GET | `/api/v1/media/{mediaId}/content` | 200 | 返回媒体二进制，不使用 JSON 信封 |
| POST | `/api/v1/conversations/{conversationId}/cases` | 202 + `Location` | body `{ "mediaId": "..." }`；已有 case 返回 409 |
| GET | `/api/v1/cases/{caseId}` | 200 | case、报告与证据 ID |
| POST | `/api/v1/cases/{caseId}/events` | 200 | SSE，事件仅 `message / done / error` |
| GET | `/api/v1/evidence/{evidenceId}` | 200 | 单条证据详情 |

约定：

- `POST /cases/{caseId}/events` 支持 `Last-Event-ID` 头或 `afterSeq` query 续传；`message` 事件用 `type` 区分 `progress / evidence_added`。
- 媒体上传对同一用户按 `sha256` 去重，重复上传复用 `mediaId`。
- case 创建具备幂等键（`Idempotency-Key`）+ `conversation_id` 唯一约束 + 状态机三重保障。
- 视频直链（`POST /media/video-urls`）属于 P3，本期不开放，调用返回 404。


