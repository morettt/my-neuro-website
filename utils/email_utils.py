"""
邮件发送工具模块 - 验证码、问题报告、数据集邮件
"""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from config import SMTP_CONFIG, DEVELOPER_EMAIL


def send_email(to_email, code):
    """发送验证码邮件"""
    try:
        subject = "注册验证码"
        body = f"""
        <html>
        <body>
            <h2>欢迎注册肥牛AI聊天！</h2>
            <p>您的验证码是：<strong style="color: #007bff; font-size: 24px;">{code}</strong></p>
            <p>验证码5分钟内有效，请勿泄露给他人。</p>
        </body>
        </html>
        """

        msg = MIMEMultipart()
        msg['From'] = SMTP_CONFIG['username']
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'html', 'utf-8'))

        server = smtplib.SMTP(SMTP_CONFIG['server'], SMTP_CONFIG['port'])
        server.starttls()
        server.login(SMTP_CONFIG['username'], SMTP_CONFIG['password'])
        server.send_message(msg)
        server.quit()

        return True
    except Exception as e:
        print(f"发送邮件失败: {e}")
        return False


def send_issue_report_email(user_email, chat_data, processed_images):
    """发送问题报告邮件给开发者（图片链接嵌入对话记录）"""
    try:
        print(f"开始处理用户 {user_email} 的问题报告")

        # 建立图片索引映射 {消息索引: [图片信息列表]}
        image_map = {}
        for img in processed_images:
            msg_idx = img['message_index']
            if msg_idx not in image_map:
                image_map[msg_idx] = []
            image_map[msg_idx].append(img)

        subject = f"肥牛AI客服 - 用户问题报告 ({user_email})"

        # 格式化聊天记录（图片链接嵌入到对应消息中）
        chat_messages = ""
        for i, msg in enumerate(chat_data.get('messages', []), 1):
            message_type = "用户" if "user-message" in msg.get('className', '') else "肥牛AI"
            content = (msg.get('message', '') or '').replace('<br>', '\n')

            # 基本消息信息
            chat_messages += f"\n{i}. {message_type}: {content}\n"

            # 如果该消息有图片，在消息后面直接添加图片链接
            if i in image_map:
                images_in_msg = image_map[i]
                chat_messages += f"   📸 包含 {len(images_in_msg)} 张图片：\n"

                for img in images_in_msg:
                    chat_messages += f"      • 图片 {img['image_index']}: {img['info']['url']}\n"
                    chat_messages += f"        (尺寸: {img['info']['dimensions']}, 大小: {img['info']['size_mb']}MB, 格式: {img['info']['format']})\n"

        # 生成图片统计信息
        total_images = len(processed_images)
        images_summary = ""
        if total_images > 0:
            images_summary = f"""
            <div style="background: #e0f2fe; border: 1px solid #0277bd; border-radius: 8px; padding: 15px; margin: 15px 0;">
                <h4 style="color: #0277bd; margin: 0 0 10px 0;">📊 图片统计</h4>
                <p style="margin: 0; color: #01579b;">
                    本次对话共包含 <strong>{total_images}</strong> 张图片，已全部保存并生成访问链接。
                    图片链接已嵌入到下方对应的对话记录中，点击即可查看。
                </p>
            </div>
            """
        else:
            images_summary = """
            <div style="background: #f5f5f5; border: 1px solid #ddd; border-radius: 8px; padding: 15px; margin: 15px 0;">
                <p style="margin: 0; color: #666; font-style: italic;">此对话不包含图片</p>
            </div>
            """

        body = f"""
        <html>
        <head>
            <style>
                body {{ font-family: 'Segoe UI', Arial, sans-serif; line-height: 1.6; color: #333; max-width: 900px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 25px; border-radius: 12px; margin-bottom: 20px; }}
                .info-card {{ background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 20px; margin-bottom: 20px; }}
                .chat-record {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 20px; }}
                .chat-content {{
                    background: white;
                    padding: 20px;
                    border-radius: 8px;
                    border: 1px solid #e2e8f0;
                    white-space: pre-wrap;
                    font-family: 'Courier New', monospace;
                    line-height: 1.8;
                    overflow-x: auto;
                }}
                .footer {{ background: #fef3c7; border: 1px solid #fcd34d; border-radius: 8px; padding: 15px; margin-top: 20px; }}
                table {{ width: 100%; border-collapse: collapse; }}
                td {{ padding: 10px; border-bottom: 1px solid #f1f5f9; }}
                .label {{ font-weight: bold; width: 120px; }}
                h2 {{ margin: 0; font-size: 24px; }}
                h3 {{ color: #4f46e5; margin-top: 0; }}
                h4 {{ margin: 0 0 10px 0; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h2>🐮 肥牛AI客服 - 用户问题报告</h2>
            </div>

            <div class="info-card">
                <h3>📋 基本信息</h3>
                <table>
                    <tr><td class="label">用户邮箱：</td><td>{user_email}</td></tr>
                    <tr><td class="label">会话标题：</td><td>{chat_data.get('title', '未知')}</td></tr>
                    <tr><td class="label">提交时间：</td><td>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</td></tr>
                    <tr><td class="label">总消息数：</td><td>{len(chat_data.get('messages', []))}</td></tr>
                    <tr><td class="label">包含图片：</td><td style="font-weight: bold; color: #dc2626;">{total_images}张</td></tr>
                </table>
            </div>

            {images_summary}

            <div class="chat-record">
                <h3>📝 完整对话记录（含图片链接）</h3>
                <div class="chat-content">{chat_messages}</div>
            </div>

            <div class="footer">
                <p style="margin: 0; color: #92400e; font-style: italic;">
                    <strong>💡 说明：</strong>该用户反馈肥牛AI无法解决当前问题，请查看对话记录并优化AI的回复能力。
                    图片链接已直接嵌入到对应的消息中，点击链接即可查看完整图片内容。
                </p>
            </div>
        </body>
        </html>
        """

        msg = MIMEMultipart()
        msg['From'] = SMTP_CONFIG['username']
        msg['To'] = DEVELOPER_EMAIL
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'html', 'utf-8'))

        server = smtplib.SMTP(SMTP_CONFIG['server'], SMTP_CONFIG['port'])
        server.starttls()
        server.login(SMTP_CONFIG['username'], SMTP_CONFIG['password'])
        server.send_message(msg)
        server.quit()

        print(f"问题报告邮件发送成功！用户: {user_email}, 图片: {total_images}张")
        return True

    except Exception as e:
        print(f"发送问题报告邮件失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def send_dataset_email(labeled_data, total_count, completed_count):
    """发送数据集标注结果邮件"""
    try:
        completion_rate = round((completed_count / total_count) * 100) if total_count > 0 else 0

        subject = f"数据集标注结果 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

        body = f"""
        <html>
        <head>
            <style>
                body {{ font-family: 'Segoe UI', Arial, sans-serif; line-height: 1.6; color: #333; max-width: 800px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; text-align: center; }}
                .stats {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 20px; margin-bottom: 20px; }}
                .data-content {{ background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 20px; }}
                .stats-table {{ width: 100%; border-collapse: collapse; }}
                .stats-table td {{ padding: 10px; border-bottom: 1px solid #f1f5f9; }}
                .label {{ font-weight: bold; width: 120px; }}
                .data-text {{
                    background: #f8fafc;
                    padding: 15px;
                    border-radius: 5px;
                    white-space: pre-wrap;
                    font-family: 'Courier New', monospace;
                    font-size: 14px;
                    max-height: 400px;
                    overflow-y: auto;
                    border: 1px solid #e2e8f0;
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <h2>🏷️ 数据集标注结果</h2>
                <p>来自数据标注工具</p>
            </div>

            <div class="stats">
                <h3>📊 标注统计</h3>
                <table class="stats-table">
                    <tr><td class="label">总数据量：</td><td>{total_count} 条</td></tr>
                    <tr><td class="label">已完成：</td><td>{completed_count} 条</td></tr>
                    <tr><td class="label">完成率：</td><td style="font-weight: bold; color: #38a169;">{completion_rate}%</td></tr>
                    <tr><td class="label">提交时间：</td><td>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</td></tr>
                </table>
            </div>

            <div class="data-content">
                <h3>📝 标注数据</h3>
                <div class="data-text">{labeled_data}</div>
            </div>

            <div style="background: #fff3cd; border: 1px solid #ffeaa7; border-radius: 8px; padding: 15px; margin-top: 20px;">
                <p style="margin: 0; color: #856404; font-style: italic;">
                    <strong>💡 说明：</strong>数据格式为"文本 + 两位标签"，第一位表示是否需要视觉，第二位表示是否真情实感/记录。
                </p>
            </div>
        </body>
        </html>
        """

        msg = MIMEMultipart()
        msg['From'] = SMTP_CONFIG['username']
        msg['To'] = DEVELOPER_EMAIL
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'html', 'utf-8'))

        server = smtplib.SMTP(SMTP_CONFIG['server'], SMTP_CONFIG['port'])
        server.starttls()
        server.login(SMTP_CONFIG['username'], SMTP_CONFIG['password'])
        server.send_message(msg)
        server.quit()

        print(f"数据集标注邮件发送成功！数据量: {total_count}, 完成: {completed_count}")
        return True

    except Exception as e:
        print(f"发送数据集标注邮件失败: {e}")
        return False
