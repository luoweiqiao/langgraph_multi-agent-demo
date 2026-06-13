# GoHumanLoop 飞书中转服务

负责 LangGraph 敏感操作审核的 Flask 中转服务，集成飞书开放平台实现管理员审核通知。

## 功能特性

- 🔐 **敏感操作审核**: 接收 LangGraph 发送的敏感操作审核请求
- 📱 **飞书通知**: 通过飞书开放平台发送审核通知给管理员
- 🎯 **飞书卡片审核**: 管理员直接点击卡片按钮批准/拒绝
- 🌐 **Web 审核界面**: 提供美观的 Web 界面供管理员审核操作
- ⚡ **实时状态**: 自动刷新审核状态，实时反馈审核结果

## 架构设计

```
┌─────────────────────────────────────────────────────────────────┐
│                     LangGraph Multi-Agent                        │
│                    (敏感工具调用时触发)                            │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│              @humanloop_adapter.require_approval()              │
│              customer_support_chat/app/core/humanloop_manager.py │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Flask 中转服务 (端口 9800)                      │
│                   gohumanloop_gateway/app.py                      │
│  - 接收审核请求 POST /api/approval                               │
│  - 存储审核状态                                                   │
│  - 发送飞书卡片通知                                               │
│  - 处理飞书回调                                                   │
└─────────────────────────────────────────────────────────────────┘
                              │
                  ┌───────────┴───────────┐
                  ▼                       ▼
          ┌──────────────┐       ┌──────────────┐
          │  飞书卡片审核  │       │  Web 审核界面  │
          │ (点击按钮操作)  │       │  http://host:9800 │
          └──────────────┘       └──────────────┘
```

## 快速开始

### 1. 安装依赖

```bash
cd gohumanloop_gateway
pip install -r requirements.txt
```

### 2. 配置环境变量

编辑 `.env` 文件，填入您的飞书应用凭证：

```env
# 飞书开放平台配置
FEISHU_APP_ID=cli_xxxxxxxxxxxxxxxx
FEISHU_APP_SECRET=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
FEISHU_ADMIN_USER_ID=ou_xxxxxxxxxxxxxxxxxxxxxxxxx
FEISHU_USER_ID_TYPE=open_id
FEISHU_CALLBACK_BASE_URL=http://your-server-ip:9800
```

### 3. 获取飞书应用凭证

1. 访问 [飞书开放平台](https://open.feishu.cn/app)
2. 创建企业自建应用
3. 获取 `App ID` 和 `App Secret`
4. 在权限管理中开启 `im:message` 权限
5. 获取管理员用户的 `open_id`

### 4. 启动服务

**Windows:**
```bash
start.bat
```

**Linux/Mac:**
```bash
python app.py
```

服务启动后：
- 审核中心: http://127.0.0.1:9800/
- 健康检查: http://127.0.0.1:9800/api/health

## API 接口

### 1. 创建审核请求

```http
POST /api/approval
Content-Type: application/json

{
  "tool_calls": [
    {
      "name": "book_hotel",
      "args": {
        "hotel_id": 123
      }
    }
  ],
  "user_id": "5102 899977",
  "session_id": "session-uuid",
  "metadata": {}
}
```

**响应:**
```json
{
  "request_id": "uuid",
  "status": "pending",
  "message": "审核请求已创建，等待管理员审核"
}
```

### 2. 获取审核状态

```http
GET /api/approval/{request_id}
```

**响应:**
```json
{
  "request_id": "uuid",
  "status": "pending|approved|rejected",
  "tool_calls": [...],
  "created_at": "2024-01-01T00:00:00",
  "updated_at": "2024-01-01T00:00:00"
}
```

### 3. 处理审核决策

```http
POST /api/approval/{request_id}
Content-Type: application/json

{
  "action": "approve|reject",
  "comment": "审核备注（可选）"
}
```

### 4. 飞书卡片回调

```http
GET /api/feishu/callback/{request_id}?action=approve|reject
```

## 审核流程

```
1. 用户请求敏感操作（如预订酒店）
        ↓
2. LangGraph 调用敏感工具
        ↓
3. @require_approval 装饰器拦截
        ↓
4. 发送审核请求到 Flask (http://127.0.0.1:9800/api/approval)
        ↓
5. Flask 发送飞书卡片通知管理员
        ↓
6. 管理员点击飞书卡片按钮（批准/拒绝）
        ↓
7. 飞书回调 Flask 接口
        ↓
8. Flask 更新审核状态
        ↓
9. LangGraph 轮询检测状态变化
        ↓
10. 根据审核结果执行或拒绝操作
```

## 配置说明

| 配置项 | 说明 | 默认值 |
|-------|------|--------|
| `FLASK_HOST` | Flask 监听地址 | `0.0.0.0` |
| `FLASK_PORT` | Flask 监听端口 | `9800` |
| `FEISHU_APP_ID` | 飞书应用 ID | - |
| `FEISHU_APP_SECRET` | 飞书应用密钥 | - |
| `FEISHU_ADMIN_USER_ID` | 管理员用户 ID | - |
| `FEISHU_USER_ID_TYPE` | 用户 ID 类型 | `open_id` |
| `FEISHU_CALLBACK_BASE_URL` | 回调 URL 前缀 | `http://127.0.0.1:9800` |

## 注意事项

1. **飞书应用权限**: 确保飞书应用已开启 `im:message` 权限
2. **回调 URL**: 生产环境需要外网可访问的 URL
3. **数据存储**: 当前使用内存存储，重启服务会丢失数据，生产环境建议使用 Redis 或数据库
4. **网络环境**: 需要能访问飞书开放平台 API