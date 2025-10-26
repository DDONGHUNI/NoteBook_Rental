import os
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from auth_service import register_user, login_user, check_email_exists, check_user_id_exists
from db_connector import get_db_connection
from datetime import timedelta
import mysql.connector
import hashlib

app = Flask(__name__)
# 보안을 위해 환경 변수에서 키를 가져오도록 설정 (없으면 임시 키 사용)
app.secret_key = os.environ.get('SECRET_KEY', 'your_super_secret_key')

# 세션 지속 시간 설정 (365일)
# app.config['SESSION_PERMANENT'] = True
# app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=365)

# ----------------- 공통 라우팅 -----------------
@app.route('/')
def main_page():
    return render_template('main.html')


# ----------------- 웹해킹 게임 페이지 (보호 라우트) -----------------
@app.route('/hacking')
def hacking_game_page():
    # 세션 보호: DB PK 'id' 기준 확인
    if 'id' not in session:
        flash('로그인이 필요합니다.', 'warning')
        return redirect(url_for('login', next=request.path))
    return render_template('hacking.html')


# ----------------- 로그인 기능 -----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    # GET 요청 시 next_url을 템플릿에 전달하여 숨겨진 필드로 저장
    next_url = request.args.get('next') or request.referrer or url_for('main_page')

    if request.method == 'POST':
        user_id = request.form['user_id']
        password = request.form['password']

        # 🟢 수정: 폼에서 hidden 필드인 'next' 값을 받아와 리다이렉트에 사용
        post_next_url = request.form.get('next') or url_for('main_page')

        success, message, user_pk_id, user_name = login_user(user_id, password)

        if success:
            session.permanent = True
            # 세션에 DB PK 'id'와 'name' 저장
            session['id'] = user_pk_id
            session['name'] = user_name

            flash(f'{user_name}님, 로그인 되었습니다!', 'success')

            # 로그인 전 페이지 또는 'main_page'로 리다이렉트
            return redirect(post_next_url)
        else:
            flash(f'로그인 실패: {message}', 'danger')
            # 실패 시 GET 요청 시 받았던 next_url을 다시 템플릿에 전달
            return render_template('login.html', next=next_url)

    return render_template('login.html', next=next_url)


# ----------------- 로그아웃 기능 -----------------
@app.route('/logout')
def logout():
    next_url = request.referrer or url_for('main_page')

    # DB PK 'id'와 'name' 세션 제거
    session.pop('id', None)
    session.pop('name', None)
    flash('로그아웃되었습니다.', 'success')
    return redirect(next_url)


# ----------------- 회원가입 기능 -----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    next_url = request.args.get('next') or url_for('main_page')

    if request.method == 'POST':
        user_id = request.form['user_id']
        password = request.form['password']
        name = request.form['name']
        email = request.form['email']
        course = request.form['course']

        success, message = register_user(user_id, password, name, email, course)

        if success:
            flash('회원가입 성공! 로그인해 주세요.', 'success')
            return redirect(url_for('login', next=next_url))
        else:
            flash(f'회원가입 실패: {message}', 'danger')
            return render_template('register.html', next=next_url)

    return render_template('register.html', next=next_url)


# ----------------- 아이디 중복 확인 API -----------------
@app.route('/check_user_id', methods=['POST'])
def check_user_id():
    """AJAX 요청을 받아 아이디 중복 여부를 JSON으로 반환합니다."""
    user_id = request.form.get('user_id')

    if not user_id:
        return jsonify({'available': False, 'message': '아이디를 입력해 주세요.'})

    if check_user_id_exists(user_id):
        return jsonify({'available': False, 'message': '이미 사용 중인 아이디입니다.'})
    else:
        return jsonify({'available': True, 'message': '사용 가능합니다.'})


# ----------------- 이메일 중복 확인 API -----------------
@app.route('/check_email', methods=['POST'])
def check_email():
    """AJAX 요청을 받아 이메일 중복 여부를 JSON으로 반환합니다."""
    email = request.form.get('email')

    if not email:
        return jsonify({'available': False, 'message': '이메일을 입력해 주세요.'})

    if check_email_exists(email):
        return jsonify({'available': False, 'message': '이미 가입된 이메일이 있습니다.'})
    else:
        return jsonify({'available': True, 'message': '사용 가능합니다.'})


# ----------------- 프로필 페이지 -----------------
@app.route('/profile')
def profile():
    # 세션에 DB PK 'id'가 있는지 확인
    if 'id' in session:
        user_pk_id = session['id']
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)

            # DB PK 'id'를 사용하여 user_id, name, email, course 조회
            query = "SELECT user_id, name, email, course FROM users WHERE id = %s"
            cursor.execute(query, (user_pk_id,))
            user_info = cursor.fetchone()

            cursor.close()
            conn.close()

            if user_info:
                return render_template('profile.html',
                                       name=user_info['name'],
                                       course=user_info['course'],
                                       email=user_info['email'],
                                       user_id=user_info['user_id'])
            else:
                flash('사용자 정보를 찾을 수 없습니다.', 'danger')
                return redirect(url_for('main_page'))
        else:
            flash('DB 연결 실패.', 'danger')
            return redirect(url_for('main_page'))
    else:
        flash('먼저 로그인해주세요.', 'info')
        return redirect(url_for('login'))


# ----------------- 노트북 대여 신청 페이지 (GET 요청 처리) -----------------
@app.route('/rent/apply')
def rent_apply_page():
    # 로그인 필수 확인
    if 'id' not in session:
        flash('로그인이 필요합니다.', 'warning')
        return redirect(url_for('login', next=request.path))

    user_pk_id = session['id']
    user_info = None

    conn = get_db_connection()
    if conn:
        cursor = conn.cursor(dictionary=True)
        try:
            # 🟢 [수정] 현재 로그인된 사용자의 상세 정보를 DB에서 조회
            query = "SELECT user_id, name, course, email FROM users WHERE id = %s"
            cursor.execute(query, (user_pk_id,))
            user_info = cursor.fetchone()

        except mysql.connector.Error as err:
            print(f"사용자 정보 조회 중 DB 오류: {err}")
            flash('사용자 정보를 불러오는 중 오류가 발생했습니다.', 'danger')

        finally:
            cursor.close()
            conn.close()

    if not user_info:
        # DB 연결 실패, 사용자 정보 누락 등의 경우 처리
        flash('사용자 정보를 불러올 수 없습니다. 다시 로그인해 주세요.', 'danger')
        return redirect(url_for('logout'))

    # 🟢 [핵심 수정] 템플릿에 'user' 변수로 사용자 정보를 전달합니다.
    PAYMENT_AMOUNT = 20000

    return render_template('rent_apply.html',
                           user=user_info,  # 🚨 user 변수가 전달됩니다.
                           PAYMENT_AMOUNT=PAYMENT_AMOUNT)

# ----------------- 문의 게시판 페이지 -----------------
@app.route('/inquiry_board')
def inquiry_board_page():
    # 간단한 HTML 페이지를 렌더링
    return render_template('inquiry.html')

# ----------------- 대여 신청 제출 처리 (POST /rent/submit) -----------------
@app.route('/rent/submit', methods=['POST'])
def rent_submit():
    if 'id' not in session:
        return jsonify({'success': False, 'message': '로그인이 필요합니다.'}), 401

    # 🚨 user_pk_id는 세션에서 가져옵니다.
    user_pk_id = session['id']
    item_category = request.form.get('item_category')
    item_details = request.form.get('item_details', '')

    if not item_category:
        return jsonify({'success': False, 'message': '품목 카테고리를 선택해주세요.'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'DB 연결에 실패했습니다.'}), 500

    try:
        cursor = conn.cursor()

        # 🟢 쿼리 수정: user_id_fk에 user_pk_id (세션 ID)를 사용
        query = """
            INSERT INTO rentals (user_id_fk, item_category, item_details, status)
            VALUES (%s, %s, %s, '신청완료') 
        """
        cursor.execute(query, (user_pk_id, item_category, item_details))
        rental_id = cursor.lastrowid
        conn.commit()

        return jsonify({'success': True, 'rental_id': rental_id, 'message': '임시 신청 등록 완료. 결제를 진행해주세요.'})

    except mysql.connector.Error as err:
        conn.rollback()
        return jsonify({'success': False, 'message': f'DB 처리 중 오류: {err}'}), 500

    finally:
        cursor.close()
        conn.close()

# ----------------- 노트북 대여 현황 페이지 (DB 조회 포함) -----------------
@app.route('/rent')
def rent_page():
    # 세션 보호는 DB PK인 'id'를 기준으로 확인
    if 'id' not in session:
        flash('로그인이 필요합니다.', 'warning')
        return redirect(url_for('login', next=request.path))

    conn = get_db_connection()
    rentals_list = []
    if conn:
        cursor = conn.cursor(dictionary=True)
        try:
            # rentals 테이블과 users 테이블을 조인하여 필요한 정보 조회
            query = """
                SELECT 
                    r.id, r.item_category, r.status, r.applied_at,
                    u.name, u.course
                FROM rentals r
                JOIN users u ON r.user_id_fk = u.id
                ORDER BY r.applied_at DESC
            """
            cursor.execute(query)
            rentals_list = cursor.fetchall()

        except mysql.connector.Error as err:
            print(f"대여 목록 조회 중 DB 오류: {err}")
            flash('대여 목록을 불러오는 중 오류가 발생했습니다.', 'danger')

        finally:
            cursor.close()
            conn.close()

    # rentals_list를 템플릿에 전달
    return render_template('rent.html', rentals=rentals_list)


# ----------------- 대여 상세 정보 페이지 -----------------
@app.route('/rent/<int:rental_id>')
def rent_detail_page(rental_id):
    # 로그인 필수 확인
    if 'id' not in session:
        flash('로그인이 필요합니다.', 'warning')
        return redirect(url_for('login', next=request.path))

    conn = get_db_connection()
    rental_detail = None
    is_admin = False  # 🟢 관리자 여부 플래그 초기화

    if conn:
        cursor = conn.cursor(dictionary=True)
        try:
            # 🟢 현재 로그인한 사용자가 admin인지 확인
            current_user_id = session.get('user_id')  # user_id는 세션에 없으므로, DB에서 다시 조회해야 함

            # (대신, 편의를 위해 여기서는 session['name']이 'admin'이면 관리자로 가정합니다.)
            # 실제 운영 환경에서는 users 테이블에 'role' 컬럼을 추가하고 확인해야 합니다.
            if session.get('name') == 'admin':
                is_admin = True

            # rental_id에 해당하는 상세 정보와 사용자 이름, 아이디, 과정 조회
            query = """
                SELECT 
                    r.id, r.item_category, r.item_details, r.status, r.applied_at,
                    u.name, u.user_id, u.course, u.email
                FROM rentals r
                JOIN users u ON r.user_id_fk = u.id
                WHERE r.id = %s
            """
            cursor.execute(query, (rental_id,))
            rental_detail = cursor.fetchone()

        except mysql.connector.Error as err:
            print(f"대여 상세 조회 중 DB 오류: {err}")
            flash('대여 상세 정보를 불러오는 중 오류가 발생했습니다.', 'danger')

        finally:
            cursor.close()
            conn.close()

    if rental_detail:
        # 🟢 is_admin 플래그를 템플릿에 전달
        return render_template('rent_detail.html',
                               rental=rental_detail,
                               is_admin=is_admin)
    else:
        flash('존재하지 않는 대여 신청 내역입니다.', 'warning')
        return redirect(url_for('rent_page'))


# ----------------- 결제 팝업 페이지 -----------------
@app.route('/payment_popup')
def payment_popup():
    if 'id' not in session:
        # 로그인 정보가 없으면 에러 JSON 반환 (팝업 창이 요청하므로)
        return jsonify({'success': False, 'message': '로그인이 필요합니다.'}), 401

    # rental_id를 쿼리 파라미터로 받습니다.
    rental_id = request.args.get('rental_id')
    if not rental_id:
        # 유효하지 않은 요청이면 신청 페이지로 리다이렉트 (팝업창이 닫히고 메인 창 이동)
        flash("유효하지 않은 신청 정보입니다.", 'danger')
        return redirect(url_for('rent_apply_page'))

        # 🚨 rent_apply_page와 동일하게 결제 금액 설정
    PAYMENT_AMOUNT = 20000

    # 템플릿 렌더링
    user_name = session.get('name', '사용자')

    return render_template('payment_popup.html',
                           rental_id=rental_id,
                           name=user_name,
                           PAYMENT_AMOUNT=PAYMENT_AMOUNT,
                           # 템플릿에서 금액 포맷팅을 위해 포맷팅된 문자열을 미리 전달
                           PAYMENT_AMOUNT_FORMATTED="{:,}".format(PAYMENT_AMOUNT))


# ----------------- 결제 처리 API (POST) -----------------
# 🟢 endpoint 이름을 명시하여 BuildError를 방지합니다.
@app.route('/payment/submit', methods=['POST'], endpoint='payment_submit_endpoint')
def payment_submit():
    if 'id' not in session:
        return jsonify({'success': False, 'message': '로그인이 필요합니다.'}), 401

    conn = None
    cursor = None

    try:
        # 폼 데이터 수집
        rental_id = request.form.get('rental_id')
        name = request.form.get('name')
        birth_date = request.form.get('birth_date')
        phone_number = request.form.get('phone_number')
        card_company = request.form.get('card_company')
        card_number = request.form.get('card_number')
        expiry_month = request.form.get('expiry_month')
        expiry_year = request.form.get('expiry_year')
        cvc = request.form.get('cvc')

        # CVC 해싱 (hashlib 사용)
        if not cvc:
            return jsonify({'success': False, 'message': 'CVC 값이 누락되었습니다.'}), 400
        # 💡 참고: hashlib.sha256 사용 시 솔트가 없으므로 보안성이 낮습니다.
        # auth_service.py에서와 같이 bcrypt를 사용하는 것이 더 안전합니다.
        hashed_cvc = hashlib.sha256(cvc.encode()).hexdigest()
        PAYMENT_AMOUNT = 20000.00

        # 🚨 모의 결제 성공 처리: 항상 성공한다고 가정합니다.
        payment_success = True
        if not payment_success:
            return jsonify({'success': False, 'message': '결제에 실패했습니다. 정보를 확인해주세요.'}), 400

        conn = get_db_connection()
        if not conn:
            return jsonify({'success': False, 'message': 'DB 연결에 실패했습니다.'}), 500

        cursor = conn.cursor()

        # 1. payments 테이블에 결제 정보 저장
        query_payment = """
            INSERT INTO payments (
                rental_id_fk, name, birth_date, phone_number, card_company, 
                card_number, expiry_month, expiry_year, cvc_hash, amount
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query_payment, (
            rental_id, name, birth_date, phone_number, card_company,
            card_number, expiry_month, expiry_year, hashed_cvc, PAYMENT_AMOUNT
        ))

        # 🟢 수정: 결제 성공 시 rentals 테이블의 status를 '신청완료'로 업데이트하여 확정합니다.
        query_rental_update = """
            UPDATE rentals SET status = '신청완료' WHERE id = %s
        """
        cursor.execute(query_rental_update, (rental_id,))

        conn.commit()

        # 성공 메시지 반환
        return jsonify({'success': True, 'message': '결제가 완료되었습니다. 대여 신청이 확정됩니다.'})

    except Exception as e:
        if conn:
            conn.rollback()
        print(f"결제 처리 중 서버 오류: {e}")
        return jsonify({'success': False, 'message': f'결제 처리 중 서버 오류가 발생했습니다. ({e})'}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# ----------------- 임시 대여 신청 취소/삭제 API (POST) -----------------
@app.route('/rent/cancel', methods=['POST'])
def rent_cancel():
    if 'id' not in session:
        return jsonify({'success': False, 'message': '로그인이 필요합니다.'}), 401

    rental_id = request.form.get('rental_id')
    user_pk_id = session['id']

    if not rental_id:
        return jsonify({'success': False, 'message': '신청 ID가 없습니다.'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'DB 연결에 실패했습니다.'}), 500

    try:
        cursor = conn.cursor()

        # 🟢 해당 유저가 신청하고 상태가 '신청완료'(결제 전 임시 상태)인 레코드만 삭제
        query = "DELETE FROM rentals WHERE id = %s AND user_id_fk = %s AND status = '신청완료'"
        cursor.execute(query, (rental_id, user_pk_id))

        deleted_rows = cursor.rowcount
        conn.commit()

        if deleted_rows > 0:
            return jsonify({'success': True, 'message': '임시 신청이 취소되었습니다.'})
        else:
            # 이미 상태가 바뀌었거나 (결제 완료), 해당 사용자의 레코드가 아닌 경우
            return jsonify({'success': False, 'message': '취소할 임시 신청 내역이 없거나 이미 처리되었습니다.'})

    except mysql.connector.Error as err:
        conn.rollback()
        return jsonify({'success': False, 'message': f'DB 오류: {err}'}), 500

    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    app.run(debug=True)