"""
配置文件 - 集中管理所有配置项
"""
# Flask应用配置
SECRET_KEY = 'your-secret-key-here'
MAX_CONTENT_LENGTH = 100 * 1024 * 1024  # 100MB

# 数据库配置
DB_CONFIG = {
    'host': '154.9.255.224',
    'user': 'user_email',  # ← 改成你创建的用户名（或用 'root'）
    'password': 'wRfhNnBWXWPHJrTp',  # ← 改成你的MySQL密码
    'database': 'email_register_system'
}

# QQ邮箱SMTP配置
SMTP_CONFIG = {
    'server': 'smtp.qq.com',
    'port': 587,
    'username': '1010277101@qq.com',
    'password': 'nidoqskmlxgebfdd'
}

# 开发者邮箱（接收问题报告）
DEVELOPER_EMAIL = '1010277101@qq.com'

# 验证码配置
CODE_EXPIRY_SECONDS = 300  # 5分钟
CODE_RESEND_INTERVAL = 60  # 60秒