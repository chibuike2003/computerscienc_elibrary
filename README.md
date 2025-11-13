# 📚 FSS Scholarly Projects Portal

A robust web application built with **Flask** and **SQLite** designed to manage scholarly projects, user subscriptions (via receipt validation), and administrative tasks for a Faculty of Social Sciences (FSS) journal or project archive.

## ✨ Features

* **User Authentication:** Separate login/registration for **Regular Users** and **Admins**.
* **Secure Password Handling:** Uses `werkzeug.security` for hashing passwords.
* **Project Submission:** Users can upload project files (PDF, DOCX, PPTX) for admin approval.
* **Subscription/Access Management:** Users submit payment receipts (`receipts` table). Admin approval grants **3 months** of access to the published projects.
* **Mandatory Profile Update:** Forces new users to complete essential profile details after registration.
* **Project Archive:** Secured route (`/projects/published`) allows only Admins or Users with active, unexpired access to view and download approved projects.
* **Admin Panel:** Dedicated routes for managing pending receipts and approving/rejecting submissions.
* **File Uploads:** Secure handling and storage for receipt and project files.
* **Activity Logging:** Tracks user and admin actions (`activities` table) for monitoring.
* **Email Alerts:** Sends security and welcome emails using Gmail SMTP (requires configuration).

## 🚀 Setup and Installation

### 1. Prerequisites

* Python 3.x
* `pip` (Python package installer)

### 2. Create Virtual Environment

It's highly recommended to use a virtual environment:

```bash
python -m venv venv
source venv/bin/activate  # On Linux/macOS
.\venv\Scripts\activate   # On Windows
3. Install Dependencies
Install all required Python packages:

Bash

pip install Flask sqlite3-tools werkzeug secrets
(Note: sqlite3 and secrets are standard in Python, but listed for clarity. You'll primarily need Flask and werkzeug.)

4. Database Initialization
The SQLite database (fac.db) and all necessary tables (users, staff, receipts, projects, activities) are automatically initialized when the Flask application starts up via the init_db() function in the main script.

5. Folder Structure
Ensure the following directories exist in your project root:

.
├── templates/        # HTML files (index.html, login.html, dashboard.html, etc.)
├── static/
│   ├── uploads/
│   │   └── receipts/ # Uploaded receipt images/PDFs are stored here
├── uploads/
│   └── projects/     # Approved project files (PDF, DOCX) are stored here
└── app.py            # Main application file
⚙️ Configuration
Before running, you must update the following configuration in your main script:

1. Gmail SMTP
Update the placeholders with your actual credentials. You must generate a Google App Password for the GMAIL_APP_PASSWORD, as using your standard account password is often blocked.

Python

# --- Gmail SMTP Configuration ---
GMAIL_ADDRESS = 'portalcampusnews@gmail.com'   # Your actual Gmail address
GMAIL_APP_PASSWORD = 'umil vvkl blmh xknc' # Your generated App Password
# ...
2. Secret Key
While the code attempts to pull from an environment variable (SECRET_KEY), you should explicitly set a strong, random key for production.

Python

app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32)) 
# Best practice: Set this environment variable before running the app.
▶️ Running the Application
Execute the main script to start the Flask development server:

Bash

export FLASK_APP=app.py 
# If your file is named something other than app.py
# flask run
python your_main_file_name.py # e.g., python main.py
The application will typically run at http://127.0.0.1:5000/.

🔑 Initial Admin Setup
Since the system currently allows a public admin registration route (/admin/register), the first administrator can be created by navigating to that URL and registering. This should be disabled or protected in a production environment.

Navigate to http://127.0.0.1:5000/admin/register.

Create the initial admin account.

Login via http://127.0.0.1:5000/admin/login to access the admin panel.

⚠️ Security Notes
Public Admin Registration: The /admin/register route is insecure for production. It should be removed, or access should be restricted (e.g., via a one-time setup token or internal user creation only).

Environment Variables: Critical values like GMAIL_APP_PASSWORD and SECRET_KEY should be loaded from secure environment variables or configuration files, not hardcoded in the script.

Database: SQLite (fac.db) is generally unsuitable for high-traffic production environments. Consider migrating to PostgreSQL or MySQL for scalability and robust security.
