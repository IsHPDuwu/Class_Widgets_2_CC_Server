# Class Widgets 2 集控系统 API 文档

本文档包含了给客户端插件（Device Client）和管理面板前端（Admin Panel）使用的 RESTful API 说明。所有 API 默认基于 `application/json`。

## 一、设备端 API (Client-facing)
Base URL: `/api/v1/`

设备端接口（除配对外）需要在 Header 中携带 JWT Token：
`Authorization: Bearer <device_token>`

### 1. 设备配对注册
- **URL**: `POST /pair`
- **Auth**: 无
- **Request Body**:
  ```json
  {
    "pairing_code": "A3X7K9",
    "device_name": "张三的电脑"
  }
  ```
- **Response** (200 OK):
  ```json
  {
    "device_id": "uuid-string",
    "device_token": "jwt.token.string",
    "group_name": "高一3班",
    "org_name": "某某中学"
  }
  ```

### 2. 轮询同步
- **URL**: `GET /sync`
- **Auth**: Bearer Token
- **Headers**:
  - `X-Schedule-Version`: 客户端当前课表版本 (如 `3`)
  - `X-Policy-Version`: 客户端当前策略版本 (如 `2`)
- **Response** (200 OK，有更新):
  ```json
  {
    "schedule": {
      "version": 4,
      "data": { ... }
    },
    "config_policy": {
      "version": 3,
      "overrides": { "theme": "dark" },
      "locked_keys": ["theme"],
      "schedule_readonly": true
    }
  }
  ```
- **Response** (304 Not Modified，无更新): 空

### 3. 设备心跳
- **URL**: `POST /heartbeat`
- **Auth**: Bearer Token
- **Response** (200 OK): `{"status": "ok"}`

### 4. 主动解绑
- **URL**: `POST /unpair`
- **Auth**: Bearer Token
- **Response** (200 OK): `{"status": "unpaired"}`

### 5. 获取通知 (P2 新增)
- **URL**: `GET /notifications`
- **Auth**: Bearer Token
- **Response** (200 OK):
  ```json
  [
    {
      "id": "uuid",
      "title": "系统升级通知",
      "content": "今晚10点进行系统维护",
      "level": "info",
      "created_at": "2023-10-01T12:00:00Z"
    }
  ]
  ```

### 6. 上报诊断日志 (P2 新增)
- **URL**: `POST /diagnostics`
- **Auth**: Bearer Token
- **Request Body**:
  ```json
  {
    "log_level": "error",
    "message": "Crash when applying policy",
    "traceback": "..."
  }
  ```
- **Response** (201 Created): `{"status": "uploaded"}`

---

## 二、管理员 API (Admin-facing)
Base URL: `/api/v1/`

管理端接口需要管理员登录，使用 Django 默认的 Session Auth（在浏览器里登录过 Admin 即可，前端携带 Cookie 和 CSRF Token），或配置 DRF Token Auth。所有接口默认受数据隔离保护，管理员只能看到所属组织的数据。

### 1. 分组管理 (Groups)
- **列出分组**: `GET /groups/`
- **创建分组**: `POST /groups/` (Body: `{"name": "高一4班"}`)
- **获取分组详情**: `GET /groups/{id}/`
- **删除分组**: `DELETE /groups/{id}/`
- **刷新配对码**: `POST /groups/{id}/refresh_code/`
  - 返回: `{"pairing_code": "NEW123"}`

### 2. 设备管理 (Devices)
- **获取组内设备**: `GET /groups/{id}/devices/`
  - 返回: `[{"id": "...", "device_name": "...", "status": "online|offline|error", "last_seen": "..."}]`
- **踢出设备**: `DELETE /groups/{id}/devices/{device_id}/`
- **批量踢出离线设备 (P1)**: `POST /groups/{id}/kick_offline_devices/`

### 3. 课表与策略 (Schedule & Policy)
- **获取当前课表**: `GET /groups/{id}/schedule/`
- **下发新课表**: `PUT /groups/{id}/schedule/`
  - Body: `{"schedule_json": { ... }}`
- **获取当前策略**: `GET /groups/{id}/policy/`
- **更新策略**: `PUT /groups/{id}/policy/`
  - Body: `{"overrides": {}, "locked_keys": [], "schedule_readonly": true}`

### 4. 课表模板库 (Templates - P2 新增)
- **列出模板**: `GET /templates/`
- **创建模板**: `POST /templates/`
  - Body: `{"name": "夏季作息", "schedule_json": { ... }}`
- **删除模板**: `DELETE /templates/{id}/`

### 5. 系统通知下发 (Notifications - P2 新增)
- **列出通知**: `GET /notifications/`
- **发布通知**: `POST /notifications/`
  - Body: `{"group": "group_id" (可选，不传即为全校), "title": "...", "content": "...", "level": "info|warning|error"}`

### 6. 日志审查 (Logs - P1/P2 新增)
- **查询操作审计日志**: `GET /audit_logs/` (P1)
- **查看设备上传的诊断错误**: `GET /diagnostics/` (P2)
