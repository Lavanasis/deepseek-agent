# Agent 开发规范

本文件是本项目**前后端共同遵守的开发规范**。新增或修改任何 HTTP 接口时必须满足本规范；与本文件冲突的旧代码、旧文档一律以本文件为准。

## 1. 统一响应结构（强制）

所有 HTTP JSON 接口（成功与失败）只允许返回三个字段：

```json
{
  "code": 0,
  "message": "success",
  "data": {}
}
```

| 字段 | 类型 | 规则 |
| --- | --- | --- |
| `code` | `integer` | 成功固定为 `0`；失败为第 2 节的业务错误码 |
| `message` | `string` | 面向用户的中文提示；禁止包含堆栈、SQL、内部路径等敏感信息 |
| `data` | `object \| array \| null` | 成功时为业务数据；无数据时为 `null`；失败时为 `null` 或补充结构化信息 |

禁止：
- 成功时直接返回业务对象（如 `{ "user": ..., "expiresAt": ... }`）；
- 在响应体中加入 `details`、`requestId`、`traceId` 等额外顶层字段；
- 用 HTTP 状态码替代 `code`，或只返回状态码不返回响应体。

### 1.1 成功响应

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "user": { "id": "u_xxx", "username": "alice", "displayName": "Alice", "role": "user" },
    "expiresAt": "2025-01-01T12:00:00Z"
  }
}
```

- 注册成功：HTTP `201` + 上述结构；
- 登出成功：HTTP `200`，`data` 为 `null`；
- 列表接口：`data` 为 `{ "items": [], "total": 0 }`，分页信息放在 `data` 内，不得新增顶层字段。

### 1.2 失败响应

```json
{
  "code": 20002,
  "message": "账号或密码错误",
  "data": null
}
```

参数校验失败：

```json
{
  "code": 10000,
  "message": "请求参数不合法",
  "data": {
    "errors": [
      { "field": "username", "message": "String should have at least 3 characters" }
    ]
  }
}
```

## 2. 错误码规范

错误码为**整数**，共 5 位，按段划分：

| 区段 | 含义 | 示例 |
| --- | --- | --- |
| `0` | 成功 | `0` |
| `10xxx` | 通用 / 参数 | `10000` 参数校验失败 |
| `20xxx` | 认证与权限 | `20001` 未登录 |
| `30xxx` | 业务规则 | `30002` 用户名已注册 |
| `50xxx` | 服务端 | `50000` 服务端异常 |

当前错误码（定义在 `backend/app/core/errors.py` 的 `ErrorCode`）：

| code | 含义 | 对应 HTTP |
| --- | --- | --- |
| 0 | 成功 | 200 / 201 |
| 10000 | 参数校验失败 | 422（400 也复用） |
| 11001 | 资源不存在 | 404 |
| 11002 | 请求方法不允许 | 405 |
| 20001 | 未登录或会话失效 | 401 |
| 20002 | 账号或密码错误 | 401 |
| 20003 | 无权限 | 403 |
| 20004 | 账号已被禁用 | 403 |
| 20005 | 请求来源不被允许 | 403 |
| 20006 | 请求过于频繁（限流） | 429 |
| 30001 | 业务冲突（通用） | 409 |
| 30002 | 用户名已被注册 | 409 |
| 50000 | 服务端异常 | 500 |

规则：
- 新增错误场景必须先往 `ErrorCode` 加枚举，禁止在路由内手写裸数字；
- 同一模块的错误码在所属区段内连续细分（如用户模块 `3000x`）；
- 前端统一使用 `frontend/src/api/codes.ts` 的 `ApiCode` 常量比较，禁止散落魔法数字。

## 3. HTTP 状态码映射

| 状态码 | 用途 | 业务码 |
| --- | --- | --- |
| 200 | 查询 / 更新 / 登录 / 登出成功 | 0 |
| 201 | 创建成功（注册） | 0 |
| 401 | 未登录、凭证错误 | 20001 / 20002 |
| 403 | 无权限、账号禁用、来源不合法 | 20003 / 20004 / 20005 |
| 404 | 资源或接口不存在 | 11001 |
| 405 | 方法不允许 | 11002 |
| 409 | 业务冲突 | 30001 / 30002 |
| 422 | 参数校验失败 | 10000 |
| 429 | 触发限流，需带 `Retry-After` 响应头 | 20006 |
| 500 | 未捕获异常 | 50000 |

- HTTP 状态码表达传输层语义，`code` 表达业务语义，两者必须同时正确。
- **禁止使用 204**：204 不允许响应体，无法满足三字段规范；无业务数据时用 `200 + data: null`。
- 流式接口（SSE）是唯一例外：非 2xx 时仍返回统一结构；2xx 流内事件格式由该接口单独定义。

## 4. URL、方法与参数

统一前缀：`/api/v1`（通过 `API_PREFIX` 配置，禁止在路由里重复写版本号）。

资源名用**名词复数**，行为用标准 HTTP 方法：

```text
GET    /api/v1/users?page=1&page_size=20&status=active   列表
GET    /api/v1/users/{user_id}                           详情
POST   /api/v1/users                                     创建
PUT    /api/v1/users/{user_id}                           全量更新
PATCH  /api/v1/users/{user_id}                           部分更新
DELETE /api/v1/users/{user_id}                           删除
POST   /api/v1/orders/{order_id}/cancel                  动作型接口
```

约定：
- 过滤、排序、分页一律放 query：`?status=active&page=1&page_size=20&sort=-created_at`；
  - `page` 从 1 开始，`page_size` 默认 20、最大 100；
  - `sort` 使用字段名，前缀 `-` 表示倒序；
- 创建 / 更新的数据放 body，必须使用 Pydantic 模型校验；
- 动作型接口使用 `POST /资源/{id}/动作`，不得用 `GET` 产生副作用；认证类接口采用动作型路径（`/auth/register`、`/auth/login`、`/auth/logout`）；
- 删除成功可返回 `200 + data: null`（本项目禁止 204）。

## 5. 数据字段规范

- **命名**：JSON 全局使用 `camelCase`；Python 内部使用 `snake_case`；通过 Pydantic `alias_generator=to_camel` + `populate_by_name=True` 转换，业务代码不手写字段映射。
- **时间**：ISO 8601 且带时区，如 `2025-01-01T12:00:00Z`；后端统一存 UTC。
- **金额**：禁止 `float`，使用整数最小货币单位（分）或字符串。
- **ID**：统一字符串（如 `u_xxx`），避免前端 JS 大整数精度问题。
- **布尔 / 空值**：使用 JSON 原生 `true / false / null`，禁止用 `"0" / "1"` 表示布尔。

## 6. 请求追踪

- 响应体不包含 `requestId`；每个响应通过 `X-Request-ID` 响应头返回请求 ID。
- 前端排查问题时读取响应头，不要解析响应体中的追踪字段。

## 7. 后端实现约束

- 成功响应统一使用 `backend/app/schemas/common.py` 的 `ApiResponse[T]` 与 `ok(data, message="success")`，并在路由上声明 `response_model=ApiResponse[...]`。
- 失败响应统一通过 `AppError` 抛出，或由 `main.py` 的全局异常处理器生成；路由内禁止直接拼装 `JSONResponse`（流式接口除外）。
- 404 / 405 等框架异常必须由全局处理器转换为统一结构，不能出现 Starlette 默认的 `{"detail": ...}`。
- 版本前缀只允许在 `Settings.api_prefix` / `API_PREFIX` 中配置一次。
- 新增接口必须补充响应结构说明，并通过 `ruff check` 与 `pytest`。

## 8. 前端消费约束

- 所有浏览器请求必须经过 `frontend/src/api/client.ts` 的 `apiFetch`，由它统一解包 `data`；业务代码只拿业务数据，不得直接判断 `code` 是否成功。
- 失败统一抛出 `ApiError`，业务代码只使用 `error.code`（`number`）、`error.message`、`error.data`，错误码比较使用 `ApiCode` 常量。
- 服务端组件 / RSC 中直接 `fetch` 后端时，也必须按 `ApiResponse<T>` 读取 `data`（参考 `features/auth/get-session.ts`）。
- 请求基础路径统一为 `/api/v1`，不得在页面里硬编码后端地址。
- Next 代理的 `source` 已包含 `/api/v1`，`API_INTERNAL_URL` 必须指向后端完整前缀（含 `/api/v1`）；禁止在 destination 中再次拼接版本号，否则会出现 `/api/v1/v1/...`。

## 9. 现行接口一览

| 方法 | 路径 | 成功 `data` |
| --- | --- | --- |
| GET | `/api/v1/health` | `{ "status": "ok", "env": "dev" }` |
| POST | `/api/v1/auth/register` | `SessionOut`（user + expiresAt），HTTP 201 |
| POST | `/api/v1/auth/login` | `SessionOut` |
| POST | `/api/v1/auth/logout` | `null`，HTTP 200 |
| GET | `/api/v1/auth/session` | `SessionOut` |

## 10. 提交前检查清单

- [ ] 每个响应恰好只有 `code`、`message`、`data` 三个顶层字段；
- [ ] 成功 `code` 为数字 `0`，失败 `code` 来自 `ErrorCode` 分段表；
- [ ] URL 带 `/api/v1` 前缀，资源名用名词复数，分页/过滤/排序放 query；
- [ ] 无 204 响应，无 `{"detail": ...}` 响应；
- [ ] 前端通过 `apiFetch` / `ApiResponse<T>` 解包 `data`，错误码使用 `ApiCode`；
- [ ] `ruff check`、`pytest`、`npm run typecheck` 通过。
