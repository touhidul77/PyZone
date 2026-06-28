import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import hashlib

# ----------------------------------------------------
# 1. DATABASE INITIALIZATION & CONFIGURATION
# ----------------------------------------------------
DB_NAME = "local_learning_tracker.db"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            description TEXT,
            task_desc TEXT,
            date_added TEXT
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            video_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            submission_text TEXT,
            timestamp TEXT,
            FOREIGN KEY(video_id) REFERENCES videos(id)
        )
    ''')
    
    # Insert default admin account if not exists
    cursor.execute("SELECT * FROM users WHERE username = 'admin'")
    if not cursor.fetchone():
        # NOTE: Using SHA256 hashing for improved security over plain text
        hashed_admin_password = hashlib.sha256("adminpassword".encode()).hexdigest()
        cursor.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            ("admin", hashed_admin_password, "admin")
        )
    
    conn.commit()
    conn.close()

init_db()

# ----------------------------------------------------
# 2. SESSION STATE & STREAMLIT SETUP
# ----------------------------------------------------
st.set_page_config(
    page_title="Shared Learning Group Portal",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize Session State Variables
if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False
if 'username' not in st.session_state:
    st.session_state['username'] = None
if 'role' not in st.session_state:
    st.session_state['role'] = 'Student'
if 'theater_mode' not in st.session_state:
    st.session_state['theater_mode'] = False

# JavaScript Frontend Workaround to synchronize local session tracking
# It reads/writes to session storage to help preserve simple app states during hot reloads
js_sync_script = """
<script>
    if (!sessionStorage.getItem('sync_initialized')) {
        sessionStorage.setItem('sync_initialized', 'true');
        console.log("Local browser tracking synced with SQLite server backend.");
    }
</script>
"""
st.markdown(js_sync_script, unsafe_allow_html=True)

# Custom Global Styling
st.markdown("""
<style>
    .reportview-container .main .block-container{ max-width: 1200px; }
    .stButton>button { width: 100%; border-radius: 6px; }
    .card {
        padding: 20px;
        border-radius: 10px;
        background-color: #f0f2f6;
        margin-bottom: 15px;
        border-left: 5px solid #ff4b4b;
    }
    html [data-testid="stMetricContainer"] {
        background-color: #f9f9f9;
        border: 1px solid #e6e6e6;
        padding: 10px;
        border-radius: 8px;
    }
</style>
""", unsafe_allow_html=True)

# ----------------------------------------------------
# 3. HELPER AUTHENTICATION FUNCTIONS
# ----------------------------------------------------
def hash_pass(password):
    return hashlib.sha256(password.encode()).hexdigest()

def verify_user(username, password):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT role FROM users WHERE username = ? AND password = ?", (username, hash_pass(password)))
    user = cursor.fetchone()
    conn.close()
    return user if user else None

def register_new_user(username, password):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            (username, hash_pass(password), "Student")
        )
        conn.commit()
        success = True
    except sqlite3.IntegrityError:
        success = False
    conn.close()
    return success

# ----------------------------------------------------
# 4. PAGE IMPLEMENTATIONS
# ----------------------------------------------------

# --- PAGE 1: LOGIN & REGISTRATION ---
def show_login_page():
    st.title("🎓 Shared Learning Group Portal")
    st.subheader("Welcome! Please log in or register to access the study materials.")
    
    tab1, tab2 = st.tabs(["🔑 Sign In", "📝 Create Account"])
    
    with tab1:
        with st.form("login_form"):
            username = st.text_input("Username").strip()
            password = st.text_input("Password", type="password")
            submit_login = st.form_submit_button("Log In")
            
            if submit_login:
                if username and password:
                    user_data = verify_user(username, password)
                    if user_data:
                        st.session_state['logged_in'] = True
                        st.session_state['username'] = username
                        st.session_state['role'] = user_data['role']
                        st.success(f"Welcome back, {username}!")
                        st.rerun()
                    else:
                        st.error("Invalid Username or Password.")
                else:
                    st.warning("Please fill out all fields.")
                    
    with tab2:
        with st.form("register_form"):
            new_username = st.text_input("Choose Username").strip()
            new_password = st.text_input("Choose Password", type="password")
            confirm_password = st.text_input("Confirm Password", type="password")
            submit_register = st.form_submit_button("Register")
            
            if submit_register:
                if not new_username or not new_password:
                    st.error("Fields cannot be empty.")
                elif new_password != confirm_password:
                    st.error("Passwords do not match.")
                else:
                    if register_new_user(new_username, new_password):
                        st.success("Account successfully created! Please switch to the Sign In tab.")
                    else:
                        st.error("Username already taken. Choose another one.")

# --- PAGE 2: DASHBOARD / VIDEO PORTAL ---
def show_dashboard_page():
    st.title("📺 Learning Hub & Assignment Desk")
    
    # Theater / Full-Screen Mode Logic Toggle
    col_mode, _ = st.columns([3, 7])
    with col_mode:
        if st.checkbox("🎭 Toggle Full-Screen / Theater Mode Focus", value=st.session_state['theater_mode']):
            st.session_state['theater_mode'] = True
            # Custom Injection to widen content view container natively for fluid layout scaling
            st.markdown("""
            <style>
                [data-testid="stAppViewBlockContainer"] { max-width: 100% !important; padding-left: 2rem !important; padding-right: 2rem !important; }
            </style>
            """, unsafe_allow_html=True)
        else:
            st.session_state['theater_mode'] = False
            
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM videos ORDER BY id DESC")
    videos = cursor.fetchall()
    
    if not videos:
        st.info("No learning modules or videos found. Check back later or contact your admin!")
        conn.close()
        return

    st.write("### Available Modules")
    for video in videos:
        # Styled module card container
        st.markdown(f"""
        <div class="card">
            <h3>🎥 {video['title']}</h3>
            <p><b>Description:</b> {video['description']}</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Fluid Responsive Video Block Layout
        # Employs specific width ratios dependent upon distraction-free state
        v_col1, v_col2 = st.columns([1, 1]) if not st.session_state['theater_mode'] else st.columns([1, 0.01])
        
        with v_col1:
            try:
                st.video(video['url'])
            except Exception:
                st.error("Could not play video link format. Ensure it is a valid YouTube or direct streaming URL.")
                
        with v_col2 if not st.session_state['theater_mode'] else st.container():
            st.info(f"📋 **Assigned Task:** {video['task_desc']}")
            
            # Fetch existing status of current student submission
            cursor.execute(
                "SELECT * FROM submissions WHERE username = ? AND video_id = ?", 
                (st.session_state['username'], video['id'])
            )
            existing_sub = cursor.fetchone()
            
            if existing_sub:
                st.success(f"✅ Submitted on: `{existing_sub['timestamp']}`")
                st.write(f"**Your submission text/link:** {existing_sub['submission_text']}")
            
            # Submission Workspace Context Form
            with st.expander("📬 Submit / Update Your Assignment Work", expanded=(not existing_sub)):
                with st.form(key=f"sub_form_{video['id']}"):
                    sub_text = st.text_area("Paste code repository link, GitHub workspace link, or response notes:", 
                                            value=(existing_sub['submission_text'] if existing_sub else ""))
                    submit_task = st.form_submit_button("Upload Submission")
                    
                    if submit_task:
                        if sub_text.strip() == "":
                            st.error("Submission text or link cannot be blank.")
                        else:
                            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            if existing_sub:
                                cursor.execute(
                                    "UPDATE submissions SET submission_text = ?, timestamp = ? WHERE username = ? AND video_id = ?",
                                    (sub_text, now, st.session_state['username'], video['id'])
                                )
                            else:
                                cursor.execute(
                                    "INSERT INTO submissions (username, video_id, status, submission_text, timestamp) VALUES (?, ?, ?, ?, ?)",
                                    (st.session_state['username'], video['id'], "Completed", sub_text, now)
                                )
                            conn.commit()
                            st.success("Assignment saved successfully!")
                            st.rerun()
        st.markdown("---")
    conn.close()

# --- PAGE 3: PROGRESS TRACKER & LEADERBOARD ---
def show_progress_page():
    st.title("📊 Class Progress Tracker & Open Board")
    
    conn = get_db_connection()
    
    # Get standard metrics elements
    total_users = pd.read_sql_query("SELECT COUNT(*) as count FROM users WHERE role = 'Student'", conn)['count'][0]
    total_tasks = pd.read_sql_query("SELECT COUNT(*) as count FROM videos", conn)['count'][0]
    
    m_col1, m_col2 = st.columns(2)
    m_col1.metric("Registered Group Students", total_users)
    m_col2.metric("Total Core Assigned Tasks", total_tasks)
    
    st.write("---")
    st.subheader("⚠️ Missing Tasks Dashboard")
    
    # Analytical processing logic to match students against items they have not complete
    users_df = pd.read_sql_query("SELECT username FROM users WHERE role = 'Student'", conn)
    videos_df = pd.read_sql_query("SELECT id, title FROM videos", conn)
    submissions_df = pd.read_sql_query("SELECT username, video_id FROM submissions", conn)
    
    missing_data = []
    
    for _, user_row in users_df.iterrows():
        user = user_row['username']
        # Filter all submissions by this explicit user
        user_subs = submissions_df[submissions_df['username'] == user]['video_id'].tolist()
        
        missing_tasks = []
        completed_count = 0
        for _, vid_row in videos_df.iterrows():
            if vid_row['id'] not in user_subs:
                missing_tasks.append(vid_row['title'])
            else:
                completed_count += 1
                
        missing_str = ", ".join(missing_tasks) if missing_tasks else "🎉 All Tasks Completed!"
        missing_data.append({
            "Student": user,
            "Completed Tasks Count": f"{completed_count} / {total_tasks}",
            "Missing Assignments": missing_str
        })
        
    if missing_data:
        st.table(pd.DataFrame(missing_data))
    else:
        st.info("No metrics tracking data found.")
        
    st.write("---")
    st.subheader("📂 Public Repository Submissions Flow")
    all_subs_df = pd.read_sql_query("""
        SELECT s.username, v.title as video_title, s.submission_text, s.timestamp 
        FROM submissions s 
        JOIN videos v ON s.video_id = v.id 
        ORDER BY s.timestamp DESC
    """, conn)
    
    if not all_subs_df.empty:
        st.dataframe(all_subs_df, use_container_width=True)
    else:
        st.info("No assignment work has been shared publicly yet.")
        
    conn.close()

# --- PAGE 4: ADMIN PANEL ---
def show_admin_page():
    st.title("⚙️ Admin Resource Console")
    
    if st.session_state['role'] != 'admin':
        st.error("Access Denied: You do not have permission to view this administration utility dashboard.")
        return
        
    tab1, tab2 = st.tabs(["🚀 Broadcast New Module", "👥 Student Database Directory"])
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    with tab1:
        st.write("### Create New Course Assignment Entry")
        with st.form("new_video_form"):
            v_title = st.text_input("Video Lesson Title")
            v_url = st.text_input("Video Stream URL (YouTube Link / Public File share Link)")
            v_desc = st.text_area("Lesson Learning Description")
            v_task = st.text_area("Assignment Instructions / Challenge Criteria")
            
            submit_video = st.form_submit_button("Publish Course Module")
            
            if submit_video:
                if v_title and v_url and v_task:
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    cursor.execute(
                        "INSERT INTO videos (title, url, description, task_desc, date_added) VALUES (?, ?, ?, ?, ?)",
                        (v_title, v_url, v_desc, v_task, now_str)
                    )
                    conn.commit()
                    st.success(f"Successfully uploaded track: '{v_title}'!")
                    st.rerun()
                else:
                    st.error("Please fill in Title, Video URL, and Task description fields.")
                    
    with tab2:
        st.write("### Registered Management Records")
        members_df = pd.read_sql_query("SELECT id, username, role FROM users", conn)
        st.dataframe(members_df, use_container_width=True)
        
    conn.close()

# ----------------------------------------------------
# 5. CORE APPS CONTROLLER & NAVIGATION ROUTER
# ----------------------------------------------------
def main():
    # Sidebar Control Layout Structure
    st.sidebar.title("🧭 Navigation")
    
    if st.session_state['logged_in']:
        st.sidebar.success(f"Logged in as: {st.session_state['username']} ({st.session_state['role']})")
        
        # Navigation Options array based on access configurations
        nav_options = ["Dashboard Portal", "Progress Tracker & Leaderboard"]
        if st.session_state['role'] == 'admin':
            nav_options.append("Admin Panel")
            
        choice = st.sidebar.radio("Go to:", nav_options)
        
        st.sidebar.write("---")
        if st.sidebar.button("Logout Context Session"):
            st.session_state['logged_in'] = False
            st.session_state['username'] = None
            st.session_state['role'] = 'Student'
            st.rerun()
            
        # Route Choices
        if choice == "Dashboard Portal":
            show_dashboard_page()
        elif choice == "Progress Tracker & Leaderboard":
            show_progress_page()
        elif choice == "Admin Panel":
            show_admin_page()
    else:
        show_login_page()

if __name__ == "__main__":
    main()