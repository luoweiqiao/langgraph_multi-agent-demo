"""
飞书服务测试脚本
用于测试飞书开放平台的各项功能
"""

import os
import sys
import json
import requests
import time

# 确保从当前目录导入
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ============================================
# 硬编码的飞书配置（请替换为您的实际配置）
# ============================================

FEISHU_APP_ID = "cli_aaa17c23157a5be9"
FEISHU_APP_SECRET = "4fJQLdR60OoWYn1AAK9CEbpI6VHtgqWc"
FEISHU_ADMIN_USER_ID = "ou_71bea5b62540f121b2914f5f157084fc"
FEISHU_USER_ID_TYPE = "open_id"
FEISHU_CALLBACK_BASE_URL = "http://127.0.0.1:9800"


class FeishuTest:
    """飞书服务测试类"""

    def __init__(self):
        self.base_url = "https://open.feishu.cn/open-apis"
        self.auth_url = f"{self.base_url}/auth/v3/tenant_access_token/internal"
        self.message_url = f"{self.base_url}/im/v1/messages"
        self.app_access_token = None

    def print_step(self, step_name):
        """打印测试步骤"""
        print(f"\n{'='*50}")
        print(f"📝 {step_name}")
        print('='*50)

    def test_get_token(self):
        """测试1: 获取访问令牌"""
        self.print_step("测试1: 获取飞书访问令牌")

        try:
            response = requests.post(
                self.auth_url,
                json={
                    "app_id": FEISHU_APP_ID,
                    "app_secret": FEISHU_APP_SECRET
                },
                headers={"Content-Type": "application/json"},
                timeout=10
            )

            print(f"状态码: {response.status_code}")
            print(f"响应内容: {response.text}")

            data = response.json()

            if data.get('code') == 0:
                self.app_access_token = data.get('tenant_access_token')
                print(f"\n✅ 获取令牌成功!")
                print(f"Token: {self.app_access_token[:20]}...")
                return True
            else:
                print(f"\n❌ 获取令牌失败: {data.get('msg')}")
                return False

        except Exception as e:
            print(f"\n❌ 请求异常: {e}")
            return False

    def test_send_text_message(self):
        """测试2: 发送文本消息"""
        self.print_step("测试2: 发送文本消息")

        if not self.app_access_token:
            print("❌ 未获取到访问令牌，跳过此测试")
            return False

        try:
            message = {
                "receive_id": FEISHU_ADMIN_USER_ID,
                "msg_type": "text",
                "content": json.dumps({
                    "text": "🧪 这是一条测试消息\n来自 GoHumanLoop 飞书中转服务\n时间: " + time.strftime("%Y-%m-%d %H:%M:%S")
                })
            }

            url = f"{self.message_url}?receive_id_type={FEISHU_USER_ID_TYPE}"

            response = requests.post(
                url,
                json=message,
                headers={
                    "Authorization": f"Bearer {self.app_access_token}",
                    "Content-Type": "application/json"
                },
                timeout=10
            )

            print(f"状态码: {response.status_code}")
            print(f"响应内容: {response.text}")

            data = response.json()

            if data.get('code') == 0:
                print(f"\n✅ 文本消息发送成功!")
                return True
            else:
                print(f"\n❌ 发送失败: {data.get('msg')}")
                return False

        except Exception as e:
            print(f"\n❌ 请求异常: {e}")
            return False

    def test_send_card_message(self):
        """测试3: 发送卡片消息"""
        self.print_step("测试3: 发送卡片消息")

        if not self.app_access_token:
            print("❌ 未获取到访问令牌，跳过此测试")
            return False

        try:
            # 构建测试卡片 (飞书官方 1.0 格式，兼容性更好)
            card = {
                "config": {
                    "wide_screen_mode": True
                },
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": "测试卡片"
                    },
                    "template": "blue"
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "tag": "plain_text",
                            "content": "测试消息"
                        }
                    },
                    {
                        "tag": "action",
                        "layout": "center",
                        "actions": [
                            {
                                "tag": "button",
                                "text": {
                                    "tag": "plain_text",
                                    "content": "点击"
                                },
                                "type": "primary",
                                "url": f"{FEISHU_CALLBACK_BASE_URL}/test"
                            }
                        ]
                    }
                ]
            }

            message = {
                "receive_id": FEISHU_ADMIN_USER_ID,
                "msg_type": "interactive",
                "content": json.dumps(card)
            }

            # 打印调试信息
            print(f"发送的卡片内容:")
            print(json.dumps(card, indent=2, ensure_ascii=False))
            print(f"\n发送的消息内容:")
            print(json.dumps(message, indent=2, ensure_ascii=False))

            url = f"{self.message_url}?receive_id_type={FEISHU_USER_ID_TYPE}"

            response = requests.post(
                url,
                json=message,
                headers={
                    "Authorization": f"Bearer {self.app_access_token}",
                    "Content-Type": "application/json"
                },
                timeout=10
            )

            print(f"\n状态码: {response.status_code}")
            print(f"响应内容: {response.text}")

            data = response.json()

            if data.get('code') == 0:
                print(f"\n✅ 卡片消息发送成功!")
                return True
            else:
                print(f"\n❌ 发送失败: {data.get('msg')}")
                return False

        except Exception as e:
            print(f"\n❌ 请求异常: {e}")
            return False

    def test_send_approval_card(self):
        """测试4: 发送审核通知卡片"""
        self.print_step("测试4: 发送审核通知卡片")

        if not self.app_access_token:
            print("❌ 未获取到访问令牌，跳过此测试")
            return False

        try:
            approval_id = f"test-{int(time.time())}"

            # 构建审核通知卡片 (飞书官方 1.0 格式，兼容性更好)
            card = {
                "config": {
                    "wide_screen_mode": True
                },
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": "审核请求"
                    },
                    "template": "red"
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "tag": "plain_text",
                            "content": f"请求ID: {approval_id}"
                        }
                    },
                    {
                        "tag": "div",
                        "text": {
                            "tag": "plain_text",
                            "content": "用户ID: test-user-001"
                        }
                    },
                    {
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
                                "url": f"{FEISHU_CALLBACK_BASE_URL}/api/feishu/callback/{approval_id}?action=approve"
                            },
                            {
                                "tag": "button",
                                "text": {
                                    "tag": "plain_text",
                                    "content": "拒绝"
                                },
                                "type": "default",
                                "url": f"{FEISHU_CALLBACK_BASE_URL}/api/feishu/callback/{approval_id}?action=reject"
                            }
                        ]
                    }
                ]
            }

            message = {
                "receive_id": FEISHU_ADMIN_USER_ID,
                "msg_type": "interactive",
                "content": json.dumps(card)
            }

            url = f"{self.message_url}?receive_id_type={FEISHU_USER_ID_TYPE}"

            response = requests.post(
                url,
                json=message,
                headers={
                    "Authorization": f"Bearer {self.app_access_token}",
                    "Content-Type": "application/json"
                },
                timeout=10
            )

            print(f"状态码: {response.status_code}")
            print(f"响应内容: {response.text}")

            data = response.json()

            if data.get('code') == 0:
                print(f"\n✅ 审核通知卡片发送成功!")
                print(f"卡片将发送给用户: {FEISHU_ADMIN_USER_ID}")
                return True
            else:
                print(f"\n❌ 发送失败: {data.get('msg')}")
                return False

        except Exception as e:
            print(f"\n❌ 请求异常: {e}")
            return False

    def run_all_tests(self):
        """运行所有测试"""
        print("\n" + "="*60)
        print("🚀 开始飞书服务测试")
        print("="*60)

        results = []

        # 测试1: 获取令牌
        results.append(("获取访问令牌", self.test_get_token()))

        # 测试2: 发送文本消息
        results.append(("发送文本消息", self.test_send_text_message()))

        # 测试3: 发送卡片消息
        results.append(("发送卡片消息", self.test_send_card_message()))

        # 测试4: 发送审核通知卡片
        results.append(("发送审核通知卡片", self.test_send_approval_card()))

        # 打印测试结果汇总
        print("\n" + "="*60)
        print("📊 测试结果汇总")
        print("="*60)

        for name, result in results:
            status = "✅ 通过" if result else "❌ 失败"
            print(f"{status} - {name}")

        passed = sum(1 for _, r in results if r)
        total = len(results)

        print(f"\n总计: {passed}/{total} 项测试通过")

        if passed == total:
            print("\n🎉 所有测试通过！飞书集成功能正常。")
        else:
            print("\n⚠️ 部分测试失败，请检查配置和网络连接。")


if __name__ == "__main__":
    tester = FeishuTest()
    tester.run_all_tests()
