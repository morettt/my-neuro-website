"""
PPT广场路由
"""
from flask import Blueprint, request, jsonify, render_template, session, send_file
import os
import json
from datetime import datetime
from werkzeug.utils import secure_filename

ppt_bp = Blueprint('ppt', __name__)

# PPT数据存储文件
PPT_DATA_FILE = 'ppts_data.json'
PPT_UPLOAD_FOLDER = 'uploads/ppts'

# 管理员账号
ADMIN_EMAIL = '1010277101@qq.com'

# 确保上传文件夹存在
os.makedirs(PPT_UPLOAD_FOLDER, exist_ok=True)


def load_ppts_data():
    """加载PPT数据"""
    if os.path.exists(PPT_DATA_FILE):
        with open(PPT_DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []


def save_ppts_data(data):
    """保存PPT数据"""
    with open(PPT_DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


@ppt_bp.route('/api/upload-ppt', methods=['POST'])
def upload_ppt():
    """上传PPT"""
    try:
        # 检查登录
        if 'user_id' not in session:
            return jsonify({'success': False, 'error': '请先登录'}), 401

        # 检查文件
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '没有选择文件'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': '文件名为空'}), 400

        if not file.filename.endswith('.pptx'):
            return jsonify({'success': False, 'error': '只支持.pptx格式文件'}), 400

        # 获取表单数据
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()

        if not title:
            return jsonify({'success': False, 'error': '请填写PPT标题'}), 400

        # 生成唯一文件名
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        filename = secure_filename(f"{timestamp}_{file.filename}")
        filepath = os.path.join(PPT_UPLOAD_FOLDER, filename)

        # 保存文件
        file.save(filepath)

        # 加载现有数据
        ppts_data = load_ppts_data()

        # 生成新ID
        new_id = max([ppt['id'] for ppt in ppts_data], default=0) + 1

        # 添加新PPT记录
        ppts_data.append({
            'id': new_id,
            'title': title,
            'description': description,
            'filename': filename,
            'uploader_email': session.get('user_email', '未知用户'),
            'upload_time': datetime.now().strftime('%Y-%m-%d %H:%M')
        })

        # 保存数据
        save_ppts_data(ppts_data)

        return jsonify({'success': True, 'message': 'PPT上传成功'})

    except Exception as e:
        print(f"上传PPT错误: {str(e)}")
        return jsonify({'success': False, 'error': f'上传失败: {str(e)}'}), 500


@ppt_bp.route('/api/get-ppts', methods=['GET'])
def get_ppts():
    """获取PPT列表"""
    try:
        ppts_data = load_ppts_data()
        user_email = session.get('user_email', '')

        # 权限过滤：
        # 1. 管理员上传的PPT - 所有人都能看见
        # 2. 普通用户上传的PPT - 只有自己能看见
        filtered_ppts = []
        for ppt in ppts_data:
            uploader = ppt.get('uploader_email', '')
            # 如果是管理员上传的,所有人都能看见
            if uploader == ADMIN_EMAIL:
                filtered_ppts.append(ppt)
            # 如果是当前用户自己上传的,能看见
            elif uploader == user_email:
                filtered_ppts.append(ppt)
            # 其他情况(别人上传的普通用户PPT),看不见

        # 按时间倒序
        filtered_ppts.sort(key=lambda x: x.get('upload_time', ''), reverse=True)

        # 标记当前用户是否为所有者，以及是否是私密PPT
        for ppt in filtered_ppts:
            ppt['is_owner'] = (ppt.get('uploader_email') == user_email)
            # 普通用户上传的PPT标记为私密
            ppt['is_private'] = (ppt.get('uploader_email') != ADMIN_EMAIL)

        return jsonify({'success': True, 'ppts': filtered_ppts})
    except Exception as e:
        print(f"获取PPT列表错误: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500


@ppt_bp.route('/ppt-viewer/<int:ppt_id>')
def ppt_viewer(ppt_id):
    """PPT查看器页面"""
    try:
        ppts_data = load_ppts_data()
        ppt = next((p for p in ppts_data if p['id'] == ppt_id), None)

        if not ppt:
            return "PPT不存在", 404

        return render_template('ppt_viewer.html',
                             ppt_id=ppt_id,
                             ppt_title=ppt['title'])
    except Exception as e:
        print(f"打开PPT查看器错误: {str(e)}")
        return f"错误: {str(e)}", 500


@ppt_bp.route('/api/get-ppt-file/<int:ppt_id>')
def get_ppt_file(ppt_id):
    """获取PPT文件"""
    try:
        ppts_data = load_ppts_data()
        ppt = next((p for p in ppts_data if p['id'] == ppt_id), None)

        if not ppt:
            return "PPT不存在", 404

        filepath = os.path.join(PPT_UPLOAD_FOLDER, ppt['filename'])

        if not os.path.exists(filepath):
            return "文件不存在", 404

        return send_file(filepath, mimetype='application/vnd.openxmlformats-officedocument.presentationml.presentation')

    except Exception as e:
        print(f"获取PPT文件错误: {str(e)}")
        return f"错误: {str(e)}", 500


@ppt_bp.route('/api/update-ppt/<int:ppt_id>', methods=['PUT'])
def update_ppt(ppt_id):
    """更新PPT信息"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    try:
        data = request.get_json()
        user_email = session.get('user_email', '')

        ppts_data = load_ppts_data()

        # 查找并更新
        for ppt in ppts_data:
            if ppt['id'] == ppt_id:
                if ppt.get('uploader_email') != user_email:
                    return jsonify({'error': '只能编辑自己的PPT'}), 403
                ppt['title'] = data.get('title', ppt['title']).strip()
                ppt['description'] = data.get('description', ppt['description']).strip()
                break
        else:
            return jsonify({'error': 'PPT不存在'}), 404

        save_ppts_data(ppts_data)

        return jsonify({'success': True, 'message': '更新成功'})

    except Exception as e:
        print(f"更新PPT错误: {e}")
        return jsonify({'error': f'更新失败: {str(e)}'}), 500


@ppt_bp.route('/api/delete-ppt/<int:ppt_id>', methods=['DELETE'])
def delete_ppt(ppt_id):
    """删除PPT"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    try:
        user_email = session.get('user_email', '')

        ppts_data = load_ppts_data()

        # 查找并删除
        for i, ppt in enumerate(ppts_data):
            if ppt['id'] == ppt_id:
                if ppt.get('uploader_email') != user_email:
                    return jsonify({'error': '只能删除自己的PPT'}), 403

                # 删除文件
                filepath = os.path.join(PPT_UPLOAD_FOLDER, ppt['filename'])
                if os.path.exists(filepath):
                    os.remove(filepath)

                # 删除数据记录
                ppts_data.pop(i)
                break
        else:
            return jsonify({'error': 'PPT不存在'}), 404

        save_ppts_data(ppts_data)

        return jsonify({'success': True, 'message': '删除成功'})

    except Exception as e:
        print(f"删除PPT错误: {e}")
        return jsonify({'error': f'删除失败: {str(e)}'}), 500
