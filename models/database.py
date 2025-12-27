"""
数据库连接和操作模块
"""
import mysql.connector
from config import DB_CONFIG


def get_db_connection():
    """获取数据库连接"""
    return mysql.connector.connect(**DB_CONFIG)
