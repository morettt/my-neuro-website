"""
认证路由模块 - 登录、注册、验证码发送、API Key管理
"""
from flask import Blueprint, request, jsonify, session, redirect, render_template, abort, send_from_directory, send_file
import bcrypt
import time
import secrets
import json
import os
import re
import requests
from datetime import datetime
from werkzeug.utils import secure_filename
from models.database import get_db_connection
from utils.validators import validate_email, generate_code
from utils.email_utils import send_email
from config import CODE_EXPIRY_SECONDS, CODE_RESEND_INTERVAL

# 导入markdown库
try:
    import markdown
    from markdown.extensions.fenced_code import FencedCodeExtension
    from markdown.extensions.tables import TableExtension
    from markdown.extensions.toc import TocExtension
    MARKDOWN_AVAILABLE = True
    print("✓ Markdown库已加载成功")
except ImportError:
    MARKDOWN_AVAILABLE = False
    print("⚠️  警告: markdown库未安装，文档功能将受限")

# 创建蓝图
auth_bp = Blueprint('auth', __name__)

# 内存存储验证码
email_code_store = {}

def generate_api_key(user_email: str) -> str:
    """生成API Key（与九九归一API格式一致）"""
    return f"sk-{secrets.token_urlsafe(32)}"


@auth_bp.route('/')
def index():
    """首页 - 新的导航首页"""
    return render_template('index.html')


@auth_bp.route('/login')
def login_page():
    """登录页面"""
    if 'user_id' in session:
        return redirect('/chat')
    return render_template('login.html')


@auth_bp.route('/check-login')
def check_login():
    """检查登录状态API"""
    if 'user_id' in session:
        return jsonify({
            'logged_in': True,
            'email': session.get('user_nickname', session.get('user_email', ''))
        })
    return jsonify({'logged_in': False})


@auth_bp.route('/send-code', methods=['POST'])
def send_code():
    """发送验证码"""
    data = request.get_json()
    email = data.get('email')

    if not validate_email(email):
        return jsonify({'error': '邮箱格式不正确'}), 400

    current_time = time.time()
    last_sent = email_code_store.get(f"{email}_time")

    if last_sent and current_time - last_sent < CODE_RESEND_INTERVAL:
        return jsonify({'error': '请稍后再试'}), 429

    try:
        code = generate_code()
        success = send_email(email, code)

        if success:
            email_code_store[email] = {
                'code': code,
                'time': current_time,
                'expires': current_time + CODE_EXPIRY_SECONDS
            }
            email_code_store[f"{email}_time"] = current_time

            return jsonify({'message': '验证码已发送'})
        else:
            return jsonify({'error': '发送失败'}), 500
    except Exception as e:
        return jsonify({'error': '服务器错误'}), 500


@auth_bp.route('/register', methods=['POST'])
def register():
    """用户注册"""
    data = request.get_json()
    nickname = data.get('nickname', '').strip()  # 获取昵称
    email = data.get('email')
    code = data.get('code')
    password = data.get('password')

    if not nickname or not validate_email(email) or not code or len(password) < 6:
        return jsonify({'error': '参数错误，昵称、邮箱、验证码和密码均为必填'}), 400

    try:
        # 验证码校验
        stored_data = email_code_store.get(email)
        current_time = time.time()

        if (not stored_data or stored_data['code'] != code or current_time > stored_data['expires']):
            return jsonify({'error': '验证码错误或已过期'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # 检查用户是否已存在
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            return jsonify({'error': '该邮箱已注册'}), 400

        # 密码加密并插入用户
        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

        cursor.execute("INSERT INTO users (email, password, nickname, created_at) VALUES (%s, %s, %s, %s)",
                      (email, hashed_password, nickname, datetime.now()))
        conn.commit()

        # 清除验证码
        email_code_store.pop(email, None)
        email_code_store.pop(f"{email}_time", None)

        cursor.close()
        conn.close()

        return jsonify({'message': '注册成功！'})
    except Exception as e:
        return jsonify({'error': '服务器错误'}), 500


@auth_bp.route('/login', methods=['POST'])
def login():
    """用户登录"""
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT id, email, password, nickname FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()

        if not user or not bcrypt.checkpw(password.encode('utf-8'), user[2].encode('utf-8')):
            return jsonify({'error': '邮箱或密码错误'}), 400

        # 设置session
        session['user_id'] = user[0]
        session['user_email'] = user[1]
        # 如果用户有昵称就用昵称，没有就用邮箱（兼容老用户）
        session['user_nickname'] = user[3] if user[3] else user[1]

        cursor.close()
        conn.close()

        return jsonify({'message': '登录成功'})
    except Exception as e:
        return jsonify({'error': '服务器错误'}), 500


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """退出登录"""
    session.clear()
    return jsonify({'message': '已退出登录'})


@auth_bp.route('/update-nickname', methods=['POST'])
def update_nickname():
    """修改用户昵称"""
    # 检查登录状态
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    data = request.get_json()
    nickname = data.get('nickname', '').strip()

    # 验证昵称
    if not nickname:
        return jsonify({'error': '昵称不能为空'}), 400

    if len(nickname) > 20:
        return jsonify({'error': '昵称长度不能超过20个字符'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 更新数据库中的昵称
        cursor.execute(
            "UPDATE users SET nickname = %s WHERE id = %s",
            (nickname, session['user_id'])
        )
        conn.commit()

        # 更新session中的昵称
        session['user_nickname'] = nickname

        cursor.close()
        conn.close()

        return jsonify({'message': '昵称修改成功', 'nickname': nickname})

    except Exception as e:
        print(f"修改昵称失败: {e}")
        return jsonify({'error': '修改昵称失败，请稍后再试'}), 500


@auth_bp.route('/tools')
def tools_page():
    """工具广场页面"""
    return render_template('tools.html')


@auth_bp.route('/api-keys')
def api_keys_page():
    """肥牛API密钥页面"""
    return render_template('api_keys.html')

@auth_bp.route('/img/<path:filename>')
def docs_images(filename):
    """提供 docs/img 文件夹的图片访问"""
    docs_img_path = os.path.join(os.path.dirname(__file__), '..', 'docs', 'img')
    return send_from_directory(docs_img_path, filename)


@auth_bp.route('/tutorials')
def tutorials_page():
    """文档教程列表页面"""
    try:
        # 读取文档列表配置
        tutorials_json_path = os.path.join(os.path.dirname(__file__), '..', 'docs', 'tutorials.json')

        if os.path.exists(tutorials_json_path):
            with open(tutorials_json_path, 'r', encoding='utf-8') as f:
                tutorials_data = json.load(f)
                tutorials_list = tutorials_data.get('tutorials', [])
        else:
            tutorials_list = []

        # 如果有文档，默认显示第一篇
        default_article = None
        if tutorials_list:
            first_doc = tutorials_list[0]
            default_article = load_tutorial_content(first_doc['id'])

        return render_template('tutorials.html',
                             tutorials=tutorials_list,
                             current_article=default_article,
                             current_id=tutorials_list[0]['id'] if tutorials_list else None)
    except Exception as e:
        print(f"加载文档列表错误: {e}")
        return render_template('tutorials.html', tutorials=[], current_article=None, current_id=None)


@auth_bp.route('/tutorials/<doc_id>')
def tutorial_detail(doc_id):
    """显示单个文档详情"""
    try:
        # 如果访问 api-guide，重定向到 api-dmx
        if doc_id == 'api-guide':
            return redirect('/tutorials/api-dmx')

        # 读取文档列表
        tutorials_json_path = os.path.join(os.path.dirname(__file__), '..', 'docs', 'tutorials.json')

        if os.path.exists(tutorials_json_path):
            with open(tutorials_json_path, 'r', encoding='utf-8') as f:
                tutorials_data = json.load(f)
                tutorials_list = tutorials_data.get('tutorials', [])
        else:
            tutorials_list = []

        # 加载指定文档
        article = load_tutorial_content(doc_id)

        if article is None:
            abort(404)

        return render_template('tutorials.html',
                             tutorials=tutorials_list,
                             current_article=article,
                             current_id=doc_id)
    except Exception as e:
        print(f"加载文档错误: {e}")
        abort(404)


def load_tutorial_content(doc_id):
    """加载并转换Markdown文档为HTML"""
    try:
        # Markdown文件路径
        md_file_path = os.path.join(os.path.dirname(__file__), '..', 'docs', f'{doc_id}.md')

        if not os.path.exists(md_file_path):
            return None

        # 读取Markdown文件
        with open(md_file_path, 'r', encoding='utf-8') as f:
            md_content = f.read()

        # 转换为HTML
        print(f"[DEBUG] MARKDOWN_AVAILABLE = {MARKDOWN_AVAILABLE}")
        print(f"[DEBUG] 原始内容前100字符: {md_content[:100]}")

        if MARKDOWN_AVAILABLE:
            html_content = markdown.markdown(
                md_content,
                extensions=[
                    'fenced_code',
                    'tables',
                    'toc',
                    'nl2br',
                    'sane_lists'
                ]
            )
            print(f"[DEBUG] 转换后HTML前100字符: {html_content[:100]}")
        else:
            # 如果没有安装markdown库，使用简单的换行转换
            html_content = md_content.replace('\n', '<br>')
            print("[DEBUG] 使用简单换行转换")

        # 修复图片路径：将相对路径转换为绝对路径
        import re
        # 匹配 <img src="img/xxx" 或 <img src="img\xxx" 的模式
        html_content = re.sub(
            r'<img\s+([^>]*?)src=["\'](?!http|/)img[/\\]([^"\']+)["\']',
            r'<img \1src="/img/\2"',
            html_content
        )

        # 给外部链接（http/https开头）添加 target="_blank"
        html_content = re.sub(
            r'<a\s+([^>]*?)href=["\']https?://([^"\']+)["\']',
            r'<a \1href="https://\2" target="_blank"',
            html_content
        )

        # 读取文档元信息
        tutorials_json_path = os.path.join(os.path.dirname(__file__), '..', 'docs', 'tutorials.json')
        meta_info = {}

        if os.path.exists(tutorials_json_path):
            with open(tutorials_json_path, 'r', encoding='utf-8') as f:
                tutorials_data = json.load(f)
                for doc in tutorials_data.get('tutorials', []):
                    if doc['id'] == doc_id:
                        meta_info = doc
                        break
                    # 如果有子菜单，也在子菜单中查找
                    if doc.get('hasSubmenu') and 'submenu' in doc:
                        for sub_doc in doc['submenu']:
                            if sub_doc['id'] == doc_id:
                                meta_info = sub_doc
                                break
                        if meta_info:  # 如果在子菜单中找到了，跳出外层循环
                            break

        return {
            'id': doc_id,
            'html_content': html_content,
            'meta': meta_info
        }

    except Exception as e:
        print(f"读取文档 {doc_id} 错误: {e}")
        return None




# ==================== API Key管理 ====================

@auth_bp.route('/api/get-api-key', methods=['GET'])
def get_user_api_key():
    """获取用户的API Key（如果没有则自动生成）"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    user_id = session['user_id']
    user_email = session.get('user_email', '')

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 先检查表结构中是否有api_key字段
        try:
            cursor.execute("SHOW COLUMNS FROM users LIKE 'api_key'")
            if not cursor.fetchone():
                # 字段不存在，返回友好提示
                cursor.close()
                conn.close()
                return jsonify({
                    'success': False,
                    'error': '数据库未初始化',
                    'message': '请先执行数据库迁移：在phpMyAdmin中运行 手动执行.sql 文件'
                }), 500
        except Exception as check_error:
            print(f"检查字段错误: {check_error}")

        # 查询用户的API Key
        cursor.execute("SELECT api_key, api_key_created_at FROM users WHERE id = %s", (user_id,))
        result = cursor.fetchone()

        if result and result[0]:
            # 已有API Key，直接返回
            api_key = result[0]
            created_at = result[1]
        else:
            # 没有API Key，生成新的
            api_key = generate_api_key(user_email)
            created_at = datetime.now()

            # 更新数据库（初始化统计字段）
            cursor.execute("""
                UPDATE users
                SET api_key = %s,
                    api_key_created_at = %s,
                    usage_count = 0,
                    daily_count = 0,
                    daily_limit = 1000,
                    quota_date = %s
                WHERE id = %s
            """, (api_key, created_at, datetime.now().strftime("%Y-%m-%d"), user_id))
            conn.commit()

        cursor.close()
        conn.close()

        return jsonify({
            'success': True,
            'api_key': api_key,
            'created_at': created_at.isoformat() if created_at else None,
            'user_email': user_email
        })

    except Exception as e:
        print(f"获取API Key错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': f'数据库错误: {str(e)}',
            'message': '请检查数据库是否已添加api_key字段'
        }), 500


@auth_bp.route('/api/regenerate-api-key', methods=['POST'])
def regenerate_api_key():
    """重新生成用户的API Key"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    user_id = session['user_id']
    user_email = session.get('user_email', '')

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 生成新的API Key（保持原有统计数据）
        new_api_key = generate_api_key(user_email)
        created_at = datetime.now()

        # 更新数据库（只更新api_key和created_at，保留使用统计）
        cursor.execute(
            "UPDATE users SET api_key = %s, api_key_created_at = %s WHERE id = %s",
            (new_api_key, created_at, user_id)
        )
        conn.commit()

        cursor.close()
        conn.close()

        return jsonify({
            'success': True,
            'api_key': new_api_key,
            'created_at': created_at.isoformat(),
            'message': 'API Key已重新生成并同步到网关（使用统计已保留）'
        })

    except Exception as e:
        print(f"重新生成API Key错误: {e}")
        return jsonify({'error': '服务器错误'}), 500


@auth_bp.route('/api/get-api-usage', methods=['GET'])
def get_api_usage():
    """获取API Key的使用统计（直接从文件读取，不增加计数）"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    user_id = session['user_id']

    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 获取用户的API Key
        cursor.execute("SELECT api_key FROM users WHERE id = %s", (user_id,))
        result = cursor.fetchone()

        if not result or not result[0]:
            return jsonify({
                'success': False,
                'error': '未找到API Key'
            }), 404

        api_key = result[0]

        # 直接从MySQL读取使用统计（兼容字段不存在的情况）
        try:
            cursor.execute("""
                SELECT usage_count, daily_count, daily_limit, quota_date, is_admin
                FROM users
                WHERE api_key = %s
            """, (api_key,))

            stats = cursor.fetchone()

            if not stats:
                # 字段可能不存在，返回默认值
                usage_count = 0
                daily_count = 0
                daily_limit = 1000
                quota_date = datetime.now().strftime("%Y-%m-%d")
                is_admin = False
            else:
                usage_count = stats[0] if stats[0] is not None else 0
                daily_count = stats[1] if stats[1] is not None else 0
                daily_limit = stats[2] if stats[2] is not None else 1000
                quota_date = stats[3] if stats[3] is not None else datetime.now().strftime("%Y-%m-%d")
                is_admin = stats[4] if stats[4] is not None else False

        except Exception as db_error:
            print(f"数据库字段可能不存在: {db_error}")
            # 字段不存在，返回默认值
            usage_count = 0
            daily_count = 0
            daily_limit = 1000
            quota_date = datetime.now().strftime("%Y-%m-%d")
            is_admin = False

        remaining = daily_limit - daily_count if daily_limit > 0 else -1

        return jsonify({
            'success': True,
            'usage': {
                'total_count': usage_count,
                'daily_count': daily_count,
                'daily_limit': daily_limit,
                'remaining': remaining,
                'quota_date': quota_date,
                'unlimited': daily_limit == -1 or is_admin
            },
            'is_admin': is_admin
        })

    except Exception as e:
        print(f"获取API使用统计错误: {e}")
        return jsonify({'error': '服务器错误'}), 500

    finally:
        # 确保连接被关闭
        if cursor:
            try:
                cursor.close()
            except:
                pass
        if conn:
            try:
                conn.close()
            except:
                pass


# ==================== 工具广场功能 ====================

# 配置上传文件存储路径
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '..', 'tools')
# 确保目录存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def validate_fastmcp_format(file_path, file_extension):
    """验证FastMCP格式"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            code = f.read()

        errors = []

        if file_extension == '.js':
            # JavaScript格式检查
            if not re.search(r'import.*FastMCP.*from.*["\']fastmcp["\']', code):
                errors.append("缺少: import { FastMCP } from 'fastmcp'")
            if not re.search(r'new\s+FastMCP\s*\(', code):
                errors.append("缺少: new FastMCP(...)")
            if 'addTool' not in code and 'addResource' not in code:
                errors.append("警告: 没有定义工具或资源")
        else:
            errors.append(f"不支持的文件类型: {file_extension}")

        return errors
    except Exception as e:
        return [f"读取文件失败: {str(e)}"]

@auth_bp.route('/api/upload-tool', methods=['POST'])
def upload_tool():
    """上传工具到工具广场"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    try:
        # 获取表单数据
        tool_name = request.form.get('tool_name', '').strip()
        description = request.form.get('description', '').strip()
        user_email = session.get('user_email', '')

        # 验证输入
        if not tool_name:
            return jsonify({'error': '请填写工具名称'}), 400
        if not description:
            return jsonify({'error': '请填写工具描述'}), 400
        if 'file' not in request.files:
            return jsonify({'error': '请选择要上传的文件'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': '请选择要上传的文件'}), 400

        # 保存文件
        filename = secure_filename(file.filename)
        file_extension = os.path.splitext(filename)[1].lower()

        # 检查文件类型 - 只支持JS
        if file_extension not in ['.js']:
            return jsonify({'error': f'不支持的文件类型: {file_extension}，仅支持 .js 文件'}), 400

        # 为每个用户创建独立文件夹
        user_folder = os.path.join(UPLOAD_FOLDER, user_email)
        os.makedirs(user_folder, exist_ok=True)

        # 添加时间戳避免文件名冲突
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_filename = f"{timestamp}_{filename}"
        file_path = os.path.join(user_folder, unique_filename)
        file.save(file_path)

        # 验证FastMCP格式
        errors = validate_fastmcp_format(file_path, file_extension)
        if errors:
            # 删除不符合格式的文件
            os.remove(file_path)
            error_msg = '格式验证失败:\n' + '\n'.join(errors)
            return jsonify({'error': error_msg}), 400

        # 获取文件大小
        file_size = os.path.getsize(file_path)

        # 保存工具信息到用户文件夹内的JSON文件
        info_file = os.path.join(user_folder, 'tools_info.json')
        tools_info = {}
        if os.path.exists(info_file):
            with open(info_file, 'r', encoding='utf-8') as f:
                tools_info = json.load(f)

        tools_info[unique_filename] = {
            'tool_name': tool_name,
            'description': description,
            'original_filename': filename,
            'file_size': file_size,
            'uploader_email': user_email,
            'upload_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }

        with open(info_file, 'w', encoding='utf-8') as f:
            json.dump(tools_info, f, ensure_ascii=False, indent=2)

        return jsonify({'message': '文件上传成功!', 'success': True, 'filename': unique_filename})

    except Exception as e:
        print(f"上传工具错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'上传失败: {str(e)}'}), 500


@auth_bp.route('/api/get-tools', methods=['GET'])
def get_tools():
    """获取所有工具列表"""
    try:
        tools = []
        tool_id = 0

        # 遍历所有用户文件夹
        if os.path.exists(UPLOAD_FOLDER):
            user_folders = [f for f in os.listdir(UPLOAD_FOLDER) if os.path.isdir(os.path.join(UPLOAD_FOLDER, f))]

            for user_email in user_folders:
                user_folder = os.path.join(UPLOAD_FOLDER, user_email)
                info_file = os.path.join(user_folder, 'tools_info.json')

                # 读取该用户的工具信息
                tools_info = {}
                if os.path.exists(info_file):
                    with open(info_file, 'r', encoding='utf-8') as f:
                        tools_info = json.load(f)

                # 获取该用户文件夹中的文件
                files = [f for f in os.listdir(user_folder) if f != 'tools_info.json' and os.path.isfile(os.path.join(user_folder, f))]
                files.sort(reverse=True)  # 按文件名倒序(最新的在前)

                # 清理JSON中不存在的文件记录
                existing_files = set(files)
                tools_info = {k: v for k, v in tools_info.items() if k in existing_files}

                # 保存清理后的JSON
                if tools_info or os.path.exists(info_file):
                    with open(info_file, 'w', encoding='utf-8') as f:
                        json.dump(tools_info, f, ensure_ascii=False, indent=2)

                for filename in files:
                    file_path = os.path.join(user_folder, filename)
                    # 从JSON获取工具信息
                    info = tools_info.get(filename, {})

                    tools.append({
                        'id': tool_id,
                        'user_email': user_email,  # 记录所属用户
                        'filename': filename,  # 记录文件名
                        'tool_name': info.get('tool_name', filename),
                        'description': info.get('description', '已上传的文件'),
                        'file_name': info.get('original_filename', filename),
                        'file_size': info.get('file_size', os.path.getsize(file_path)),
                        'uploader_email': info.get('uploader_email', user_email),
                        'upload_time': info.get('upload_time', ''),
                        'download_count': 0
                    })
                    tool_id += 1

        # 按上传时间排序（最新的在前）
        tools.sort(key=lambda x: x.get('upload_time', ''), reverse=True)

        return jsonify({'success': True, 'tools': tools})

    except Exception as e:
        print(f"获取工具列表错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': '获取工具列表失败'}), 500


# ==================== FC广场功能 ====================

# FC工具文件存储路径
FC_UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '..', 'fc_tools')
os.makedirs(FC_UPLOAD_FOLDER, exist_ok=True)

@auth_bp.route('/api/upload-fc-tool', methods=['POST'])
def upload_fc_tool():
    """上传Function Call工具"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    try:
        # 获取表单数据
        tool_name = request.form.get('tool_name', '').strip()
        description = request.form.get('description', '').strip()
        user_email = session.get('user_email', '')

        # 验证输入
        if not tool_name:
            return jsonify({'error': '请填写工具名称'}), 400
        if not description:
            return jsonify({'error': '请填写工具描述'}), 400
        if 'file' not in request.files:
            return jsonify({'error': '请选择要上传的文件'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': '请选择要上传的文件'}), 400

        # 保存文件
        filename = secure_filename(file.filename)
        file_extension = os.path.splitext(filename)[1].lower()

        # 检查文件类型 - 只支持JS
        if file_extension != '.js':
            return jsonify({'error': f'不支持的文件类型: {file_extension}，仅支持 .js 文件'}), 400

        # 为每个用户创建独立文件夹
        user_folder = os.path.join(FC_UPLOAD_FOLDER, user_email)
        os.makedirs(user_folder, exist_ok=True)

        # 添加时间戳避免文件名冲突
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_filename = f"{timestamp}_{filename}"
        file_path = os.path.join(user_folder, unique_filename)
        file.save(file_path)

        # 获取文件大小
        file_size = os.path.getsize(file_path)

        # 保存工具信息到用户文件夹内的JSON文件
        info_file = os.path.join(user_folder, 'fc_tools_info.json')
        tools_info = {}
        if os.path.exists(info_file):
            with open(info_file, 'r', encoding='utf-8') as f:
                tools_info = json.load(f)

        tools_info[unique_filename] = {
            'tool_name': tool_name,
            'description': description,
            'original_filename': filename,
            'file_size': file_size,
            'uploader_email': user_email,
            'upload_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }

        with open(info_file, 'w', encoding='utf-8') as f:
            json.dump(tools_info, f, ensure_ascii=False, indent=2)

        return jsonify({'message': 'FC工具上传成功!', 'success': True, 'filename': unique_filename})

    except Exception as e:
        print(f"上传FC工具错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'上传失败: {str(e)}'}), 500


@auth_bp.route('/api/get-fc-tools', methods=['GET'])
def get_fc_tools():
    """获取所有FC工具列表"""
    try:
        fc_tools = []
        tool_id = 0

        # 遍历所有用户文件夹
        if os.path.exists(FC_UPLOAD_FOLDER):
            user_folders = [f for f in os.listdir(FC_UPLOAD_FOLDER) if os.path.isdir(os.path.join(FC_UPLOAD_FOLDER, f))]

            for user_email in user_folders:
                user_folder = os.path.join(FC_UPLOAD_FOLDER, user_email)
                info_file = os.path.join(user_folder, 'fc_tools_info.json')

                # 读取该用户的工具信息
                tools_info = {}
                if os.path.exists(info_file):
                    with open(info_file, 'r', encoding='utf-8') as f:
                        tools_info = json.load(f)

                # 获取该用户文件夹中的文件
                files = [f for f in os.listdir(user_folder) if f != 'fc_tools_info.json' and os.path.isfile(os.path.join(user_folder, f))]
                files.sort(reverse=True)  # 按文件名倒序(最新的在前)

                # 清理JSON中不存在的文件记录
                existing_files = set(files)
                tools_info = {k: v for k, v in tools_info.items() if k in existing_files}

                # 保存清理后的JSON
                if tools_info or os.path.exists(info_file):
                    with open(info_file, 'w', encoding='utf-8') as f:
                        json.dump(tools_info, f, ensure_ascii=False, indent=2)

                for filename in files:
                    file_path = os.path.join(user_folder, filename)
                    # 从JSON获取工具信息
                    info = tools_info.get(filename, {})

                    # 标记当前用户是否为所有者
                    current_user_email = session.get('user_email', '')
                    is_owner = (user_email == current_user_email)

                    fc_tools.append({
                        'id': tool_id,
                        'user_email': user_email,
                        'filename': filename,
                        'tool_name': info.get('tool_name', filename),
                        'description': info.get('description', '已上传的FC工具'),
                        'file_name': info.get('original_filename', filename),
                        'file_size': info.get('file_size', os.path.getsize(file_path)),
                        'uploader_email': info.get('uploader_email', user_email),
                        'upload_time': info.get('upload_time', ''),
                        'is_owner': is_owner
                    })
                    tool_id += 1

        # 按上传时间排序（最新的在前）
        fc_tools.sort(key=lambda x: x.get('upload_time', ''), reverse=True)

        return jsonify({'success': True, 'fc_tools': fc_tools})

    except Exception as e:
        print(f"获取FC工具列表错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': '获取FC工具列表失败'}), 500


@auth_bp.route('/api/delete-fc-tool/<int:tool_id>', methods=['DELETE'])
def delete_fc_tool(tool_id):
    """删除FC工具"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    try:
        user_email = session.get('user_email', '')
        tool_index = 0

        # 遍历所有用户文件夹查找对应的工具
        if os.path.exists(FC_UPLOAD_FOLDER):
            user_folders = [f for f in os.listdir(FC_UPLOAD_FOLDER) if os.path.isdir(os.path.join(FC_UPLOAD_FOLDER, f))]

            for folder_email in user_folders:
                user_folder = os.path.join(FC_UPLOAD_FOLDER, folder_email)
                info_file = os.path.join(user_folder, 'fc_tools_info.json')

                tools_info = {}
                if os.path.exists(info_file):
                    with open(info_file, 'r', encoding='utf-8') as f:
                        tools_info = json.load(f)

                files = [f for f in os.listdir(user_folder) if f != 'fc_tools_info.json' and os.path.isfile(os.path.join(user_folder, f))]
                files.sort(reverse=True)

                for filename in files:
                    if tool_index == tool_id:
                        # 检查权限
                        if folder_email != user_email:
                            return jsonify({'error': '只能删除自己的FC工具'}), 403

                        # 删除文件
                        file_path = os.path.join(user_folder, filename)
                        if os.path.exists(file_path):
                            os.remove(file_path)

                        # 从JSON中移除记录
                        if filename in tools_info:
                            del tools_info[filename]
                            with open(info_file, 'w', encoding='utf-8') as f:
                                json.dump(tools_info, f, ensure_ascii=False, indent=2)

                        return jsonify({'success': True, 'message': '删除成功'})

                    tool_index += 1

        return jsonify({'error': 'FC工具不存在'}), 404

    except Exception as e:
        print(f"删除FC工具错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'删除失败: {str(e)}'}), 500


@auth_bp.route('/api/download-fc-tool/<int:tool_id>')
def download_fc_tool(tool_id):
    """下载FC工具文件"""
    try:
        tool_index = 0

        if os.path.exists(FC_UPLOAD_FOLDER):
            user_folders = [f for f in os.listdir(FC_UPLOAD_FOLDER) if os.path.isdir(os.path.join(FC_UPLOAD_FOLDER, f))]

            for user_email in user_folders:
                user_folder = os.path.join(FC_UPLOAD_FOLDER, user_email)
                files = [f for f in os.listdir(user_folder) if f != 'fc_tools_info.json' and os.path.isfile(os.path.join(user_folder, f))]
                files.sort(reverse=True)

                for filename in files:
                    if tool_index == tool_id:
                        file_path = os.path.join(user_folder, filename)

                        if os.path.exists(file_path):
                            # 提取原始文件名
                            parts = filename.split('_', 2)
                            original_name = parts[2] if len(parts) >= 3 else filename

                            return send_file(file_path, as_attachment=True, download_name=original_name)

                    tool_index += 1

        return jsonify({'error': '文件不存在'}), 404

    except Exception as e:
        print(f"下载FC工具错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': '下载失败'}), 500


# ==================== 提示词广场功能 ====================

PROMPTS_FILE = os.path.join(os.path.dirname(__file__), '..', 'prompts.json')

@auth_bp.route('/api/upload-prompt', methods=['POST'])
def upload_prompt():
    """上传提示词"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    try:
        data = request.get_json()
        title = data.get('title', '').strip()
        summary = data.get('summary', '').strip()
        prerequisites = data.get('prerequisites', '').strip()  # 新增：使用前准备（可选）
        content = data.get('content', '').strip()
        user_email = session.get('user_email', '')

        if not title:
            return jsonify({'error': '请填写提示词标题'}), 400
        if not summary:
            return jsonify({'error': '请填写简要概况'}), 400
        if not content:
            return jsonify({'error': '请填写具体内容'}), 400

        # 读取现有提示词
        prompts = []
        if os.path.exists(PROMPTS_FILE):
            with open(PROMPTS_FILE, 'r', encoding='utf-8') as f:
                prompts = json.load(f)

        # 添加新提示词
        prompts.append({
            'id': len(prompts) + 1,
            'title': title,
            'summary': summary,
            'prerequisites': prerequisites,  # 新增字段
            'content': content,
            'uploader_email': user_email,
            'upload_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })

        # 保存
        with open(PROMPTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(prompts, f, ensure_ascii=False, indent=2)

        return jsonify({'success': True, 'message': '提示词上传成功'})

    except Exception as e:
        print(f"上传提示词错误: {e}")
        return jsonify({'error': f'上传失败: {str(e)}'}), 500


@auth_bp.route('/api/get-prompts', methods=['GET'])
def get_prompts():
    """获取所有提示词"""
    try:
        prompts = []
        if os.path.exists(PROMPTS_FILE):
            with open(PROMPTS_FILE, 'r', encoding='utf-8') as f:
                prompts = json.load(f)

        # 按时间倒序
        prompts.sort(key=lambda x: x.get('upload_time', ''), reverse=True)

        # 标记当前用户是否为所有者
        user_email = session.get('user_email', '')
        for p in prompts:
            p['is_owner'] = (p.get('uploader_email') == user_email)

        return jsonify({'success': True, 'prompts': prompts})

    except Exception as e:
        print(f"获取提示词列表错误: {e}")
        return jsonify({'error': '获取提示词列表失败'}), 500


@auth_bp.route('/api/update-prompt/<int:prompt_id>', methods=['PUT'])
def update_prompt(prompt_id):
    """更新提示词"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    try:
        data = request.get_json()
        user_email = session.get('user_email', '')

        prompts = []
        if os.path.exists(PROMPTS_FILE):
            with open(PROMPTS_FILE, 'r', encoding='utf-8') as f:
                prompts = json.load(f)

        # 查找并更新
        for p in prompts:
            if p['id'] == prompt_id:
                if p.get('uploader_email') != user_email:
                    return jsonify({'error': '只能编辑自己的提示词'}), 403
                p['title'] = data.get('title', p['title']).strip()
                p['summary'] = data.get('summary', p['summary']).strip()
                p['prerequisites'] = data.get('prerequisites', p.get('prerequisites', '')).strip()  # 更新使用前准备
                p['content'] = data.get('content', p['content']).strip()
                break
        else:
            return jsonify({'error': '提示词不存在'}), 404

        with open(PROMPTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(prompts, f, ensure_ascii=False, indent=2)

        return jsonify({'success': True, 'message': '更新成功'})

    except Exception as e:
        print(f"更新提示词错误: {e}")
        return jsonify({'error': f'更新失败: {str(e)}'}), 500


@auth_bp.route('/api/delete-prompt/<int:prompt_id>', methods=['DELETE'])
def delete_prompt(prompt_id):
    """删除提示词"""
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401

    try:
        user_email = session.get('user_email', '')

        prompts = []
        if os.path.exists(PROMPTS_FILE):
            with open(PROMPTS_FILE, 'r', encoding='utf-8') as f:
                prompts = json.load(f)

        # 查找并删除
        for i, p in enumerate(prompts):
            if p['id'] == prompt_id:
                if p.get('uploader_email') != user_email:
                    return jsonify({'error': '只能删除自己的提示词'}), 403
                prompts.pop(i)
                break
        else:
            return jsonify({'error': '提示词不存在'}), 404

        with open(PROMPTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(prompts, f, ensure_ascii=False, indent=2)

        return jsonify({'success': True, 'message': '删除成功'})

    except Exception as e:
        print(f"删除提示词错误: {e}")
        return jsonify({'error': f'删除失败: {str(e)}'}), 500


@auth_bp.route('/api/download-tool/<int:tool_id>')
def download_tool(tool_id):
    """下载工具文件"""
    try:
        # 重新构建工具列表以找到对应的文件
        tool_index = 0

        if os.path.exists(UPLOAD_FOLDER):
            user_folders = [f for f in os.listdir(UPLOAD_FOLDER) if os.path.isdir(os.path.join(UPLOAD_FOLDER, f))]

            for user_email in user_folders:
                user_folder = os.path.join(UPLOAD_FOLDER, user_email)
                files = [f for f in os.listdir(user_folder) if f != 'tools_info.json' and os.path.isfile(os.path.join(user_folder, f))]
                files.sort(reverse=True)

                for filename in files:
                    if tool_index == tool_id:
                        file_path = os.path.join(user_folder, filename)

                        if os.path.exists(file_path):
                            # 提取原始文件名
                            parts = filename.split('_', 2)
                            original_name = parts[2] if len(parts) >= 3 else filename

                            return send_file(file_path, as_attachment=True, download_name=original_name)

                    tool_index += 1

        return jsonify({'error': '文件不存在'}), 404

    except Exception as e:
        print(f"下载工具错误: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': '下载失败'}), 500
