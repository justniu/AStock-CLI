# -*- coding: utf-8 -*-
import requests
import json
import time
import hmac
import hashlib
import base64
import urllib.parse

class Notifier:
    def __init__(self, config):
        self.config = config

    def send(self, title, content):
        """发送通知到所有启用的渠道"""
        push_config = self.config.get('push', {})
        
        # PushPlus
        if push_config.get('pushplus', {}).get('enabled'):
            self.send_pushplus(title, content, push_config['pushplus'])
            
        # 钉钉
        if push_config.get('dingtalk', {}).get('enabled'):
            self.send_dingtalk(title, content, push_config['dingtalk'])
            
        # 飞书
        if push_config.get('feishu', {}).get('enabled'):
            self.send_feishu(title, content, push_config['feishu'])
            
        # 企业微信
        if push_config.get('wecom', {}).get('enabled'):
            self.send_wecom(title, content, push_config['wecom'])

    def send_pushplus(self, title, content, config):
        try:
            url = 'http://www.pushplus.plus/send'
            params = {
                'token': config.get('token'),
                'title': title,
                'content': content,
                'template': 'html'
            }
            requests.get(url, params=params)
        except Exception as e:
            print(f"[error] PushPlus send failed: {e}")

    def send_dingtalk(self, title, content, config):
        try:
            access_token = config.get('access_token')
            secret = config.get('secret')
            
            if not access_token:
                return

            timestamp = str(round(time.time() * 1000))
            url = f'https://oapi.dingtalk.com/robot/send?access_token={access_token}'

            if secret and secret != "YOUR_SECRET":
                secret_enc = secret.encode('utf-8')
                string_to_sign = '{}\n{}'.format(timestamp, secret)
                string_to_sign_enc = string_to_sign.encode('utf-8')
                hmac_code = hmac.new(secret_enc, string_to_sign_enc, digestmod=hashlib.sha256).digest()
                sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
                url = f'{url}&timestamp={timestamp}&sign={sign}'

            # 钉钉支持 markdown
            processed_content = content.replace('<br>', '\n\n').replace('<b>', '**').replace('</b>', '**').replace('<font color=red>', '').replace('<font color=green>', '').replace('</font>', '')
            data = {
                "msgtype": "markdown",
                "markdown": {
                    "title": title,
                    "text": f"## {title}\n\n{processed_content}" 
                }
            }
            requests.post(url, json=data)
        except Exception as e:
            print(f"[error] DingTalk send failed: {e}")

    def send_feishu(self, title, content, config):
        try:
            webhook = config.get('webhook')
            if not webhook:
                return

            # 飞书富文本稍微复杂，这里用简单的 text 或者 post
            # 为了兼容 HTML 格式，最好转成纯文本或者简单的格式
            # 这里简单做一下 HTML 标签清理适配
            text_content = content.replace('<br>', '\n').replace('<b>', '').replace('</b>', '').replace('<font color=red>', '').replace('<font color=green>', '').replace('</font>', '')
            
            data = {
                "msg_type": "text",
                "content": {
                    "text": f"{title}\n\n{text_content}"
                }
            }
            requests.post(webhook, json=data)
        except Exception as e:
            print(f"[error] Feishu send failed: {e}")

    def send_wecom(self, title, content, config):
        try:
            webhook = config.get('webhook')
            if not webhook:
                return

            # 企业微信也支持 markdown
            processed_content = content.replace('<br>', '\n').replace('<b>', '**').replace('</b>', '**').replace('<font color=red>', '<font color=\"warning\">').replace('<font color=green>', '<font color=\"info\">').replace('</font>', '</font>')
            text_content = f"## {title}\n\n{processed_content}"
            
            data = {
                "msgtype": "markdown",
                "markdown": {
                    "content": text_content
                }
            }
            requests.post(webhook, json=data)
        except Exception as e:
            print(f"[error] WeCom send failed: {e}")
