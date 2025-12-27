"""
图片处理工具模块 - 图片保存和处理功能
"""
import os
import base64
import random
import time
import io
from PIL import Image
from flask import request


def save_image_to_server(image_data, session_id, message_index, image_index):
    """保存图片到服务器并返回文件信息（修复多图片支持）"""
    try:
        # 创建图片保存目录
        upload_dir = os.path.join('static', 'uploads', 'chat_images')
        os.makedirs(upload_dir, exist_ok=True)

        # 解析base64图片数据
        if image_data.startswith('data:image/'):
            # 提取图片格式和数据
            header, encoded = image_data.split(',', 1)
            image_format = header.split(';')[0].split('/')[1]
        else:
            print(f"无效的图片数据格式: {image_data[:50]}...")
            return None

        # 生成唯一文件名（添加随机数避免冲突）
        timestamp = int(time.time() * 1000)  # 使用毫秒时间戳
        random_suffix = random.randint(1000, 9999)  # 添加随机后缀
        filename = f"{session_id}_msg{message_index}_img{image_index}_{timestamp}_{random_suffix}.{image_format}"
        filepath = os.path.join(upload_dir, filename)

        # 确保文件名唯一
        counter = 1
        while os.path.exists(filepath):
            filename = f"{session_id}_msg{message_index}_img{image_index}_{timestamp}_{random_suffix}_{counter}.{image_format}"
            filepath = os.path.join(upload_dir, filename)
            counter += 1

        # 保存图片
        try:
            image_bytes = base64.b64decode(encoded)
        except Exception as e:
            print(f"Base64解码失败: {e}")
            return None

        with open(filepath, 'wb') as f:
            f.write(image_bytes)

        print(f"图片保存成功: {filename}")

        # 获取图片尺寸
        try:
            image = Image.open(io.BytesIO(image_bytes))
            width, height = image.size
            dimensions = f"{width}x{height}"
        except Exception as e:
            print(f"获取图片尺寸失败: {e}")
            dimensions = "未知尺寸"

        # 生成访问URL
        try:
            server_url = request.host_url.rstrip('/')
            image_url = f"{server_url}/static/uploads/chat_images/{filename}"
        except:
            # 如果无法获取request.host_url，使用默认
            image_url = f"http://127.0.0.1:5001/static/uploads/chat_images/{filename}"

        return {
            'filename': filename,
            'filepath': filepath,
            'url': image_url,
            'size_bytes': len(image_bytes),
            'size_mb': round(len(image_bytes) / 1024 / 1024, 2),
            'dimensions': dimensions,
            'format': image_format.upper()
        }

    except Exception as e:
        print(f"保存图片失败 (msg:{message_index}, img:{image_index}): {e}")
        import traceback
        traceback.print_exc()
        return None


def process_chat_images(chat_data):
    """处理聊天记录中的图片，保存到服务器（修复多图片支持）"""
    processed_images = []

    try:
        session_id = chat_data.get('id', f'unknown_{int(time.time())}')
        messages = chat_data.get('messages', [])

        print(f"开始处理会话 {session_id} 的图片，共 {len(messages)} 条消息")

        for msg_index, message in enumerate(messages):
            images = message.get('images', [])

            if images and len(images) > 0:
                print(f"消息 {msg_index + 1} 包含 {len(images)} 张图片")

                for img_index, image_data in enumerate(images):
                    try:
                        print(f"处理图片 {img_index + 1}/{len(images)} (消息 {msg_index + 1})")

                        # 验证图片数据
                        if not image_data or not isinstance(image_data, str):
                            print(f"跳过无效图片数据: 消息{msg_index + 1}, 图片{img_index + 1}")
                            continue

                        if not image_data.startswith('data:image/'):
                            print(f"跳过非图片数据: 消息{msg_index + 1}, 图片{img_index + 1}")
                            continue

                        # 保存图片到服务器
                        image_info = save_image_to_server(
                            image_data,
                            session_id,
                            msg_index + 1,  # 从1开始计数
                            img_index + 1  # 从1开始计数
                        )

                        if image_info:
                            processed_images.append({
                                'message_index': msg_index + 1,
                                'image_index': img_index + 1,
                                'info': image_info,
                                'timestamp': message.get('timestamp', '未知时间'),
                                'message_preview': (message.get('message', '') or '')[:50] + (
                                    '...' if len(message.get('message', '') or '') > 50 else '')
                            })
                            print(f"图片处理成功: {image_info['filename']}")
                        else:
                            print(f"图片处理失败: 消息{msg_index + 1}, 图片{img_index + 1}")

                    except Exception as e:
                        print(f"处理单个图片时出错 (消息{msg_index + 1}, 图片{img_index + 1}): {e}")
                        import traceback
                        traceback.print_exc()
                        continue

        print(f"图片处理完成，成功处理 {len(processed_images)} 张图片")
        return processed_images

    except Exception as e:
        print(f"处理聊天图片时出错: {e}")
        import traceback
        traceback.print_exc()
        return []
