"""
肥牛AI客服系统 - 主入口文件
重构后的精简版本
"""
from flask import Flask
from config import SECRET_KEY, MAX_CONTENT_LENGTH
from routes.auth import auth_bp
from routes.chat import chat_bp
from routes.ppt import ppt_bp

# 创建Flask应用
app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# 注册蓝图（路由模块）
app.register_blueprint(auth_bp)
app.register_blueprint(chat_bp)
app.register_blueprint(ppt_bp)


if __name__ == '__main__':
    print("=" * 60)
    print("肥牛AI客服系统启动")
    app.run(host='0.0.0.0', port=5001, debug=True)
