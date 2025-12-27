"""
验证工具模块 - 邮箱、验证码等验证功能
"""
import re
import random


def validate_email(email):
    """验证邮箱格式"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def generate_code():
    """生成6位数字验证码"""
    return str(random.randint(100000, 999999))
