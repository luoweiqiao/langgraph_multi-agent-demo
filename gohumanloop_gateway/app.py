"""
GoHumanLoop 飞书中转服务
负责接收 GoHumanLoop 审核请求，通过飞书通知管理员，并处理审核结果
"""

from flask import Flask, request, jsonify, render_template_string
import os
import json
import uuid
import logging
from datetime import datetime
from typing import Dict, Any, Optional

# 加载环境变量
from dotenv import load_dotenv
load_dotenv()

# 导入飞书服务
from feishu_service import FeishuService

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', 'your-secret-key-here')

# 初始化飞书服务
feishu_service = FeishuService()

# 存储待审核请求的内存数据库（生产环境应使用 Redis 或数据库）
pending_approvals: Dict[str, Dict[str, Any]] = {}

# HTML 模板：管理员审核界面
ADMIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>审核中心 - GoHumanLoop</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f5f7fa; }
        .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; }
        .container { max-width: 1200px; margin: 20px auto; padding: 0 20px; }
        .stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 20px; }
        .stat-card { background: white; border-radius: 12px; padding: 20px; box-shadow: 0 2px 12px rgba(0,0,0,0.08); }
        .stat-card h3 { color: #666; font-size: 14px; margin-bottom: 8px; }
        .stat-card p { font-size: 28px; font-weight: bold; color: #333; }
        .stat-card.pending p { color: #f5a623; }
        .stat-card.approved p { color: #7ed321; }
        .stat-card.rejected p { color: #ff4757; }
        .approval-list { background: white; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.08); overflow: hidden; }
        .list-header { padding: 16px 20px; border-bottom: 1px solid #eee; display: flex; justify-content: space-between; align-items: center; }
        .list-header h2 { font-size: 16px; color: #333; }
        .refresh-btn { padding: 8px 16px; background: #667eea; color: white; border: none; border-radius: 6px; cursor: pointer; }
        .refresh-btn:hover { background: #5a6fd6; }
        .approval-item { padding: 16px 20px; border-bottom: 1px solid #f5f5f5; display: flex; justify-content: space-between; align-items: center; }
        .approval-item:hover { background: #fafafa; }
        .approval-item:last-child { border-bottom: none; }
        .approval-info { flex: 1; }
        .approval-id { font-weight: bold; color: #333; margin-bottom: 4px; }
        .approval-time { color: #999; font-size: 12px; }
        .approval-tools { margin-top: 8px; font-size: 14px; color: #666; }
        .approval-actions { display: flex; gap: 8px; }
        .action-btn { padding: 6px 14px; border: none; border-radius: 4px; cursor: pointer; font-size: 13px; }
        .approve-btn { background: #7ed321; color: white; }
        .approve-btn:hover { background: #6bc71e; }
        .reject-btn { background: #ff4757; color: white; }
        .reject-btn:hover { background: #ff3847; }
        .status-tag { padding: 4px 10px; border-radius: 20px; font-size: 12px; }
        .status-pending { background: #fff3cd; color: #856404; }
        .status-approved { background: #d4edda; color: #155724; }
        .status-rejected { background: #f8d7da; color: #721c24; }
        .empty-state { padding: 60px 20px; text-align: center; color: #999; }
        .modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); justify-content: center; align-items: center; z-index: 1000; }
        .modal-content { background: white; border-radius: 12px; padding: 24px; max-width: 500px; width: 90%; }
        .modal h3 { margin-bottom: 16px; color: #333; }
        .modal p { margin-bottom: 8px; color: #666; }
        .modal textarea { width: 100%; padding: 12px; border: 1px solid #ddd; border-radius: 6px; resize: vertical; min-height: 80px; margin-bottom: 16px; }
        .modal-actions { display: flex; gap: 12px; justify-content: flex-end; }
        .modal-actions button { padding: 8px 20px; border: none; border-radius: 6px; cursor: pointer; }
        .confirm-btn { background: #667eea; color: white; }
        .cancel-btn { background: #eee; color: #666; }
    </style>
</head>
<body>
    <div class="header">
        <h1>🔐 GoHumanLoop 审核中心</h1>
        <p>实时监控和审核敏感操作请求</p>
    </div>

    <div class="container">
        <div class="stats">
            <div class="stat-card">
                <h3>总请求数</h3>
                <p id="total-count">0</p>
            </div>
            <div class="stat-card pending">
                <h3>待审核</h3>
                <p id="pending-count">0</p>
            </div>
            <div class="stat-card approved">
                <h3>已批准</h3>
                <p id="approved-count">0</p>
            </div>
            <div class="stat-card rejected">
                <h3>已拒绝</h3>
                <p id="rejected-count">0</p>
            </div>
        </div>

        <div class="approval-list">
            <div class="list-header">
                <h2>待审核请求</h2>
                <button class="refresh-btn" onclick="loadApprovals()">🔄 刷新</button>
            </div>
            <div id="approval-list">
                <div class="empty-state">暂无待审核请求</div>
            </div>
        </div>
    </div>

    <div class="modal" id="confirm-modal">
        <div class="modal-content">
            <h3 id="modal-title">确认操作</h3>
            <p id="modal-message"></p>
            <textarea id="modal-comment" placeholder="请输入备注（可选）"></textarea>
            <div class="modal-actions">
                <button class="cancel-btn" onclick="closeModal()">取消</button>
                <button class="confirm-btn" onclick="confirmAction()">确认</button>
            </div>
        </div>
    </div>

    <script>
        let currentAction = null;
        let currentId = null;

        function loadApprovals() {
            fetch('/api/approvals')
                .then(res => res.json())
                .then(data => {
                    renderStats(data);
                    renderList(data);
                });
        }

        function renderStats(data) {
            const total = data.length;
            const pending = data.filter(a => a.status === 'pending').length;
            const approved = data.filter(a => a.status === 'approved').length;
            const rejected = data.filter(a => a.status === 'rejected').length;

            document.getElementById('total-count').textContent = total;
            document.getElementById('pending-count').textContent = pending;
            document.getElementById('approved-count').textContent = approved;
            document.getElementById('rejected-count').textContent = rejected;
        }

        function renderList(data) {
            const list = document.getElementById('approval-list');
            const pending = data.filter(a => a.status === 'pending');

            if (pending.length === 0) {
                list.innerHTML = '<div class="empty-state">暂无待审核请求</div>';
                return;
            }

            list.innerHTML = pending.map(item => `
                <div class="approval-item">
                    <div class="approval-info">
                        <div class="approval-id">请求 ID: ${item.request_id}</div>
                        <div class="approval-time">提交时间: ${item.created_at}</div>
                        <div class="approval-tools">
                            ${item.tool_calls.map(t => `🔧 ${t.name}`).join(', ')}
                        </div>
                    </div>
                    <div class="approval-actions">
                        <span class="status-tag status-${item.status}">${getStatusText(item.status)}</span>
                        <button class="action-btn approve-btn" onclick="showConfirm('approve', '${item.request_id}')">批准</button>
                        <button class="action-btn reject-btn" onclick="showConfirm('reject', '${item.request_id}')">拒绝</button>
                    </div>
                </div>
            `).join('');
        }

        function getStatusText(status) {
            const map = { 'pending': '待审核', 'approved': '已批准', 'rejected': '已拒绝' };
            return map[status] || status;
        }

        function showConfirm(action, id) {
            currentAction = action;
            currentId = id;
            document.getElementById('modal-title').textContent = action === 'approve' ? '确认批准' : '确认拒绝';
            document.getElementById('modal-message').textContent = action === 'approve' 
                ? '确定要批准此操作吗？' 
                : '确定要拒绝此操作吗？';
            document.getElementById('confirm-modal').style.display = 'flex';
        }

        function closeModal() {
            document.getElementById('confirm-modal').style.display = 'none';
            currentAction = null;
            currentId = null;
        }

        function confirmAction() {
            const comment = document.getElementById('modal-comment').value;
            fetch(`/api/approval/${currentId}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    action: currentAction,
                    comment: comment
                })
            }).then(() => {
                closeModal();
                loadApprovals();
            });
        }

        // 页面加载时初始化
        loadApprovals();
        // 每30秒自动刷新
        setInterval(loadApprovals, 30000);
    </script>
</body>
</html>
"""


@app.route('/')
def index():
    """管理员审核界面"""
    return render_template_string(ADMIN_TEMPLATE)


@app.route('/api/health')
def health():
    """健康检查"""
    return jsonify({"status": "healthy"})


@app.route('/api/v1/humanloop/request', methods=['GET', 'POST'])
def create_approval():
    """
    创建或获取审核请求
    GET: 获取请求列表或创建新请求
    POST: 创建审核请求
    """
    if request.method == 'GET':
        # 获取所有审核请求
        approvals = list(pending_approvals.values())
        approvals.sort(key=lambda x: x['created_at'], reverse=True)
        return jsonify(approvals)
    
    # POST 方法处理
    try:
        data = request.get_json()
        
        # 使用 SDK 传入的 request_id，而不是自己生成
        # SDK 会使用这个 request_id 来轮询状态
        request_id = data.get('request_id', str(uuid.uuid4()))
        
        # 提取工具调用信息
        tool_calls = []
        if 'tool_calls' in data:
            tool_calls = data.get('tool_calls', [])
        elif 'name' in data:
            # 单个工具调用
            tool_calls = [{
                'name': data.get('name', ''),
                'args': data.get('args', {})
            }]
        
        # 创建审核记录
        approval = {
            "request_id": request_id,
            "status": "pending",
            "tool_calls": tool_calls,
            "user_id": data.get('user_id', data.get('userId', '')),
            "session_id": data.get('session_id', data.get('sessionId', '')),
            "metadata": data.get('metadata', {}),
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "action": None,
            "comment": None,
            "platform": data.get('platform', 'feishu'),
            "timeout": data.get('timeout', 300)
        }
        
        # 存储审核请求
        pending_approvals[request_id] = approval
        
        logger.info(f"✅ 审核请求创建成功: {request_id}")
        
        # 发送飞书通知
        try:
            feishu_service.send_approval_notification(approval)
            logger.info(f"📱 飞书通知已发送")
        except Exception as e:
            logger.error(f"❌ 发送飞书通知失败: {e}")
        
        return jsonify({
            "success": True,
            "request_id": request_id,
            "status": "pending",
            "tool_calls": tool_calls,
            "user_id": data.get('user_id', data.get('userId', '')),
            "session_id": data.get('session_id', data.get('sessionId', '')),
            "metadata": data.get('metadata', {}),
            "created_at": approval["created_at"],
            "updated_at": approval["updated_at"],
            "message": "审核请求已创建，等待管理员审核"
        }), 201
        
    except Exception as e:
        logger.error(f"❌ 创建审核请求失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/v1/humanloop/request/<request_id>', methods=['GET'])
def get_approval(request_id):
    """
    获取审核状态
    供 GoHumanLoop 轮询查询审核结果
    """
    approval = pending_approvals.get(request_id)
    
    if not approval:
        return jsonify({"success": False, "error": "审核请求不存在"}), 404
    
    # GoHumanLoop SDK 期望的响应格式（小写状态）
    status_map = {
        "pending": "pending",
        "approved": "approved",
        "rejected": "rejected"
    }
    
    return jsonify({
        "success": True,
        "request_id": approval["request_id"],
        "status": status_map.get(approval["status"], "pending"),
        "tool_calls": approval["tool_calls"],
        "user_id": approval["user_id"],
        "session_id": approval["session_id"],
        "metadata": approval["metadata"],
        "created_at": approval["created_at"],
        "updated_at": approval["updated_at"],
        "action": approval["action"],
        "comment": approval["comment"],
        "response": approval.get("response", {}),
        "feedback": approval.get("feedback", {}),
        "responded_by": approval.get("responded_by"),
        "responded_at": approval.get("responded_at")
    })


# 兼容旧版 API
@app.route('/api/approval/<request_id>', methods=['GET'])
def get_approval_legacy(request_id):
    """获取审核状态（旧版兼容）"""
    return get_approval(request_id)


@app.route('/api/v1/humanloop/request/<request_id>', methods=['POST'])
def handle_approval(request_id):
    """
    处理审核决策
    管理员批准或拒绝审核请求
    """
    approval = pending_approvals.get(request_id)
    
    if not approval:
        return jsonify({"success": False, "error": "审核请求不存在"}), 404
    
    if approval['status'] != 'pending':
        return jsonify({"success": False, "error": "审核请求已处理"}), 400
    
    try:
        data = request.get_json() or {}
        action = data.get('action', '').lower()
        
        if action not in ['approve', 'reject']:
            return jsonify({"success": False, "error": "无效的操作"}), 400
        
        # 更新审核状态
        approval['status'] = 'approved' if action == 'approve' else 'rejected'
        approval['action'] = action
        approval['comment'] = data.get('comment')
        approval['updated_at'] = datetime.now().isoformat()
        approval['responded_by'] = 'admin'
        approval['responded_at'] = datetime.now().isoformat()
        
        pending_approvals[request_id] = approval
        
        logger.info(f"✅ 审核请求 {request_id} 已{approval['status']}")
        
        return jsonify({
            "success": True,
            "request_id": request_id,
            "status": "approved" if action == 'approve' else "rejected",
            "message": "审核已处理"
        })
    
    except Exception as e:
        logger.error(f"❌ 处理审核请求失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# 兼容旧版 API
@app.route('/api/approval/<request_id>', methods=['POST'])
def handle_approval_legacy(request_id):
    """处理审核决策（旧版兼容）"""
    return handle_approval(request_id)


@app.route('/api/approvals', methods=['GET'])
def get_all_approvals():
    """
    获取所有审核请求（用于管理员界面）
    """
    approvals = list(pending_approvals.values())
    # 按时间倒序排列
    approvals.sort(key=lambda x: x['created_at'], reverse=True)
    return jsonify(approvals)


@app.route('/api/feishu/callback/<request_id>')
def feishu_callback(request_id):
    """
    飞书卡片回调接口
    管理员点击卡片按钮时调用
    """
    action = request.args.get('action', '').lower()
    
    if action not in ['approve', 'reject']:
        return "<h1>无效操作</h1>", 400
    
    approval = pending_approvals.get(request_id)
    
    if not approval:
        return "<h1>审核请求不存在</h1>", 404
    
    if approval['status'] != 'pending':
        return f"<h1>审核请求已处理</h1><p>状态: {approval['status']}</p>", 400
    
    # 更新审核状态
    approval['status'] = 'approved' if action == 'approve' else 'rejected'
    approval['action'] = action
    approval['updated_at'] = datetime.now().isoformat()
    
    pending_approvals[request_id] = approval
    
    logger.info(f"✅ 飞书回调处理成功: {request_id} - {action}")
    
    return f"""
    <html>
    <head>
        <meta charset="UTF-8">
        <title>审核结果</title>
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; text-align: center; padding: 60px; }}
            .success {{ color: #7ed321; }}
            .reject {{ color: #ff4757; }}
            .icon {{ font-size: 64px; margin-bottom: 20px; }}
        </style>
    </head>
    <body>
        <div class="icon">{'✅' if action == 'approve' else '❌'}</div>
        <h1 class="{action}">{'审核已批准' if action == 'approve' else '审核已拒绝'}</h1>
        <p>请求 ID: {request_id}</p>
        <p>操作已成功提交</p>
        <p style="color: #999; font-size: 14px; margin-top: 20px;">页面将在 3 秒后关闭</p>
        <script>setTimeout(() => window.close(), 3000);</script>
    </body>
    </html>
    """


# GoHumanLoop SDK 状态查询端点
@app.route('/api/v1/humanloop/status', methods=['GET'])
def get_humanloop_status():
    """
    GoHumanLoop SDK 状态查询端点
    SDK 轮询审核状态时调用此端点
    """
    conversation_id = request.args.get('conversation_id')
    request_id = request.args.get('request_id')
    
    if not conversation_id or not request_id:
        return jsonify({"success": False, "error": "缺少必要参数"}), 400
    
    # 查找审核请求
    approval = None
    for appr in pending_approvals.values():
        if appr['request_id'] == request_id:
            approval = appr
            break
    
    if not approval:
        return jsonify({"success": False, "error": "审核请求不存在"}), 404
    
    # GoHumanLoop SDK 期望的状态格式（小写）
    status_map = {
        "pending": "pending",
        "approved": "approved",
        "rejected": "rejected"
    }
    
    return jsonify({
        "success": True,
        "request_id": approval["request_id"],
        "status": status_map.get(approval["status"], "pending"),
        "response": approval.get("response", {}),
        "feedback": approval.get("feedback", {}),
        "responded_by": approval.get("responded_by"),
        "responded_at": approval.get("responded_at"),
        "metadata": approval.get("metadata", {})
    })


# GoHumanLoop SDK 兼容端点
@app.route('/api/humanloop/request', methods=['GET', 'POST'])
def create_approval_sdk():
    """
    GoHumanLoop SDK 兼容的创建审核请求端点
    """
    if request.method == 'GET':
        return get_all_approvals()
    return create_approval()


@app.route('/api/humanloop/request/<request_id>', methods=['GET'])
def get_approval_sdk(request_id):
    """
    GoHumanLoop SDK 兼容的查询审核状态端点
    """
    return get_approval(request_id)


@app.route('/api/humanloop/request/<request_id>/approve', methods=['POST'])
def approve_approval_sdk(request_id):
    """
    GoHumanLoop SDK 兼容的批准端点
    """
    approval = pending_approvals.get(request_id)
    
    if not approval:
        return jsonify({"error": "审核请求不存在"}), 404
    
    if approval['status'] != 'pending':
        return jsonify({"error": "审核请求已处理"}), 400
    
    approval['status'] = 'approved'
    approval['action'] = 'approve'
    approval['updated_at'] = datetime.now().isoformat()
    
    pending_approvals[request_id] = approval
    logger.info(f"✅ 审核请求 {request_id} 已批准")
    
    return jsonify({
        "request_id": request_id,
        "status": "APPROVED",
        "message": "审核已批准"
    })


@app.route('/api/humanloop/request/<request_id>/reject', methods=['POST'])
def reject_approval_sdk(request_id):
    """
    GoHumanLoop SDK 兼容的拒绝端点
    """
    approval = pending_approvals.get(request_id)
    
    if not approval:
        return jsonify({"error": "审核请求不存在"}), 404
    
    if approval['status'] != 'pending':
        return jsonify({"error": "审核请求已处理"}), 400
    
    approval['status'] = 'rejected'
    approval['action'] = 'reject'
    approval['updated_at'] = datetime.now().isoformat()
    
    pending_approvals[request_id] = approval
    logger.info(f"✅ 审核请求 {request_id} 已拒绝")
    
    return jsonify({
        "request_id": request_id,
        "status": "REJECTED",
        "message": "审核已拒绝"
    })


if __name__ == '__main__':
    host = os.environ.get('FLASK_HOST', '0.0.0.0')
    port = int(os.environ.get('FLASK_PORT', 9800))
    
    logger.info(f"🚀 启动 GoHumanLoop 飞书中转服务")
    logger.info(f"📡 服务地址: http://{host}:{port}")
    logger.info(f"🔐 审核中心: http://{host}:{port}/")
    
    app.run(host=host, port=port, debug=True)