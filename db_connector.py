import mysql.connector

# TODO: 실제 DB 정보로 변경하세요
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "notebook"
}

def get_db_connection():
    """데이터베이스 연결 객체를 반환합니다."""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except mysql.connector.Error as err:
        print(f"DB 연결 오류: {err}")
        return None