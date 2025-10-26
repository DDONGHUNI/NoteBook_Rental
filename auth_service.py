import bcrypt
from db_connector import get_db_connection
import mysql.connector


# 🟢 추가: CVC를 해시하는 함수
def hash_cvc(cvc):
    """CVC를 해시 처리하여 반환합니다."""
    # CVC가 3자리 숫자인지 확인 (필요 시)
    if not cvc or len(cvc) != 3 or not cvc.isdigit():
        return None

    cvc_bytes = cvc.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed_cvc = bcrypt.hashpw(cvc_bytes, salt).decode('utf-8')
    return hashed_cvc


# 🟢 추가: CVC 해시를 검증하는 함수 (결제 취소 등의 경우 필요)
def check_cvc(cvc, hashed_cvc):
    """CVC와 해시된 CVC를 비교합니다."""
    if not cvc or not hashed_cvc:
        return False

    cvc_bytes = cvc.encode('utf-8')
    hashed_cvc_bytes = hashed_cvc.encode('utf-8')
    return bcrypt.checkpw(cvc_bytes, hashed_cvc_bytes)

# 🟢 변경: 인자명을 user_id로 변경
def register_user(user_id, password, name, email, course):
    """새 사용자를 등록하고 비밀번호를 해시하여 저장합니다."""
    conn = get_db_connection()
    if not conn:
        return False, "DB 연결 실패"

    cursor = conn.cursor()
    try:
        password_bytes = password.encode('utf-8')
        salt = bcrypt.gensalt()
        hashed_password = bcrypt.hashpw(password_bytes, salt).decode('utf-8')

        # 🟢 변경: 쿼리 컬럼명을 user_id로 변경
        query = """
            INSERT INTO users 
            (user_id, password_hash, name, email, course) 
            VALUES (%s, %s, %s, %s, %s)
        """
        # 🟢 변경: execute 인자에 user_id 전달
        cursor.execute(query, (user_id, hashed_password, name, email, course))

        conn.commit()
        return True, "회원가입 성공"

    except mysql.connector.IntegrityError:
        return False, "이미 존재하는 아이디 또는 이메일입니다."
    except mysql.connector.Error as err:
        return False, f"데이터베이스 오류: {err}"

    finally:
        cursor.close()
        conn.close()

def check_email_exists(email):
    """주어진 이메일이 DB에 이미 존재하는지 확인합니다. (True/False 반환)"""
    conn = get_db_connection()
    if not conn:
        # DB 연결 실패 시 임시로 True를 반환하여 가입 방지 (안전한 쪽 선택)
        return True

    cursor = conn.cursor()
    try:
        # 이메일 카운트 조회
        query = "SELECT COUNT(*) FROM users WHERE email = %s"
        cursor.execute(query, (email,))
        count = cursor.fetchone()[0]

        return count > 0 # 1개 이상이면 True (중복)

    except mysql.connector.Error as err:
        print(f"이메일 조회 중 DB 오류: {err}")
        return True # 오류 발생 시 중복으로 간주

    finally:
        cursor.close()
        conn.close()

def check_user_id_exists(user_id):
    """주어진 user_id가 DB에 이미 존재하는지 확인합니다. (True/False 반환)"""
    conn = get_db_connection()
    if not conn:
        return True

    cursor = conn.cursor()
    try:
        # user_id 카운트 조회
        query = "SELECT COUNT(*) FROM users WHERE user_id = %s"
        cursor.execute(query, (user_id,))
        count = cursor.fetchone()[0]

        return count > 0 # 1개 이상이면 True (중복)

    except mysql.connector.Error as err:
        print(f"아이디 조회 중 DB 오류: {err}")
        return True # 오류 발생 시 중복으로 간주

    finally:
        cursor.close()
        conn.close()

def login_user(user_id, password):
    """아이디와 비밀번호를 검증하고, 성공 시 DB에 저장된 name을 반환합니다."""
    conn = get_db_connection()
    if not conn:
        return False, "DB 연결 실패", None

    cursor = conn.cursor()
    try:
        # 🟢 변경: 쿼리 컬럼명을 user_id로 변경하고 name과 id를 함께 조회
        query = "SELECT id, password_hash, name FROM users WHERE user_id = %s"
        cursor.execute(query, (user_id,))
        result = cursor.fetchone()

        if result:
            # 🟢 변경: DB에서 id, password_hash, name을 추출
            user_pk_id, stored_hash, user_name = result[0], result[1].encode('utf-8'), result[2]
            password_bytes = password.encode('utf-8')

            if bcrypt.checkpw(password_bytes, stored_hash):
                # 🟢 변경: 로그인 성공 시 user_pk_id(DB의 자동 증가 PK)와 name 반환
                return True, "로그인 성공", user_pk_id, user_name
            else:
                return False, "비밀번호가 일치하지 않습니다.", None, None
        else:
            return False, "사용자가 존재하지 않습니다.", None, None

    except mysql.connector.Error as err:
        return False, f"데이터베이스 오류: {err}", None, None

    finally:
        cursor.close()
        conn.close()