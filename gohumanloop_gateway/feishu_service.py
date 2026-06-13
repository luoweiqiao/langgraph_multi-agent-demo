"""
飞书开放平台服务类
负责发送审核通知卡片和处理回调
"""

import os
import requests
import json
import logging
from typing import Dict, Any

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class FeishuService:
    """飞书开放平台服务类"""

    def __init__(self):
        """初始化飞书服务"""
        self.app_id = os.environ.get('FEISHU_APP_ID', '')
        self.app_secret = os.environ.get('FEISHU_APP_SECRET', '')
        self.admin_user_id = os.environ.get('FEISHU_ADMIN_USER_ID', '')
        self.user_id_type = os.environ.get('FEISHU_USER_ID_TYPE', 'open_id')
        self.app_access_token = None
        self.token_expires_at = None

        # 回调 URL 前缀（用于飞书卡片交互按钮）
        self.callback_base_url = os.environ.get('FEISHU_CALLBACK_BASE_URL', 'http://127.0.0.1:9800')

        # API 端点
        self.base_url = "https://open.feishu.cn/open-apis"
        self.auth_url = f"{self.base_url}/auth/v3/tenant_access_token/internal"
        self.message_url = f"{self.base_url}/im/v1/messages"

        if not self.app_id or not self.app_secret:
            logger.warning("⚠️ 飞书应用凭证未配置，消息通知功能将不可用")

    def get_app_access_token(self) -> str:
        """
        获取应用访问令牌

        Returns:
            str: 访问令牌
        """
        import time

        # 检查令牌是否有效
        if self.app_access_token and self.token_expires_at and time.time() < self.token_expires_at:
            return self.app_access_token

        try:
            response = requests.post(
                self.auth_url,
                json={
                    "app_id": self.app_id,
                    "app_secret": self.app_secret
                },
                headers={"Content-Type": "application/json"}
            )

            response.raise_for_status()
            data = response.json()

            if data.get('code') != 0:
                logger.error(f"获取飞书访问令牌失败: {data.get('msg')}")
                raise Exception(f"飞书认证失败: {data.get('msg')}")

            self.app_access_token = data.get('tenant_access_token')
            self.token_expires_at = time.time() + (data.get('expire') - 60)  # 提前60秒过期

            logger.info("✅ 飞书访问令牌获取成功")
            return self.app_access_token

        except Exception as e:
            logger.error(f"❌ 获取飞书访问令牌失败: {e}")
            raise

    def send_card_message(self, user_id: str, card: Dict[str, Any]) -> bool:
        """
        发送卡片消息给指定用户

        Args:
            user_id: 飞书用户 ID
            card: 卡片内容（JSON 格式）

        Returns:
            bool: 是否发送成功
        """
        try:
            token = self.get_app_access_token()

            # 飞书消息 API 格式
            # receive_id_type 指定接收者 ID 类型
            # receive_id 指定接收者 ID
            message = {
                "receive_id": user_id,
                "msg_type": "interactive",
                "content": json.dumps(card)
            }

            url = f"{self.message_url}?receive_id_type={self.user_id_type}"

            response = requests.post(
                url,
                json=message,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json"
                }
            )

            response.raise_for_status()
            data = response.json()

            if data.get('code') != 0:
                logger.error(f"发送飞书卡片失败: {data.get('msg')}")
                logger.error(f"错误详情: {data}")
                return False

            logger.info(f"✅ 飞书卡片发送成功: {user_id}")
            return True

        except Exception as e:
            logger.error(f"❌ 发送飞书卡片异常: {e}")
            return False

    def create_approval_card(self, approval_id: str, tool_calls: list, user_id: str = None) -> Dict[str, Any]:
        """
        创建审核通知卡片

        Args:
            approval_id: 审核请求 ID
            tool_calls: 待审核的工具调用列表
            user_id: 请求用户 ID（可选）

        Returns:
            Dict: 卡片内容
        """
        # 构建工具调用详情
        elements = []
        
        # 请求ID
        elements.append({
            "tag": "div",
            "text": {
                "tag": "plain_text",
                "content": f"请求 ID: {approval_id}"
            }
        })
        
        # 用户ID
        elements.append({
            "tag": "div",
            "text": {
                "tag": "plain_text",
                "content": f"用户 ID: {user_id or '未知'}"
            }
        })
        
        # 分割线
        elements.append({"tag": "hr"})
        
        # 工具调用列表
        elements.append({
            "tag": "div",
            "text": {
                "tag": "plain_text",
                "content": "待执行的工具调用:"
            }
        })
        
        for tool_call in tool_calls:
            tool_name = tool_call.get('name', '未知工具')
            tool_args = tool_call.get('args', {})
            args_text = "\n".join([f"• {key}: {value}" for key, value in tool_args.items()])
            
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "plain_text",
                    "content": f"🔧 {tool_name}\n{args_text}"
                }
            })
        
        # 分割线
        elements.append({"tag": "hr"})
        
        # 提示信息
        elements.append({
            "tag": "div",
            "text": {
                "tag": "plain_text",
                "content": "⚠️ 请谨慎审核，确认操作安全后再批准"
            }
        })
        
        # 操作按钮
        elements.append({
            "tag": "action",
            "layout": "bisected",
            "actions": [
                {
                    "tag": "button",
                    "text": {
                        "tag": "plain_text",
                        "content": "批准"
                    },
                    "type": "primary",
                    "url": f"{self.callback_base_url}/api/feishu/callback/{approval_id}?action=approve"
                },
                {
                    "tag": "button",
                    "text": {
                        "tag": "plain_text",
                        "content": "拒绝"
                    },
                    "type": "default",
                    "url": f"{self.callback_base_url}/api/feishu/callback/{approval_id}?action=reject"
                }
            ]
        })

        # 创建卡片
        card = {
            "config": {
                "wide_screen_mode": True,
                "enable_forward": True
            },
            "header": {
                "title": {
                    "tag": "plain_text",
                    "content": "敏感操作审核请求"
                },
                "template": "red"
            },
            "elements": elements
        }

        return card

    def send_approval_notification(self, approval: Dict[str, Any]) -> bool:
        """
        发送审核通知卡片

        Args:
            approval: 审核请求数据

        Returns:
            bool: 是否发送成功
        """
        card = self.create_approval_card(
            approval_id=approval.get('request_id', ''),
            tool_calls=approval.get('tool_calls', []),
            user_id=approval.get('user_id', '')
        )

        return self.send_card_message(self.admin_user_id, card)