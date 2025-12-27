"""
聊天路由模块 - 聊天页面、问题上传
"""
import os
from flask import Blueprint, request, jsonify, session, redirect, render_template, send_from_directory
from utils.image_utils import process_chat_images
from utils.email_utils import send_issue_report_email

# 创建蓝图
chat_bp = Blueprint('chat', __name__)


@chat_bp.route('/chat')
def chat():
    """聊天页面"""
    if 'user_id' not in session:
        return redirect('/')
    return render_template('chat.html')


@chat_bp.route('/upload-chat-issue', methods=['POST'])
def upload_chat_issue():
    """处理用户上传的聊天问题报告（支持图片保存）"""
    print("=== 开始处理上传请求 ===")

    if 'user_id' not in session:
        print("用户未登录")
        return jsonify({'error': '未登录'}), 401

    try:
        print("开始解析JSON数据...")
        data = request.get_json()
        print("JSON解析成功")

        chat_data = data.get('chatData')
        print(f"获取到chatData，消息数量: {len(chat_data.get('messages', []))}")

        # 统计图片数量
        total_images = 0
        for i, msg in enumerate(chat_data.get('messages', [])):
            img_count = len(msg.get('images', []))
            if img_count > 0:
                print(f"消息 {i + 1} 包含 {img_count} 张图片")
                total_images += img_count

        print(f"总图片数量: {total_images}")

        user_email = session.get('user_email')
        print(f"用户邮箱: {user_email}")

        if not chat_data:
            return jsonify({'error': '没有聊天数据'}), 400

        print("跳过数据库保存，直接发送邮件...")

        # 处理图片
        print("开始处理图片...")
        processed_images = process_chat_images(chat_data)
        print(f"图片处理完成，共 {len(processed_images)} 张")

        # 发送邮件通知（包含图片处理）
        print("开始发送邮件...")
        email_success = send_issue_report_email(user_email, chat_data, processed_images)
        print(f"邮件发送结果: {email_success}")

        if email_success:
            return jsonify({'message': f'问题报告已成功上传，包含{total_images}张图片！'})
        else:
            return jsonify({'message': '邮件发送失败'})

    except Exception as e:
        print(f"=== 上传过程出错 ===")
        print(f"错误信息: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': '服务器错误'}), 500


@chat_bp.route('/static/uploads/chat_images/<filename>')
def uploaded_file(filename):
    """提供上传图片的访问"""
    upload_dir = os.path.join('static', 'uploads', 'chat_images')
    return send_from_directory(upload_dir, filename)
