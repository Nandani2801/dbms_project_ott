import os
import logging
from datetime import date
from flask import Flask, render_template, request, jsonify, send_from_directory, abort, redirect, url_for, session
from werkzeug.utils import secure_filename
from functools import wraps
from db_manager import execute_procedure, execute_query

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {"mp4", "mkv", "srt", "vtt", "sql", "png", "jpg", "jpeg"}

app = Flask(__name__, template_folder='templates', static_folder='static')
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.secret_key = 'your-secret-key-change-in-production'

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("ott-app")

# Hardcoded admin credentials
ADMIN_EMAIL = 'admin@ott.com'
ADMIN_PASSWORD = 'admin123'

def allowed_file(filename):
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS

# Authentication decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session and 'is_admin' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('is_admin'):
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

def user_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('is_admin'):
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

# DB helpers
def is_db_error(result):
    return isinstance(result, dict) and result.get("status") == "error"

def normalize_proc_result(result):
    if is_db_error(result):
        return result
    if isinstance(result, dict) and result.get("status") == "success":
        return []
    if result is None:
        return []
    return result

# =================================================================
# AUTHENTICATION ROUTES
# =================================================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    # If already logged in, redirect to appropriate dashboard
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    if session.get('user_id'):
        return redirect(url_for('user_dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Check admin credentials
        if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
            session.clear()  # Clear any existing session
            session['is_admin'] = True
            session['user_name'] = 'Admin'
            log.info("Admin logged in successfully")
            return redirect(url_for('admin_dashboard'))
        
        # Check user credentials
        query = "SELECT User_Id, Name, Password FROM users WHERE Email = %s"
        result = execute_query(query, (email,))
        
        if not is_db_error(result) and len(result) > 0:
            user = result[0]
            if user['Password'] == password:
                session.clear()  # Clear any existing session
                session['user_id'] = user['User_Id']
                session['user_name'] = user['Name']
                log.info(f"User {user['User_Id']} logged in successfully")
                return redirect(url_for('user_dashboard'))
        
        log.warning(f"Failed login attempt for email: {email}")
        return render_template('login.html', error='Invalid credentials')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# =================================================================
# ADMIN PAGE ROUTES
# =================================================================
@app.route('/admin')
@admin_required
def admin_dashboard():
    return render_template('admin_dashboard.html', year=date.today().year, active='dashboard')

# CHANGED: This is now a placeholder for admin-specific content management (not browsing/rating)
@app.route('/admin/content')
@admin_required
def admin_content():
    # Admin content management should use a dedicated template, but for now, we point to dashboard
    return render_template('admin_dashboard.html', year=date.today().year, active='content', notice="Admin content management goes here.")

@app.route('/admin/users')
@admin_required
def admin_users():
    return render_template('admin_users.html', year=date.today().year, active='users')

@app.route('/admin/analytics')
@admin_required
def admin_analytics():
    return render_template('admin_analytics.html', year=date.today().year, active='analytics')

# =================================================================
# USER PAGE ROUTES
# =================================================================
@app.route('/user')
@user_required
def user_dashboard():
    # CHANGED: Redirects default user page to the new content browser
    return redirect(url_for('user_content_browser'))

@app.route('/user/browse')
@user_required
def user_content_browser():
    # NEW ROUTE: Renders the content explorer page
    return render_template('user_content_browser.html', year=date.today().year, active='browse')

@app.route('/user/watchlist')
@user_required
def user_watchlist():
    return render_template('user_watchlist.html', year=date.today().year, active='watchlist')

@app.route('/user/recommendations')
@user_required
def user_recommendations():
    return render_template('user_recommendations.html', year=date.today().year, active='recommendations')

@app.route('/user/search')
@user_required
def user_search():
    return render_template('user_search.html', year=date.today().year, active='search')

@app.route('/user/renew')
@user_required
def user_renew():
    return render_template('user_renew.html', year=date.today().year, active='renew')

@app.route('/user/analytics')
@user_required
def user_analytics():
    return render_template('user_analytics.html', year=date.today().year, active='analytics')

# =================================================================
# REDIRECT OLD ROUTES
# =================================================================
@app.route('/')
def index():
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    elif 'user_id' in session:
        return redirect(url_for('user_dashboard'))
    return redirect(url_for('login'))

@app.route('/uploads/<path:filename>')
@login_required
def uploaded_file(filename):
    safe = os.path.basename(filename)
    return send_from_directory(app.config['UPLOAD_FOLDER'], safe)

# =================================================================
# API ROUTES (NO CHANGES REQUIRED HERE)
# =================================================================

# 1. Subscription Management
@app.route('/api/subscription/renew', methods=['POST'])
@login_required
def api_renew_sub():
    data = request.json or {}
    user_id = data.get('user_id')
    payment_method = data.get('payment_method')

    if not user_id or not payment_method:
        return jsonify({'status': 'error', 'message': 'Missing user ID or payment method.'}), 400

    result = execute_procedure('sp_renew_subscription', (user_id, payment_method))
    if is_db_error(result):
        log.error("Renew subscription error: %s", result.get('message'))
        return jsonify(result), 500

    normalized = normalize_proc_result(result)
    msg = None
    if isinstance(normalized, list) and normalized and isinstance(normalized[0], dict):
        for key in ('Message', 'message', 'msg'):
            if key in normalized[0]:
                msg = normalized[0][key]
                break

    return jsonify({'status': 'success', 'message': msg or f'Subscription renewed for User {user_id}'})

@app.route('/api/subscription/info/<int:user_id>', methods=['GET'])
@login_required
def api_subscription_info(user_id):
    results = execute_procedure('sp_get_user_subscription', (user_id,))
    if is_db_error(results):
        log.error("Subscription info error: %s", results.get('message'))
        return jsonify(results), 500
    normalized = normalize_proc_result(results)
    return jsonify(normalized)

# 2. User Watch History
@app.route('/api/user/summary/<int:user_id>', methods=['GET'])
@login_required
def api_user_summary(user_id):
    results = execute_procedure('sp_user_watch_summary', (user_id,))
    if is_db_error(results):
        log.error("User summary error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(normalize_proc_result(results))

@app.route('/api/user/watch-progress', methods=['POST'])
@login_required
def api_record_watch():
    data = request.json or {}
    profile_id = data.get('profile_id')
    content_id = data.get('content_id')
    progress = data.get('progress')

    if not all([profile_id, content_id]) or progress is None:
        return jsonify({'status': 'error', 'message': 'Missing required fields'}), 400

    result = execute_procedure('sp_record_watch_progress', (profile_id, content_id, progress))
    if is_db_error(result):
        log.error("Record watch error: %s", result.get('message'))
        return jsonify(result), 500

    return jsonify({'status': 'success', 'message': 'Watch progress recorded'})

# 3. Content Management
@app.route('/api/content/all', methods=['GET'])
@login_required
def api_get_content():
    query = """
        SELECT Content_Id, Title, Type, Release_Year, Language,
               Content_Rating, Total_Views
        FROM content
        ORDER BY Content_Rating DESC, Total_Views DESC
        LIMIT 500
    """
    results = execute_query(query)
    if is_db_error(results):
        log.error("Get content error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(results)

@app.route('/api/content/details/<int:content_id>', methods=['GET'])
@login_required
def api_content_details(content_id):
    results = execute_procedure('sp_get_content_details', (content_id,))
    if is_db_error(results):
        log.error("Content details error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(normalize_proc_result(results))

@app.route('/api/content/top-rated', methods=['GET'])
@login_required
def api_top_rated():
    limit = request.args.get('limit', 10, type=int)
    results = execute_procedure('sp_get_top_rated_content', (limit,))
    if is_db_error(results):
        log.error("Top rated error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(normalize_proc_result(results))

@app.route('/api/content/popular', methods=['GET'])
@login_required
def api_popular():
    limit = request.args.get('limit', 10, type=int)
    results = execute_procedure('sp_get_popular_content', (limit,))
    if is_db_error(results):
        log.error("Popular content error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(normalize_proc_result(results))

@app.route('/api/content/by-genre/<genre>', methods=['GET'])
@login_required
def api_content_by_genre(genre):
    results = execute_procedure('sp_get_content_by_genre', (genre,))
    if is_db_error(results):
        log.error("Content by genre error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(normalize_proc_result(results))

@app.route('/api/content/search', methods=['GET'])
@login_required
def api_search_content():
    search_term = request.args.get('q', '')
    if not search_term:
        return jsonify({'status': 'error', 'message': 'Search term required'}), 400
    results = execute_procedure('sp_search_content', (search_term,))
    if is_db_error(results):
        log.error("Search error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(normalize_proc_result(results))

# 4. Ratings
@app.route('/api/content/rate', methods=['POST'])
@login_required
def api_add_rating():
    data = request.json or {}
    profile_id = data.get('profile_id')
    content_id = data.get('content_id')
    rating = data.get('rating')
    review = data.get('review', '')

    if not all([profile_id, content_id, rating]):
        return jsonify({'status': 'error', 'message': 'Missing rating data.'}), 400

    max_query = "SELECT COALESCE(MAX(Ratings_Id), 0) + 1 AS next_id FROM ratings"
    max_result = execute_query(max_query)
    if is_db_error(max_result):
        log.error("Ratings max id error: %s", max_result.get('message'))
        return jsonify(max_result), 500
    next_id = max_result[0]['next_id'] if max_result and isinstance(max_result, list) and max_result else 1

    query = """
        INSERT INTO ratings (Ratings_Id, Profile_Id, Content_Id, Rating, Review_Text)
        VALUES (%s, %s, %s, %s, %s)
    """
    result = execute_query(query, (next_id, profile_id, content_id, rating, review))
    if is_db_error(result):
        log.error("Insert rating error: %s", result.get('message'))
        return jsonify(result), 500

    return jsonify({'status': 'success', 'message': 'Rating added successfully'})

# 5. Watchlist Management
@app.route('/api/watchlist/<int:profile_id>', methods=['GET'])
@login_required
def api_get_watchlist(profile_id):
    results = execute_procedure('sp_get_profile_watchlist', (profile_id,))
    if is_db_error(results):
        log.error("Get watchlist error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(normalize_proc_result(results))

@app.route('/api/watchlist/add', methods=['POST'])
@login_required
def api_add_to_watchlist():
    data = request.json or {}
    profile_id = data.get('profile_id')
    content_id = data.get('content_id')

    if not all([profile_id, content_id]):
        return jsonify({'status': 'error', 'message': 'Missing required fields'}), 400

    result = execute_procedure('sp_add_to_watchlist', (profile_id, content_id))
    if is_db_error(result):
        log.error("Add to watchlist error: %s", result.get('message'))
        return jsonify(result), 500
    return jsonify({'status': 'success', 'message': 'Added to watchlist'})

@app.route('/api/watchlist/remove/<int:watchlist_id>', methods=['DELETE'])
@login_required
def api_remove_from_watchlist(watchlist_id):
    result = execute_procedure('sp_remove_from_watchlist', (watchlist_id,))
    if is_db_error(result):
        log.error("Remove watchlist error: %s", result.get('message'))
        return jsonify(result), 500
    return jsonify({'status': 'success', 'message': 'Removed from watchlist'})

# 6. Recommendations
@app.route('/api/recommendations/<int:user_id>', methods=['GET'])
@login_required
def api_recommendations(user_id):
    results = execute_procedure('sp_get_user_recommendations', (user_id,))
    if is_db_error(results):
        log.error("Recommendations error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(normalize_proc_result(results))

# 7. User Management
@app.route('/api/users/all', methods=['GET'])
@admin_required
def api_all_users():
    results = execute_procedure('sp_get_all_users_status', ())
    if is_db_error(results):
        log.error("All users error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(normalize_proc_result(results))

# 8. Actor Information
@app.route('/api/actor/<int:actor_id>', methods=['GET'])
@login_required
def api_actor_filmography(actor_id):
    results = execute_procedure('sp_get_actor_filmography', (actor_id,))
    if is_db_error(results):
        log.error("Actor filmography error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(normalize_proc_result(results))

# 9. Genres
@app.route('/api/genres', methods=['GET'])
@login_required
def api_get_genres():
    query = "SELECT Genre_Id, Name FROM genre ORDER BY Name"
    results = execute_query(query)
    if is_db_error(results):
        log.error("Get genres error: %s", results.get('message'))
        return jsonify(results), 500
    return jsonify(results)

# SQL file listing & preview (admin only)
@app.route('/api/sqls', methods=['GET'])
@admin_required
def api_list_sqls():
    search_dirs = [BASE_DIR, os.path.join(BASE_DIR, "sql"), os.path.join(BASE_DIR, "sqls")]
    results = []
    seen = set()
    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for fname in sorted(os.listdir(d), reverse=True):
            if fname.lower().endswith(".sql") and fname not in seen:
                seen.add(fname)
                results.append({"name": fname, "path": os.path.relpath(os.path.join(d, fname), BASE_DIR)})
    return jsonify(results)

@app.route('/api/sql/<path:name>', methods=['GET'])
@admin_required
def api_get_sql(name):
    safe_name = os.path.basename(name)
    candidates = [
        os.path.join(BASE_DIR, safe_name),
        os.path.join(BASE_DIR, "sql", safe_name),
        os.path.join(BASE_DIR, "sqls", safe_name)
    ]
    for fp in candidates:
        if os.path.exists(fp) and fp.lower().endswith(".sql"):
            try:
                with open(fp, "r", encoding="utf-8") as fh:
                    content = fh.read()
                return jsonify({"name": safe_name, "content": content})
            except Exception as e:
                return jsonify({"error": str(e)}), 500
    return jsonify({"error": "SQL file not found"}), 404

# Upload endpoint (admin only)
@app.route('/api/upload', methods=['POST'])
@admin_required
def api_upload():
    uploaded = request.files.getlist("file") or request.files.getlist("files")
    if not uploaded:
        return jsonify({"error": "No files uploaded"}), 400

    saved = []
    for f in uploaded:
        if f and allowed_file(f.filename):
            fname = secure_filename(f.filename)
            dest = os.path.join(app.config["UPLOAD_FOLDER"], fname)
            f.save(dest)
            saved.append({"name": fname, "path": dest})
        else:
            return jsonify({"error": f"File not allowed: {f.filename}"}), 400

    return jsonify({"saved": saved}), 201

if __name__ == '__main__':
    log.info("Starting Flask server on http://127.0.0.1:5000")
    app.run(debug=True, port=5000)