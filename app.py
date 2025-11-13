from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, abort
from datetime import datetime, timedelta
import sqlite3
import os
import secrets 
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# --- Gmail SMTP Configuration (PLACEHOLDERS - YOU MUST REPLACE) ---
# NOTE: You MUST use an App Password generated from your Google Account settings
# for the password, as direct account passwords are often blocked for SMTP login.
GMAIL_ADDRESS = 'portalcampusnews@gmail.com'
GMAIL_APP_PASSWORD = 'umil vvkl blmh xknc' 
SMTP_SERVER = 'smtp.gmail.com'
SMTP_PORT = 587
# -------------------------------------------------------------------

app = Flask(__name__)
# Security Enhancement: Use a more secure configuration for key
# app.secret_key = secrets.token_hex(16)  # Kept for simplicity, but better loaded from environment
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32)) # Use a longer key and environment variable if possible
DATABASE = 'fac.db' 

# --- Configuration for file uploads ---
# Use os.path.join for better path handling across OS
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_RECEIPTS_FOLDER = os.path.join(BASE_DIR, 'static/uploads/receipts')
UPLOAD_PROJECTS_FOLDER = os.path.join(BASE_DIR, 'uploads/projects') 

ALLOWED_RECEIPT_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}
ALLOWED_PROJECT_EXTENSIONS = {'pdf', 'doc', 'docx', 'ppt', 'pptx'} 

app.config['UPLOAD_RECEIPTS_FOLDER'] = UPLOAD_RECEIPTS_FOLDER
app.config['UPLOAD_PROJECTS_FOLDER'] = UPLOAD_PROJECTS_FOLDER
# Set max file size to 16MB
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 

# Ensure upload folders exist
os.makedirs(UPLOAD_RECEIPTS_FOLDER, exist_ok=True)
os.makedirs(UPLOAD_PROJECTS_FOLDER, exist_ok=True)

def allowed_file(filename, allowed_extensions):
    """Checks if the uploaded file has an allowed extension."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions

# --- Email Helper Function ---
def send_email(to_email, subject, body):
    """Sends an email using Gmail's SMTP server or simulates if credentials are placeholders."""
    if GMAIL_ADDRESS == 'your_fss_portal_email@gmail.com' or GMAIL_APP_PASSWORD == 'your_generated_app_password':
        print(f"\n--- EMAIL SIMULATED (To enable, update GMAIL_ADDRESS/GMAIL_APP_PASSWORD) ---")
        print(f"To: {to_email}\nSubject: {subject}\nBody:\n{body.strip()}")
        print(f"--------------------------------------------------------------------------\n")
        return False 

    try:
        msg = MIMEMultipart('alternative')
        msg['From'] = GMAIL_ADDRESS
        msg['To'] = to_email
        msg['Subject'] = subject
        
        # Attach plain text version
        msg.attach(MIMEText(body, 'plain'))

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls() 
            server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
            server.sendmail(GMAIL_ADDRESS, to_email, msg.as_string())
        
        print(f"Successfully sent email to {to_email}")
        return True
    except Exception as e:
        print(f"Failed to send email to {to_email}. Error: {e}")
        return False
# --- End Email Helper Function ---

# --- Database Initialization ---
def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Cleaned SQL for users table creation
    # NOTE: In SQLite, BOOLEAN columns are stored as INTEGER (0 or 1).
    cursor.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    is_admin INTEGER DEFAULT 0,  -- Changed BOOLEAN to INTEGER for better SQLite compatibility
    phone_number TEXT,
    department TEXT,
    reg_number TEXT,
    needs_profile_update INTEGER DEFAULT 1 -- Changed BOOLEAN to INTEGER
)
''')

    # NEW STAFF TABLE - FIXED INDENTATION/FORMATTING FOR RELIABILITY
    # This addresses the potential traceback issue from the previous step.
    cursor.execute('''
CREATE TABLE IF NOT EXISTS staff (
    id INTEGER PRIMARY KEY AUTOINCREMENT, 
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    staff_id TEXT UNIQUE,  -- Added UNIQUE constraint for staff_id
    department TEXT
)
''')

    # Cleaned SQL for receipts table creation
    cursor.execute('''
CREATE TABLE IF NOT EXISTS receipts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    receipt_number TEXT NOT NULL UNIQUE,
    payment_date TEXT NOT NULL,
    amount REAL NOT NULL,
    status TEXT DEFAULT 'pending', 
    approved_date TEXT,
    access_expiry_date TEXT,
    receipt_filename TEXT, 
    FOREIGN KEY (user_id) REFERENCES users (id)
)
''')
    
    # Cleaned SQL for projects table creation
    cursor.execute('''
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    author TEXT NOT NULL,
    reg_number TEXT NOT NULL, 
    year INTEGER NOT NULL,
    project_filename TEXT NOT NULL UNIQUE, 
    uploaded_by_admin_id INTEGER, 
    upload_date TEXT NOT NULL,
    status TEXT DEFAULT 'pending', 
    approved_by_admin_id INTEGER, 
    approval_date TEXT, 
    FOREIGN KEY (uploaded_by_admin_id) REFERENCES users (id),
    FOREIGN KEY (approved_by_admin_id) REFERENCES users (id)
)
''')

    # Cleaned SQL for activities table creation
    cursor.execute('''
CREATE TABLE IF NOT EXISTS activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER, 
    activity_type TEXT NOT NULL,
    description TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    is_admin_action INTEGER DEFAULT 0,  -- Changed BOOLEAN to INTEGER
    FOREIGN KEY (user_id) REFERENCES users (id)
)
''')
    
    conn.commit()
    conn.close()

def get_db_connection():
    # Helper to simplify database connection
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row 
    return conn

# Ensure database is initialized when app starts
# Using a function ensures the connection is only created once on startup
with app.app_context():
    init_db()

# --- Helper function for logging activities ---
def log_activity(user_id, activity_type, description, is_admin_action=False):
    conn = get_db_connection()
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    # Use 1 for True, 0 for False for SQLite INTEGER column
    is_admin_action_int = 1 if is_admin_action else 0 
    conn.execute('INSERT INTO activities (user_id, activity_type, description, timestamp, is_admin_action) VALUES (?, ?, ?, ?, ?)',
                 (user_id, activity_type, description, timestamp, is_admin_action_int))
    conn.commit()
    conn.close()


# --- Staff Authentication Decorator ---
def staff_required(f):
    def wrap(*args, **kwargs):
        # Checks for the 'is_staff' flag in the session
        # Use session.get('is_staff') == True for clarity 
        if not session.get('staff_id') or session.get('is_staff') != True:
            flash('Staff access required to view this page.', 'error')
            # Assuming 'staff_login' is the route name for staff login page
            return redirect(url_for('staff_login'))
        return f(*args, **kwargs)
    wrap.__name__ = f.__name__
    return wrap
# --- Before Request: Authentication Check ---
@app.before_request
def check_auth():
    if request.path in ['/', '/login', '/register', '/admin/register', '/admin/login', '/subscribe,/staff/register,/staff/login'] or \
       request.path.startswith('/static/'): 
        return
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'error')
        return redirect(url_for('login'))
# --- Routes ---

@app.route('/')
def index():
    conn = get_db_connection()
    # Fetch the last five recently uploaded projects that are APPROVED
    recent_projects = conn.execute("SELECT * FROM projects WHERE status = 'approved' ORDER BY upload_date DESC LIMIT 5").fetchall()
    conn.close()
    # Renders the beautiful landing page with recent projects
    # NOTE: The template for this is assumed to be 'index.html' (based on render_template usage) 
    # but the user provided HTML file in the context is named fss_journal_portal.html. 
    # I will assume the backend uses index.html.
    return render_template('index.html', recent_projects=recent_projects)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['is_admin'] = bool(user['is_admin']) 
            
            # --- SEND LOGIN ALERT EMAIL ---
            email_subject = "Security Alert: Successful Login to FSS Portal"
            current_time = datetime.now().strftime('%Y-%m-%d at %H:%M:%S')
            email_body = f"""Dear {user['name']},

A successful login to your FSS Scholarly Journals account occurred at {current_time}.

If this was you, you can safely ignore this email.

If this was NOT you, please change your password immediately.

Sincerely,
FSS Portal Security Team
"""
            send_email(user['email'], email_subject, email_body)
            # ------------------------------

            flash('Login successful!', 'success')
            log_activity(user['id'], 'Login', f"User '{user['name']}' logged in.", is_admin_action=bool(user['is_admin']))
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'error')
            log_activity(None, 'Login Attempt Failed', f"Failed login attempt for email: {email}")
            
    # Assuming 'login.html' template exists
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('register'))

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute('INSERT INTO users (name, email, password_hash, is_admin) VALUES (?, ?, ?, ?)',
                           (name, email, hashed_password, False)) 
            user_id = cursor.lastrowid
            conn.commit()

            # --- SEND WELCOME EMAIL ---
            email_subject = "Welcome to FSS Scholarly Journals!"
            email_body = f"""Dear {name},

Welcome! Your account with the Faculty of Social Sciences Scholarly Journals portal has been successfully created.

You can now log in and subscribe to gain full access to our extensive archive of peer-reviewed articles.

Portal Link: {url_for('login', _external=True)}

Thank you for joining our research community.

Sincerely,
FSS Portal Team
"""
            send_email(email, email_subject, email_body)
            # --------------------------

            flash('Registration successful! Please log in.', 'success')
            log_activity(user_id, 'Registration', f"New user '{name}' registered with email: {email}")
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            # FIX: Rollback the transaction on the current connection to release the database lock
            conn.rollback() 
            
            flash('Email already registered. Please use a different email or log in.', 'error')
            log_activity(None, 'Registration Failed', f"Attempted registration with existing email: {email}")
        finally:
            conn.close()
            
    # Assuming 'register.html' template exists
    return render_template('register.html')

@app.route('/admin/register', methods=['GET', 'POST'])
def admin_register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('admin_register'))

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            # Registering as an admin user
            cursor.execute('INSERT INTO users (name, email, password_hash, is_admin) VALUES (?, ?, ?, ?)',
                           (name, email, hashed_password, True))
            user_id = cursor.lastrowid
            conn.commit()
            flash('Admin registration successful! Please log in with your admin credentials.', 'success')
            log_activity(user_id, 'Admin Registration', f"New admin '{name}' registered with email: {email}", is_admin_action=True)
            return redirect(url_for('admin_login')) # Redirect admin to the dedicated admin login page
        except sqlite3.IntegrityError:
            flash('Email already registered. Please use a different email or log in.', 'error')
            log_activity(None, 'Admin Registration Failed', f"Attempted admin registration with existing email: {email}")
        finally:
            conn.close()
    return render_template('admin_register.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user['password_hash'], password):
            if bool(user['is_admin']): # Check if the user is explicitly an admin
                session['user_id'] = user['id']
                session['user_name'] = user['name']
                session['is_admin'] = True
                flash('Admin login successful!', 'success')
                log_activity(user['id'], 'Admin Login', f"Admin '{user['name']}' logged in.", is_admin_action=True)
                return redirect(url_for('admin_receipts')) # Redirect to admin panel
            else:
                flash('You do not have administrative privileges. Please use the regular login.', 'error')
                log_activity(user['id'], 'Admin Login Failed', f"Non-admin user '{user['name']}' attempted admin login.", is_admin_action=False)
                return redirect(url_for('login')) # Redirect non-admin to regular login
        else:
            flash('Invalid email or password for admin access.', 'error')
            log_activity(None, 'Admin Login Attempt Failed', f"Failed admin login attempt for email: {email}")
    return render_template('admin_login.html')


@app.route('/dashboard')
def dashboard():
    """
    Displays the user dashboard, fetching profile completion status and 
    subscription access status.
    """
    user_id = session.get('user_id')

    if not user_id:
        flash('Please log in to view your dashboard.', 'error')
        return redirect(url_for('login'))

    conn = get_db_connection()
    
    # 1. Fetch user profile data and status
    user_row = conn.execute(
        "SELECT name, is_admin, needs_profile_update FROM users WHERE id = ?", 
        (user_id,)
    ).fetchone()
    
    if not user_row:
        conn.close()
        flash('User data not found. Please log in again.', 'error')
        return redirect(url_for('login'))
        
    user_name = user_row['name']
    # SQLite stores boolean as INTEGER (0/1), convert explicitly
    is_admin = bool(user_row['is_admin'])
    needs_profile_update = bool(user_row['needs_profile_update'])
    
    # Update session variables for the current request
    session['user_name'] = user_name
    session['is_admin'] = is_admin
    
    # 2. Check for active access (subscription status)
    receipt = conn.execute(
        "SELECT access_expiry_date FROM receipts WHERE user_id = ? AND status = 'approved' ORDER BY approved_date DESC LIMIT 1", 
        (user_id,)
    ).fetchone()
    
    conn.close()

    has_access = False
    access_expiry_date = "N/A"
    
    if receipt:
        try:
            # Assuming access_expiry_date is stored as YYYY-MM-DD string
            expiry_dt = datetime.strptime(receipt['access_expiry_date'], '%Y-%m-%d')
            if expiry_dt > datetime.now():
                has_access = True
                access_expiry_date = expiry_dt.strftime('%Y-%m-%d')
            elif not needs_profile_update:
                 # Flash expiry only if profile is complete, otherwise the profile alert takes precedence
                flash('Your access to projects has expired. Please submit a new receipt.', 'info')
        except ValueError:
            print("Error: access_expiry_date format in DB is invalid. Check database schema.")

    # MANDATORY PROFILE UPDATE ENFORCEMENT
    if needs_profile_update:
        flash('Action Required: Please complete your profile details below to gain full access to the dashboard and projects.', 'warning')
    
    log_activity(user_id, 'View Dashboard', f"User '{user_name}' viewed dashboard. Profile complete: {not needs_profile_update}.", is_admin_action=is_admin)

    # Pass all relevant data, including the profile status, to the template
    return render_template('dashboard.html',
                            user_name=user_name,
                            has_access=has_access,
                            access_expiry_date=access_expiry_date,
                            is_admin=is_admin, 
                            needs_profile_update=needs_profile_update, # NEW: Flag to control UI modal/access
                            receipt_status_message=flash_messages('receipt_status'))


@app.route('/update_profile', methods=['POST'])
def update_profile():
    """Handles the mandatory profile update form submission from the dashboard modal."""
    user_id = session.get('user_id')
    user_name = session.get('user_name', 'User')
    is_admin = session.get('is_admin', False)

    if not user_id:
        flash('Authentication error. Please log in.', 'error')
        return redirect(url_for('login'))

    phone_number = request.form.get('phone_number', '').strip()
    department = request.form.get('department', '').strip()
    reg_number = request.form.get('reg_number', '').strip()

    # Mandatory fields validation
    if not phone_number or not department:
        flash('Phone number and Department are required to update your profile.', 'error')
        return redirect(url_for('dashboard')) 

    conn = get_db_connection()
    try:
        # Update user profile details and set needs_profile_update to FALSE
        conn.execute('''
            UPDATE users SET 
                phone_number = ?, 
                department = ?, 
                reg_number = ?, 
                needs_profile_update = ? 
            WHERE id = ?
        ''', (phone_number, department, reg_number, 0, user_id)) # Use 0 for False in SQLite
        conn.commit()

        flash('Your profile has been successfully updated. You now have full dashboard access!', 'success')
        log_activity(user_id, 'Profile Update', f"User '{user_name}' completed mandatory profile update (Dept: {department}).", is_admin_action=is_admin)
    except Exception as e:
        conn.rollback()
        flash(f'An internal error occurred while updating your profile. Please try again.', 'error')
        print(f"Error updating profile for user {user_id}: {e}")
    finally:
        conn.close()

    return redirect(url_for('dashboard'))




@app.route('/profile')
def profile():
    """Fetches and displays the current logged-in user's profile details."""
    user_id = session.get('user_id')

    if not user_id:
        flash('Please log in to view your profile.', 'error')
        return redirect(url_for('login'))

    conn = get_db_connection()
    # Select all fields relevant to the user's profile
    user = conn.execute(
        "SELECT id, name, email, is_admin, phone_number, department, reg_number, needs_profile_update FROM users WHERE id = ?", 
        (user_id,)
    ).fetchone()
    conn.close()

    if not user:
        flash('User profile data could not be found.', 'error')
        session.pop('user_id', None) # Clear session if user somehow vanished
        return redirect(url_for('login'))

    log_activity(user_id, 'View Profile', f"User '{user['name']}' viewed their profile.", is_admin_action=bool(user['is_admin']))

    # Convert SQLite row object to a dictionary for easier access in the template
    user_data = dict(user)
    
    return render_template('profile.html', user=user_data)





@app.route('/submit_receipt', methods=['POST'])
def submit_receipt():
    user_id = session.get('user_id')
    user_name = session.get('user_name', 'User')
    if not user_id:
        flash('Please log in to submit a receipt.', 'error')
        return redirect(url_for('login'))

    receipt_number = request.form['receipt_number']
    payment_date = request.form['payment_date']
    amount = float(request.form['amount'])
    receipt_filename = None # Initialize filename variable

    # Handle file upload
    if 'receipt_file' in request.files:
        file = request.files['receipt_file']
        if file.filename == '':
            flash('No selected file for receipt.', 'error')
            log_activity(user_id, 'Receipt Submission Failed', f"User '{user_name}' attempted to submit receipt without a file.")
            return redirect(url_for('dashboard'))
        if file and allowed_file(file.filename, ALLOWED_RECEIPT_EXTENSIONS):
            filename = secure_filename(file.filename)
            # Append user_id and timestamp to filename to avoid clashes and provide uniqueness
            unique_filename = f"{user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
            file_path = os.path.join(app.config['UPLOAD_RECEIPTS_FOLDER'], unique_filename)
            try: # Added try-except for file saving
                file.save(file_path)
                receipt_filename = unique_filename
            except Exception as e:
                flash(f'Error saving receipt file: {e}', 'error')
                log_activity(user_id, 'Receipt Save Error', f"User '{user_name}' failed to save receipt file: {e}", is_admin_action=False)
                return redirect(url_for('dashboard'))
        else:
            flash('Invalid file type for receipt. Accepted: JPG, PNG, PDF.', 'error')
            log_activity(user_id, 'Receipt Submission Failed', f"User '{user_name}' attempted to upload invalid file type: {file.filename}")
            return redirect(url_for('dashboard'))
    else:
        flash('No receipt file provided.', 'error')
        log_activity(user_id, 'Receipt Submission Failed', f"User '{user_name}' attempted to submit receipt without file input.")
        return redirect(url_for('dashboard'))


    conn = get_db_connection()
    try:
        # Check if receipt number already exists
        existing_receipt = conn.execute('SELECT * FROM receipts WHERE receipt_number = ?', (receipt_number,)).fetchone()
        if existing_receipt:
            flash('This receipt number has already been submitted. Please check your details.', 'error')
            log_activity(user_id, 'Receipt Submission Failed', f"User '{user_name}' attempted to submit duplicate receipt: {receipt_number}")
            # Clean up the file if DB insert fails due to uniqueness constraint
            if receipt_filename and 'file_path' in locals() and os.path.exists(file_path): # Ensure file_path is defined here
                os.remove(file_path)
        else:
            conn.execute('INSERT INTO receipts (user_id, receipt_number, payment_date, amount, status, receipt_filename) VALUES (?, ?, ?, ?, ?, ?)',
                         (user_id, receipt_number, payment_date, amount, 'pending', receipt_filename))
            conn.commit()
            flash('Receipt submitted successfully! Awaiting admin approval.', 'success', 'receipt_status') # Use a category for specific flash messages
            log_activity(user_id, 'Receipt Submission', f"User '{user_name}' submitted receipt: {receipt_number} with file {receipt_filename} for amount {amount}")
    except Exception as e:
        # If an error occurs after saving the file but before DB commit, you might want to delete the saved file.
        if receipt_filename and 'file_path' in locals() and os.path.exists(file_path): # Check if file_path exists in scope
            os.remove(file_path)
        flash(f'Error submitting receipt: {e}', 'error')
        log_activity(user_id, 'Receipt Submission Error', f"User '{user_name}' encountered error submitting receipt: {e}")
    finally:
        conn.close()
    return redirect(url_for('dashboard'))

# --- Admin Routes ---
@app.route('/admin/receipts')
def admin_receipts():
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    user_id = session.get('user_id')
    user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    # Fetch pending receipts with user email and receipt filename
    pending_receipts = conn.execute("SELECT r.*, u.email as user_email FROM receipts r JOIN users u ON r.user_id = u.id WHERE r.status = 'pending'").fetchall()
    # Fetch all receipts with user email and receipt filename
    all_receipts = conn.execute("SELECT r.*, u.email as user_email FROM receipts r JOIN users u ON r.user_id = u.id ORDER BY r.approved_date DESC, r.status ASC").fetchall()
    conn.close()

    log_activity(user_id, 'View Admin Receipts', f"Admin '{user_name}' viewed receipt management page.", is_admin_action=True)
    return render_template('admin_receipts.html', pending_receipts=pending_receipts, all_receipts=all_receipts)

@app.route('/admin/approve_receipt/<int:receipt_id>', methods=['POST'])
def approve_receipt(receipt_id):
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    try:
        # Get receipt details
        receipt = conn.execute('SELECT * FROM receipts WHERE id = ?', (receipt_id,)).fetchone()
        if not receipt:
            flash('Receipt not found.', 'error')
            log_activity(admin_user_id, 'Receipt Approval Failed', f"Admin '{admin_user_name}' attempted to approve non-existent receipt ID: {receipt_id}", is_admin_action=True)
            return redirect(url_for('admin_receipts'))

        # Calculate expiry date (3 months from now)
        approved_date = datetime.now()
        access_expiry_date = (approved_date + timedelta(days=90)).strftime('%Y-%m-%d') # Approx 3 months

        conn.execute('UPDATE receipts SET status = ?, approved_date = ?, access_expiry_date = ? WHERE id = ?',
                     ('approved', approved_date.strftime('%Y-%m-%d'), access_expiry_date, receipt_id))
        conn.commit()
        flash(f'Receipt {receipt_id} approved. Access granted until {access_expiry_date}.', 'success')
        log_activity(admin_user_id, 'Receipt Approved', f"Admin '{admin_user_name}' approved receipt ID: {receipt_id} for user ID: {receipt['user_id']}. Access granted until {access_expiry_date}.", is_admin_action=True)
    except Exception as e:
        flash(f'Error approving receipt: {e}', 'error')
        log_activity(admin_user_id, 'Receipt Approval Error', f"Admin '{admin_user_name}' encountered error approving receipt ID: {receipt_id}: {e}", is_admin_action=True)
    finally:
        conn.close()
    return redirect(url_for('admin_receipts'))

@app.route('/admin/reject_receipt/<int:receipt_id>', methods=['POST'])
def reject_receipt(receipt_id):
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    try:
        # Get receipt details for logging
        receipt = conn.execute('SELECT user_id, receipt_filename FROM receipts WHERE id = ?', (receipt_id,)).fetchone()

        conn.execute('UPDATE receipts SET status = ?, approved_date = NULL, access_expiry_date = NULL WHERE id = ?',
                     ('rejected', receipt_id))
        conn.commit()
        flash(f'Receipt {receipt_id} rejected.', 'warning')
        user_info = f" for user ID: {receipt['user_id']}" if receipt else ""
        log_activity(admin_user_id, 'Receipt Rejected', f"Admin '{admin_user_name}' rejected receipt ID: {receipt_id}{user_info}.", is_admin_action=True)

        # Optionally delete the file if the receipt is rejected
        if receipt and receipt['receipt_filename']:
            file_path = os.path.join(app.config['UPLOAD_RECEIPTS_FOLDER'], receipt['receipt_filename'])
            if os.path.exists(file_path):
                os.remove(file_path)
                log_activity(admin_user_id, 'File Deleted', f"Receipt file '{receipt['receipt_filename']}' deleted upon rejection of receipt ID {receipt_id}.", is_admin_action=True)

    except Exception as e:
        flash(f'Error rejecting receipt: {e}', 'error')
        log_activity(admin_user_id, 'Receipt Rejection Error', f"Admin '{admin_user_name}' encountered error rejecting receipt ID: {receipt_id}: {e}", is_admin_action=True)
    finally:
        conn.close()
    return redirect(url_for('admin_receipts'))

# --- User Project Upload Route ---
@app.route('/upload_project', methods=['GET', 'POST'])
def upload_project():
    # Only logged-in users can upload projects, not just admins
    user_id = session.get('user_id')
    user_name = session.get('user_name', 'User')
    is_admin = session.get('is_admin', False) # Check if uploader is admin for logging purposes

    if not user_id:
        flash('Please log in to upload a project.', 'error')
        return redirect(url_for('login'))

    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        author = request.form['author']
        reg_number = request.form['reg_number'] # Get the registration number
        year = request.form['year']
        project_filename = None

        if 'project_file' not in request.files:
            flash('No project file part in the request.', 'error')
            log_activity(user_id, 'Project Upload Failed', f"User '{user_name}' attempted upload without file part.", is_admin_action=is_admin)
            return redirect(url_for('upload_project'))

        file = request.files['project_file']

        if file.filename == '':
            flash('No selected file for project.', 'error')
            log_activity(user_id, 'Project Upload Failed', f"User '{user_name}' attempted upload with empty filename.", is_admin_action=is_admin)
            return redirect(url_for('upload_project'))

        if file and allowed_file(file.filename, ALLOWED_PROJECT_EXTENSIONS):
            filename = secure_filename(file.filename)
            # Prepend user_id and timestamp to filename for uniqueness and traceability
            unique_filename = f"{user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
            file_path = os.path.join(app.config['UPLOAD_PROJECTS_FOLDER'], unique_filename)
            
            try:
                file.save(file_path)
                project_filename = unique_filename
            except Exception as e:
                flash(f'Error saving project file: {e}', 'error')
                log_activity(user_id, 'Project Upload Error', f"User '{user_name}' failed to save file: {e}", is_admin_action=is_admin)
                return redirect(url_for('upload_project'))
            
            conn = get_db_connection()
            try:
                cursor = conn.cursor()
                
                project_status = 'pending'
                approved_by_admin_id = None
                approval_date = None

                if is_admin:
                    project_status = 'approved'
                    approved_by_admin_id = user_id # Admin who uploaded also approved
                    approval_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    flash_message = 'Project uploaded and automatically approved!'
                    log_description = f"Admin '{user_name}' uploaded and approved project: '{title}' ({project_filename})."
                else:
                    flash_message = 'Project uploaded successfully! It is now awaiting admin approval.'
                    log_description = f"User '{user_name}' uploaded project: '{title}' ({project_filename}). Status: pending."

                cursor.execute(
                    'INSERT INTO projects (title, description, author, reg_number, year, project_filename, uploaded_by_admin_id, upload_date, status, approved_by_admin_id, approval_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (title, description, author, reg_number, year, project_filename, user_id, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), project_status, approved_by_admin_id, approval_date)
                )
                conn.commit()
                flash(flash_message, 'success')
                log_activity(user_id, 'Project Upload', log_description, is_admin_action=is_admin)
                return redirect(url_for('upload_project'))
            except sqlite3.IntegrityError:
                flash('A project with this filename already exists. Please rename the file or check existing projects.', 'error')
                # Clean up the file if DB insert fails due to uniqueness constraint
                if os.path.exists(file_path):
                    os.remove(file_path)
                log_activity(user_id, 'Project Upload Failed', f"User '{user_name}' tried to upload duplicate project file: {project_filename}", is_admin_action=is_admin)
            except Exception as e:
                flash(f'Error saving project details to database: {e}', 'error')
                # Clean up the file if DB insert fails
                if os.path.exists(file_path):
                    os.remove(file_path)
                log_activity(user_id, 'Project Upload Error', f"User '{user_name}' failed to save project details to DB: {e}", is_admin_action=is_admin)
            finally:
                conn.close()
        else:
            flash('Invalid project file type. Accepted: PDF, DOC, DOCX, PPT, PPTX.', 'error')
            log_activity(user_id, 'Project Upload Failed', f"User '{user_name}' attempted to upload invalid project file type: {file.filename}", is_admin_action=is_admin)

    return render_template('upload_project.html', now=datetime.now()) # Pass datetime object for max year

# --- Admin Project Management Routes ---
@app.route('/admin/manage_projects')
def admin_manage_projects():
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    # Fetch all projects, joining with users table to get uploader's email
    projects = conn.execute('''
        SELECT p.*, u.email as uploader_email
        FROM projects p
        LEFT JOIN users u ON p.uploaded_by_admin_id = u.id
        ORDER BY p.upload_date DESC
    ''').fetchall()
    conn.close()

    log_activity(admin_user_id, 'View Project Management', f"Admin '{admin_user_name}' viewed project management page.", is_admin_action=True)
    return render_template('admin_manage_projects.html', projects=projects)

@app.route('/admin/edit_project/<int:project_id>', methods=['GET', 'POST'])
def admin_edit_project(project_id):
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')
    conn = get_db_connection()
    project = conn.execute('SELECT * FROM projects WHERE id = ?', (project_id,)).fetchone()

    if not project:
        flash('Project not found.', 'error')
        log_activity(admin_user_id, 'Edit Project Failed', f"Admin '{admin_user_name}' attempted to edit non-existent project ID: {project_id}", is_admin_action=True)
        conn.close()
        return redirect(url_for('admin_manage_projects'))

    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        author = request.form['author']
        reg_number = request.form['reg_number'] # Retrieve reg_number
        year = request.form['year']
        new_file = request.files.get('project_file') # Use .get to handle no file submitted
        
        updated_project_filename = project['project_filename'] # Default to existing filename

        if new_file and new_file.filename != '':
            if allowed_file(new_file.filename, ALLOWED_PROJECT_EXTENSIONS):
                filename = secure_filename(new_file.filename)
                unique_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
                file_path = os.path.join(app.config['UPLOAD_PROJECTS_FOLDER'], unique_filename)
                
                try:
                    new_file.save(file_path)
                    # Delete old file if new one is successfully saved
                    old_file_path = os.path.join(app.config['UPLOAD_PROJECTS_FOLDER'], project['project_filename'])
                    if os.path.exists(old_file_path):
                        os.remove(old_file_path)
                        log_activity(admin_user_id, 'Project File Delete', f"Admin '{admin_user_name}' deleted old file '{project['project_filename']}' for project ID: {project_id}.", is_admin_action=True)
                    updated_project_filename = unique_filename
                except Exception as e:
                    flash(f'Error saving new project file: {e}', 'error')
                    log_activity(admin_user_id, 'Project Edit Error', f"Admin '{admin_user_name}' failed to save new file for project ID: {project_id}: {e}", is_admin_action=True)
                    conn.close()
                    return redirect(url_for('admin_edit_project', project_id=project_id))
            else:
                flash('Invalid new project file type. Accepted: PDF, DOC, DOCX, PPT, PPTX.', 'error')
                log_activity(admin_user_id, 'Project Edit Failed', f"Admin '{admin_user_name}' attempted to upload invalid file type for project ID: {project_id}.", is_admin_action=True)
                conn.close()
                return redirect(url_for('admin_edit_project', project_id=project_id))

        try:
            conn.execute('''
                UPDATE projects SET title = ?, description = ?, author = ?, reg_number = ?, year = ?, project_filename = ?
                WHERE id = ?
            ''', (title, description, author, reg_number, year, updated_project_filename, project_id)) # Include reg_number in update
            conn.commit()
            flash('Project updated successfully!', 'success')
            log_activity(admin_user_id, 'Edit Project', f"Admin '{admin_user_name}' updated project ID: {project_id} ('{title}').", is_admin_action=True)
            return redirect(url_for('admin_manage_projects'))
        except Exception as e:
            flash(f'Error updating project in database: {e}', 'error')
            log_activity(admin_user_id, 'Project Edit Error', f"Admin '{admin_user_name}' failed to update project ID: {project_id} in DB: {e}", is_admin_action=True)
            # If DB update failed after new file was saved, try to clean up the new file
            if new_file and new_file.filename != '' and os.path.exists(file_path) and updated_project_filename != project['project_filename']:
                os.remove(file_path)
                log_activity(admin_user_id, 'New Project File Cleanup', f"Admin '{admin_user_name}' cleaned up new file '{unique_filename}' after DB update failure.", is_admin_action=True)
        finally:
            conn.close()

    # GET request: render the edit form
    conn.close() # Close connection after fetching for GET request
    return render_template('admin_edit_project.html', project=project, now=datetime.now())


@app.route('/admin/delete_project/<int:project_id>', methods=['POST'])
def admin_delete_project(project_id):
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    project = conn.execute('SELECT * FROM projects WHERE id = ?', (project_id,)).fetchone()

    if not project:
        flash('Project not found.', 'error')
        log_activity(admin_user_id, 'Delete Project Failed', f"Admin '{admin_user_name}' attempted to delete non-existent project ID: {project_id}", is_admin_action=True)
        conn.close()
        return redirect(url_for('admin_manage_projects'))

    try:
        # Delete the file first
        if project['project_filename']:
            file_path = os.path.join(app.config['UPLOAD_PROJECTS_FOLDER'], project['project_filename'])
            if os.path.exists(file_path):
                os.remove(file_path)
                log_activity(admin_user_id, 'Project File Delete', f"Admin '{admin_user_name}' deleted file '{project['project_filename']}' for project ID: {project_id}.", is_admin_action=True)
            else:
                flash(f"Warning: Project file '{project['project_filename']}' not found on server.", 'warning')
                log_activity(admin_user_id, 'Project File Missing', f"Admin '{admin_user_name}' attempted to delete missing file '{project['project_filename']}' for project ID: {project_id}.", is_admin_action=True)

        # Then delete the record from the database
        conn.execute('DELETE FROM projects WHERE id = ?', (project_id,))
        conn.commit()
        flash(f"Project '{project['title']}' (ID: {project_id}) deleted successfully.", 'success')
        log_activity(admin_user_id, 'Delete Project', f"Admin '{admin_user_name}' deleted project ID: {project_id} ('{project['title']}').", is_admin_action=True)

    except Exception as e:
        flash(f'Error deleting project: {e}', 'error')
        log_activity(admin_user_id, 'Delete Project Error', f"Admin '{admin_user_name}' encountered error deleting project ID: {project_id}: {e}", is_admin_action=True)
    finally:
        conn.close()
    return redirect(url_for('admin_manage_projects'))

# Place this function before the routes that use it, e.g., before @app.route('/')

def is_user_authorized_for_projects(user_id):
    """
    Checks if a user is an admin or has a current, unexpired, approved receipt.
    """
    if not user_id:
        return False

    conn = get_db_connection()
    user = conn.execute('SELECT is_admin FROM users WHERE id = ?', (user_id,)).fetchone()

    if not user:
        conn.close()
        return False

    # 1. Admin access
    if user['is_admin'] == 1:
        conn.close()
        return True

    # 2. Regular user access (check for approved, unexpired receipt)
    current_date = datetime.now().strftime('%Y-%m-%d')
    
    # Check for any approved receipt where access_expiry_date is in the future
    # Status must be 'approved'
    receipt_access = conn.execute('''
        SELECT id FROM receipts 
        WHERE user_id = ? 
        AND status = 'approved'
        AND access_expiry_date > ?
    ''', (user_id, current_date)).fetchone()
    
    conn.close()
    
    return receipt_access is not None

# --- NEW ROUTE ---

@app.route('/projects')
def projects():
    """
    Displays all approved projects. Access is granted to Admins 
    and Regular Users with a valid, unexpired access receipt.
    """
    user_id = session.get('user_id')
    
    if not user_id:
        flash('Please log in to view the published projects.', 'danger')
        return redirect(url_for('login')) # Assuming you have a 'login' route

    # Use the authorization helper
    if not is_user_authorized_for_projects(user_id):
        flash('You do not have access to view published projects. Access is granted to Admins or users with an active, approved payment receipt.', 'warning')
        return redirect(url_for('dashboard')) # Redirect to user dashboard or home

    conn = get_db_connection()
    try:
        # Fetch all projects that have been approved
        projects = conn.execute('''
            SELECT 
                p.id, p.title, p.description, p.author, p.reg_number, p.year, p.upload_date, 
                p.project_filename, u.name as uploader_name
            FROM projects p
            JOIN users u ON p.uploaded_by_admin_id = u.id OR (p.uploaded_by_admin_id IS NULL AND p.reg_number = u.reg_number)
            WHERE p.status = 'approved'
            ORDER BY p.upload_date DESC
        ''').fetchall()
    except Exception as e:
        flash(f"An error occurred while fetching projects: {e}", 'danger')
        projects = []
    finally:
        conn.close()

    return render_template('projects.html', projects=projects)

@app.route('/projects/download/<filename>')
def download_project(filename):
    """
    Allows download of an approved project file. Checks authorization before serving.
    """
    user_id = session.get('user_id')
    
    if not is_user_authorized_for_projects(user_id):
        flash('You must be logged in and authorized to download project files.', 'danger')
        abort(403) # Forbidden

    # Check if the project is approved before allowing download
    conn = get_db_connection()
    project = conn.execute('SELECT status FROM projects WHERE project_filename = ?', (filename,)).fetchone()
    conn.close()

    if project and project['status'] == 'approved':
        # Safely serve the file from the configured folder
        try:
            return send_from_directory(app.config['UPLOAD_PROJECTS_FOLDER'], filename, as_attachment=True)
        except FileNotFoundError:
            abort(404)
    
    flash('The requested project is not approved or does not exist.', 'warning')
    abort(404)
@app.route('/logout')
def logout():
    user_id = session.get('user_id')
    user_name = session.get('user_name', 'User')
    is_admin = session.get('is_admin', False)

    if user_id: # Only log if a user was actually logged in
        log_activity(user_id, 'Logout', f"User '{user_name}' logged out.", is_admin_action=is_admin)

    session.pop('user_id', None)
    session.pop('user_name', None)
    session.pop('is_admin', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# --- Admin Activity Log Route ---
@app.route('/admin/activities')
def admin_activities():
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    conn = get_db_connection()
    # Fetch activities, join with users to get email
    activities = conn.execute('''
        SELECT a.*, u.email as user_email
        FROM activities a
        LEFT JOIN users u ON a.user_id = u.id
        ORDER BY a.timestamp DESC
    ''').fetchall()
    conn.close()

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')
    log_activity(admin_user_id, 'View Activity Log', f"Admin '{admin_user_name}' viewed activity logs.", is_admin_action=True)

    return render_template('admin_activities.html', activities=activities)

# --- Admin User Management Routes ---
@app.route('/admin/users')
def admin_users():
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    # Fetch all users, excluding the currently logged-in admin from the deletion list
    users = conn.execute("SELECT id, name, email, is_admin FROM users ORDER BY name ASC").fetchall()
    conn.close()

    log_activity(admin_user_id, 'View User Management', f"Admin '{admin_user_name}' viewed user management page.", is_admin_action=True)
    return render_template('admin_users.html', users=users, current_admin_id=admin_user_id) # Pass current_admin_id

@app.route('/admin/edit_user/<int:user_id>', methods=['GET', 'POST'])
def admin_edit_user(user_id):
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    user = conn.execute('SELECT id, name, email, is_admin FROM users WHERE id = ?', (user_id,)).fetchone()

    if not user:
        flash('User not found.', 'error')
        log_activity(admin_user_id, 'Edit User Failed', f"Admin '{admin_user_name}' attempted to edit non-existent user ID: {user_id}", is_admin_action=True)
        conn.close()
        return redirect(url_for('admin_users'))

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        is_admin = 'is_admin' in request.form
        password = request.form.get('password') # Optional password change
        confirm_password = request.form.get('confirm_password')

        if password and password != confirm_password:
            flash('Passwords do not match.', 'error')
            conn.close()
            return render_template('admin_edit_user.html', user=user)

        try:
            update_query = 'UPDATE users SET name = ?, email = ?, is_admin = ?'
            params = [name, email, is_admin]

            if password:
                hashed_password = generate_password_hash(password)
                update_query += ', password_hash = ?'
                params.append(hashed_password)

            update_query += ' WHERE id = ?'
            params.append(user_id)

            conn.execute(update_query, tuple(params))
            conn.commit()
            flash(f'User {user["name"]} (ID: {user_id}) updated successfully!', 'success')
            log_activity(admin_user_id, 'Edit User', f"Admin '{admin_user_name}' updated user ID: {user_id} ('{name}'). Admin status: {is_admin}.", is_admin_action=True)
            return redirect(url_for('admin_users'))
        except sqlite3.IntegrityError:
            flash('Email already in use by another user.', 'error')
            log_activity(admin_user_id, 'Edit User Failed', f"Admin '{admin_user_name}' failed to update user ID: {user_id} due to duplicate email.", is_admin_action=True)
        except Exception as e:
            flash(f'Error updating user: {e}', 'error')
            log_activity(admin_user_id, 'Edit User Error', f"Admin '{admin_user_name}' encountered error updating user ID: {user_id}: {e}", is_admin_action=True)
        finally:
            conn.close()

    # GET request: render the edit form
    conn.close()
    return render_template('admin_edit_user.html', user=user)


@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
def admin_delete_user(user_id):
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    user = conn.execute('SELECT id, name, email, is_admin FROM users WHERE id = ?', (user_id,)).fetchone()

    if not user:
        flash('User not found.', 'error')
        log_activity(admin_user_id, 'Delete User Failed', f"Admin '{admin_user_name}' attempted to delete non-existent user ID: {user_id}", is_admin_action=True)
        conn.close()
        return redirect(url_for('admin_users'))

    # Prevent admin from deleting their own account
    if user_id == admin_user_id:
        flash('You cannot delete your own admin account.', 'error')
        log_activity(admin_user_id, 'Self-Delete Attempt Failed', f"Admin '{admin_user_name}' attempted to delete their own account ID: {user_id}.", is_admin_action=True)
        conn.close()
        return redirect(url_for('admin_users'))
    
    # Prevent deletion if it's the last admin account
    admin_count = conn.execute("SELECT COUNT(*) FROM users WHERE is_admin = TRUE").fetchone()[0]
    if user['is_admin'] and admin_count == 1:
        flash('Cannot delete the last admin account. There must be at least one admin.', 'error')
        log_activity(admin_user_id, 'Delete User Failed', f"Admin '{admin_user_name}' attempted to delete the last admin account: {user_id}.", is_admin_action=True)
        conn.close()
        return redirect(url_for('admin_users'))

    try:
        # Before deleting the user, consider what should happen to their associated data (receipts).
        # For simplicity, here we'll delete associated receipts. In a real app, you might
        # set user_id to NULL, or transfer ownership, or prevent deletion if active data exists.
        conn.execute('DELETE FROM receipts WHERE user_id = ?', (user_id,))
        log_activity(admin_user_id, 'Associated Data Delete', f"Admin '{admin_user_name}' deleted receipts for user ID: {user_id} before user deletion.", is_admin_action=True)

        conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()
        flash(f"User '{user['name']}' (ID: {user_id}) and associated data deleted successfully.", 'success')
        log_activity(admin_user_id, 'Delete User', f"Admin '{admin_user_name}' deleted user ID: {user_id} ('{user['name']}').", is_admin_action=True)

    except Exception as e:
        flash(f'Error deleting user: {e}', 'error')
        log_activity(admin_user_id, 'Delete User Error', f"Admin '{admin_user_name}' encountered error deleting user ID: {user_id}: {e}", is_admin_action=True)
    finally:
        conn.close()
    return redirect(url_for('admin_users'))

# --- Admin Manage Access Routes ---
@app.route('/admin/manage_access')
def admin_manage_access():
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    users_data = conn.execute("SELECT id, name, email FROM users ORDER BY name ASC").fetchall()
    
    users_with_access_status = []
    for user_row in users_data:
        user_dict = dict(user_row)
        
        # Check for the latest approved receipt for this user
        latest_receipt = conn.execute(
            "SELECT status, approved_date, access_expiry_date FROM receipts WHERE user_id = ? ORDER BY approved_date DESC, id DESC LIMIT 1",
            (user_dict['id'],)
        ).fetchone()

        user_dict['has_active_access'] = False
        user_dict['access_expiry_date'] = 'N/A'

        if latest_receipt:
            if latest_receipt['status'] == 'approved' and latest_receipt['access_expiry_date']:
                expiry_dt = datetime.strptime(latest_receipt['access_expiry_date'], '%Y-%m-%d')
                if expiry_dt > datetime.now():
                    user_dict['has_active_access'] = True
                    user_dict['access_expiry_date'] = expiry_dt.strftime('%Y-%m-%d')
                else:
                    user_dict['access_expiry_date'] = latest_receipt['access_expiry_date'] + ' (Expired)'
            elif latest_receipt['status'] == 'ended':
                user_dict['access_expiry_date'] = 'Access Ended'
            elif latest_receipt['status'] == 'rejected':
                user_dict['access_expiry_date'] = 'Receipt Rejected'
            elif latest_receipt['status'] == 'pending':
                user_dict['access_expiry_date'] = 'Receipt Pending'


        users_with_access_status.append(user_dict)
    conn.close()

    log_activity(admin_user_id, 'View Manage Access', f"Admin '{admin_user_name}' viewed user access management page.", is_admin_action=True)
    return render_template('admin_manage_access.html', users=users_with_access_status)


# --- Admin Grant Access Action Route (POST only) ---
@app.route('/admin/grant_access', methods=['POST'])
def admin_grant_access():
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    user_id_to_grant = request.form.get('user_id')
    if not user_id_to_grant:
        flash('No user selected for access grant.', 'error')
        log_activity(admin_user_id, 'Grant Access Failed', f"Admin '{admin_user_name}' attempted to grant access without selecting a user.", is_admin_action=True)
        return redirect(url_for('admin_manage_access')) # Redirect to the new manage access page

    try:
        user_id_to_grant = int(user_id_to_grant)
    except ValueError:
        flash('Invalid user ID provided.', 'error')
        log_activity(admin_user_id, 'Grant Access Failed', f"Admin '{admin_user_name}' provided invalid user ID format: {request.form.get('user_id')}", is_admin_action=True)
        return redirect(url_for('admin_manage_access')) # Redirect to the new manage access page
    
    conn = get_db_connection()
    target_user = conn.execute('SELECT id, name FROM users WHERE id = ?', (user_id_to_grant,)).fetchone()
    
    if not target_user:
        flash('User not found.', 'error')
        log_activity(admin_user_id, 'Grant Access Failed', f"Admin '{admin_user_name}' attempted to grant access to non-existent user ID: {user_id_to_grant}", is_admin_action=True)
        conn.close()
        return redirect(url_for('admin_manage_access')) # Redirect to the new manage access page

    # Check if the user already has active access (or any unexpired receipt)
    latest_active_receipt = conn.execute(
        "SELECT access_expiry_date FROM receipts WHERE user_id = ? AND status = 'approved' AND access_expiry_date > ? ORDER BY approved_date DESC LIMIT 1",
        (user_id_to_grant, datetime.now().strftime('%Y-%m-%d'))
    ).fetchone()
    
    if latest_active_receipt:
        expiry_dt = datetime.strptime(latest_active_receipt['access_expiry_date'], '%Y-%m-%d')
        flash(f"User '{target_user['name']}' already has active access until {expiry_dt.strftime('%Y-%m-%d')}.", 'info')
        log_activity(admin_user_id, 'Grant Access Info', f"Admin '{admin_user_name}' tried to grant access to user '{target_user['name']}' (ID: {user_id_to_grant}) who already has active access.", is_admin_action=True)
        conn.close()
        return redirect(url_for('admin_manage_access')) # Redirect to the new manage access page

    # Generate a dummy receipt number and amount for administrative grants
    dummy_receipt_number = f"ADMIN-GRANT-{target_user['id']}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    dummy_amount = 0.00 # Set to 0 as it's an admin grant, not a user payment
    
    approved_date = datetime.now()
    # Grant access for 1 year
    access_expiry_date = (approved_date + timedelta(days=365)).strftime('%Y-%m-%d')

    try:
        conn.execute(
            'INSERT INTO receipts (user_id, receipt_number, payment_date, amount, status, approved_date, access_expiry_date, receipt_filename) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (user_id_to_grant, dummy_receipt_number, approved_date.strftime('%Y-%m-%d'), dummy_amount, 'approved', approved_date.strftime('%Y-%m-%d'), access_expiry_date, None)
        )
        conn.commit()
        flash(f"Access granted to user '{target_user['name']}' until {access_expiry_date}!", 'success')
        log_activity(admin_user_id, 'Access Granted', f"Admin '{admin_user_name}' granted access to user '{target_user['name']}' (ID: {user_id_to_grant}) until {access_expiry_date}.", is_admin_action=True)
    except sqlite3.IntegrityError:
        flash(f"Error: A system-generated receipt number collision occurred for user {target_user['name']}. Please try again.", 'error')
        log_activity(admin_user_id, 'Grant Access Error', f"Admin '{admin_user_name}' encountered unique constraint error when granting access to user {target_user['name']}.", is_admin_action=True)
    except Exception as e:
        flash(f'Error granting access: {e}', 'error')
        log_activity(admin_user_id, 'Grant Access Error', f"Admin '{admin_user_name}' encountered error granting access to user ID: {user_id_to_grant}: {e}", is_admin_action=True)
    finally:
        conn.close()
    return redirect(url_for('admin_manage_access')) # Always redirect to the new manage access page


# --- Admin End Access Route ---
@app.route('/admin/end_access', methods=['POST'])
def admin_end_access():
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    user_id_to_end_access = request.form.get('user_id')
    if not user_id_to_end_access:
        flash('No user selected to end access for.', 'error')
        log_activity(admin_user_id, 'End Access Failed', f"Admin '{admin_user_name}' attempted to end access without selecting a user.", is_admin_action=True)
        return redirect(url_for('admin_manage_access'))

    try:
        user_id_to_end_access = int(user_id_to_end_access)
    except ValueError:
        flash('Invalid user ID provided.', 'error')
        log_activity(admin_user_id, 'End Access Failed', f"Admin '{admin_user_name}' provided invalid user ID format: {request.form.get('user_id')}", is_admin_action=True)
        return redirect(url_for('admin_manage_access'))
    
    conn = get_db_connection()
    target_user = conn.execute('SELECT id, name FROM users WHERE id = ?', (user_id_to_end_access,)).fetchone()

    if not target_user:
        flash('User not found.', 'error')
        log_activity(admin_user_id, 'End Access Failed', f"Admin '{admin_user_name}' attempted to end access for non-existent user ID: {user_id_to_end_access}", is_admin_action=True)
        conn.close()
        return redirect(url_for('admin_manage_access'))

    try:
        # Find the latest approved (and not yet expired/ended) receipt for this user
        latest_active_receipt = conn.execute(
            "SELECT id FROM receipts WHERE user_id = ? AND status = 'approved' AND access_expiry_date > ? ORDER BY approved_date DESC LIMIT 1",
            (user_id_to_end_access, datetime.now().strftime('%Y-%m-%d'))
        ).fetchone()

        if latest_active_receipt:
            # Set the status to 'ended' and the expiry date to yesterday to ensure immediate revocation
            ended_date = datetime.now() - timedelta(days=1)
            conn.execute(
                'UPDATE receipts SET status = ?, access_expiry_date = ? WHERE id = ?',
                ('ended', ended_date.strftime('%Y-%m-%d'), latest_active_receipt['id'])
            )
            conn.commit()
            flash(f"Access for user '{target_user['name']}' has been successfully ended.", 'success')
            log_activity(admin_user_id, 'Access Ended', f"Admin '{admin_user_name}' ended access for user '{target_user['name']}' (ID: {user_id_to_end_access}).", is_admin_action=True)
        else:
            flash(f"User '{target_user['name']}' does not have any active access to end.", 'info')
            log_activity(admin_user_id, 'End Access Info', f"Admin '{admin_user_name}' attempted to end access for user '{target_user['name']}' (ID: {user_id_to_end_access}) who has no active access.", is_admin_action=True)
    except Exception as e:
        flash(f'Error ending access: {e}', 'error')
        log_activity(admin_user_id, 'End Access Error', f"Admin '{admin_user_name}' encountered error ending access for user ID: {user_id_to_end_access}: {e}", is_admin_action=True)
    finally:
        conn.close()
    
    return redirect(url_for('admin_manage_access'))


# --- Admin Pending Projects Route ---
@app.route('/admin/pending_projects')
def admin_pending_projects():
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    # Fetch projects with 'pending' status, joining with users to get uploader's email and name
    pending_projects = conn.execute('''
        SELECT p.*, u.name as uploader_name, u.email as uploader_email
        FROM projects p
        JOIN users u ON p.uploaded_by_admin_id = u.id
        WHERE p.status = 'pending'
        ORDER BY p.upload_date ASC
    ''').fetchall()
    conn.close()

    log_activity(admin_user_id, 'View Pending Projects', f"Admin '{admin_user_name}' viewed pending project submissions.", is_admin_action=True)
    return render_template('admin_pending_projects.html', pending_projects=pending_projects)


# --- Admin Approve Project Submission Route ---
@app.route('/admin/approve_project/<int:project_id>', methods=['POST'])
def admin_approve_project(project_id):
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    try:
        project = conn.execute('SELECT * FROM projects WHERE id = ?', (project_id,)).fetchone()
        if not project:
            flash('Project not found.', 'error')
            log_activity(admin_user_id, 'Project Approval Failed', f"Admin '{admin_user_name}' attempted to approve non-existent project ID: {project_id}.", is_admin_action=True)
            return redirect(url_for('admin_pending_projects'))
        
        if project['status'] != 'pending':
            flash(f"Project '{project['title']}' is already {project['status']}.", 'info')
            log_activity(admin_user_id, 'Project Approval Info', f"Admin '{admin_user_name}' tried to approve already {project['status']} project ID: {project_id}.", is_admin_action=True)
            return redirect(url_for('admin_pending_projects'))

        approval_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        conn.execute(
            'UPDATE projects SET status = ?, approved_by_admin_id = ?, approval_date = ? WHERE id = ?',
            ('approved', admin_user_id, approval_date, project_id)
        )
        conn.commit()
        flash(f"Project '{project['title']}' approved successfully!", 'success')
        log_activity(admin_user_id, 'Project Approved', f"Admin '{admin_user_name}' approved project ID: {project_id} ('{project['title']}').", is_admin_action=True)
    except Exception as e:
        flash(f'Error approving project: {e}', 'error')
        log_activity(admin_user_id, 'Project Approval Error', f"Admin '{admin_user_name}' encountered error approving project ID: {project_id}: {e}", is_admin_action=True)
    finally:
        conn.close()
    return redirect(url_for('admin_pending_projects'))


# --- Admin Reject Project Submission Route ---
@app.route('/admin/reject_project/<int:project_id>', methods=['POST'])
def admin_reject_project(project_id):
    if not session.get('is_admin'):
        flash('Access denied. Admins only.', 'error')
        return redirect(url_for('dashboard'))

    admin_user_id = session.get('user_id')
    admin_user_name = session.get('user_name', 'Admin')

    conn = get_db_connection()
    try:
        project = conn.execute('SELECT * FROM projects WHERE id = ?', (project_id,)).fetchone()
        if not project:
            flash('Project not found.', 'error')
            log_activity(admin_user_id, 'Project Rejection Failed', f"Admin '{admin_user_name}' attempted to reject non-existent project ID: {project_id}.", is_admin_action=True)
            return redirect(url_for('admin_pending_projects'))

        if project['status'] != 'pending':
            flash(f"Project '{project['title']}' is already {project['status']}.", 'info')
            log_activity(admin_user_id, 'Project Rejection Info', f"Admin '{admin_user_name}' tried to reject already {project['status']} project ID: {project_id}.", is_admin_action=True)
            return redirect(url_for('admin_pending_projects'))
        
        # Optionally delete the file if the project is rejected
        if project['project_filename']:
            file_path = os.path.join(app.config['UPLOAD_PROJECTS_FOLDER'], project['project_filename'])
            if os.path.exists(file_path):
                os.remove(file_path)
                log_activity(admin_user_id, 'Project File Delete', f"Admin '{admin_user_name}' deleted file '{project['project_filename']}' upon rejection of project ID {project_id}.", is_admin_action=True)
            else:
                flash(f"Warning: Project file '{project['project_filename']}' not found on server for deletion.", 'warning')
                log_activity(admin_user_id, 'Project File Missing', f"Admin '{admin_user_name}' attempted to delete missing file '{project['project_filename']}' for rejected project ID: {project_id}.", is_admin_action=True)

        rejection_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        conn.execute(
            'UPDATE projects SET status = ?, approved_by_admin_id = ?, approval_date = ? WHERE id = ?',
            ('rejected', admin_user_id, rejection_date, project_id)
        )
        conn.commit()
        flash(f"Project '{project['title']}' rejected.", 'warning')
        log_activity(admin_user_id, 'Project Rejected', f"Admin '{admin_user_name}' rejected project ID: {project_id} ('{project['title']}').", is_admin_action=True)
    except Exception as e:
        flash(f'Error rejecting project: {e}', 'error')
        log_activity(admin_user_id, 'Project Rejection Error', f"Admin '{admin_user_name}' encountered error rejecting project ID: {project_id}: {e}", is_admin_action=True)
    finally:
        conn.close()
    return redirect(url_for('admin_pending_projects'))


# --- Route to serve uploaded receipts (for admin to view) ---
# Receipts are now served from /static/uploads/receipts/
@app.route('/static/uploads/receipts/<filename>')
def uploaded_receipt_file(filename):
    # For production, consider adding: if not session.get('is_admin'): abort(403)
    # The `app.config['UPLOAD_RECEIPTS_FOLDER']` now points to 'static/uploads/receipts'
    return send_from_directory(app.config['UPLOAD_RECEIPTS_FOLDER'], filename)

# --- Route to serve uploaded projects (for users to view) ---
@app.route('/uploads/projects/<filename>')
def uploaded_project_file(filename):
    user_id = session.get('user_id')
    
    # If user is not logged in, deny access and redirect to login
    if not user_id:
        flash('Please log in to view project files.', 'error')
        return redirect(url_for('login'))

    conn = get_db_connection()
    # Check if the user has active access through an approved receipt
    receipt = conn.execute(
        "SELECT * FROM receipts WHERE user_id = ? AND status = 'approved' AND access_expiry_date > ? ORDER BY approved_date DESC LIMIT 1",
        (user_id, datetime.now().strftime('%Y-%m-%d'))
    ).fetchone()

    # Check the project status
    project_entry = conn.execute("SELECT status FROM projects WHERE project_filename = ?", (filename,)).fetchone()
    conn.close()

    has_active_access = False
    if receipt:
        has_active_access = True
    
    # Check if the user is an admin. Admins should always have access.
    is_admin = session.get('is_admin', False)

    # Allow access if user is admin, or if user has active access AND project is approved
    if is_admin:
        # Admins can view any file, regardless of project status
        pass 
    elif has_active_access and project_entry and project_entry['status'] == 'approved':
        # Regular users need active access and the project must be approved
        pass
    else:
        # Deny access if conditions are not met
        flash('You do not have active access to view project files, or the project has not yet been approved/is rejected. Please ensure your access is active and the project is approved, or contact an administrator.', 'error')
        user_name = session.get('user_name', 'Guest')
        log_activity(user_id, 'Project File Access Denied', f"User '{user_name}' (ID: {user_id}) attempted to access '{filename}' without proper access or project not approved.", is_admin_action=False)
        return redirect(url_for('dashboard'))

    # If access is granted, serve the file
    return send_from_directory(app.config['UPLOAD_PROJECTS_FOLDER'], filename)











# --- STAFF ROUTES (Updated to use 'staff' table) ---

@app.route('/staff/register', methods=['GET', 'POST'])
def staff_register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        staff_key = request.form['staff_key'] # Used for authorization check
        
        # New: Collect optional staff_id and department (assuming form fields were added)
        staff_id = request.form.get('staff_id', '')
        department = request.form.get('department', '')

        # Simple check for staff key to prevent public registration (REPLACE 'STAFFKEY123')
        if staff_key != 'STAFFKEY123':
            flash('Invalid Staff Registration Key.', 'error')
            return redirect(url_for('staff_register'))
            
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('staff_register'))

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            # INSERT INTO THE NEW 'staff' TABLE
            cursor.execute('INSERT INTO staff (name, email, password_hash, staff_id, department) VALUES (?, ?, ?, ?, ?)',
                           (name, email, hashed_password, staff_id, department)) 
            staff_user_id = cursor.lastrowid
            conn.commit()
            
            flash('Staff registration successful! Please log in.', 'success')
            log_activity(staff_user_id, 'Staff Registration', f"New staff '{name}' registered.", is_staff_action=True)
            return redirect(url_for('staff_login'))
        except sqlite3.IntegrityError:
            conn.rollback() 
            flash('Email already registered for a staff member.', 'error')
            log_activity(None, 'Staff Registration Failed', f"Attempted staff registration with existing email: {email}", is_staff_action=True)
        finally:
            conn.close()
            
    return render_template('staffregister.html')

@app.route('/staff/login', methods=['GET', 'POST'])
def staff_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        conn = get_db_connection()
        
        # CHECK AGAINST THE NEW 'staff' TABLE
        staff_user = conn.execute('SELECT * FROM staff WHERE email = ?', (email,)).fetchone()
        conn.close()

        if staff_user and check_password_hash(staff_user['password_hash'], password):
            session.clear() # Clear any existing session (user or admin)
            session['staff_id'] = staff_user['id']
            session['user_name'] = staff_user['name'] # Reusing user_name for convenience
            session['is_staff'] = True
            
            flash('Staff login successful!', 'success')
            log_activity(staff_user['id'], 'Staff Login', f"Staff '{staff_user['name']}' logged in.", is_staff_action=True)
            return redirect(url_for('staff_dashboard'))
        else:
            flash('Invalid email or password for staff access.', 'error')
            log_activity(None, 'Staff Login Failed', f"Failed staff login attempt for email: {email}", is_staff_action=True)
            
    return render_template('stafflogin.html')


@app.route('/staff/dashboard')
@staff_required
def staff_dashboard():
    user_name = session.get('user_name', 'Staff Member')
    staff_id = session.get('staff_id')
    
    conn = get_db_connection()
    # Data remains the same, querying the receipts and projects tables
    pending_receipts = conn.execute("SELECT COUNT(id) AS count FROM receipts WHERE status = 'pending'").fetchone()['count']
    total_projects = conn.execute("SELECT COUNT(id) AS count FROM projects").fetchone()['count']
    conn.close()

    log_activity(staff_id, 'View Staff Dashboard', f"Staff '{user_name}' viewed dashboard.", is_staff_action=True)

    return render_template('staffdashboard.html',
                           user_name=user_name,
                           pending_receipts=pending_receipts,
                           total_projects=total_projects)



















# Helper function to get specific flash messages
def flash_messages(category=None):
    messages = session.pop('_flashes', [])
    if category:
        return [msg[1] for msg in messages if msg[0] == category]
    return [msg[1] for msg in messages]

if __name__ == '__main__':
    app.run(debug=True) # Set debug=False in production
