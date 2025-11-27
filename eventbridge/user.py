from eventbridge import app, db
from eventbridge.util import format_nz_date, format_nz_time
from functools import wraps
from flask import redirect, render_template, request, session, url_for, flash, make_response
from flask_bcrypt import Bcrypt
import re
import os
from werkzeug.utils import secure_filename

# Create an instance of the Bcrypt class, which we'll be using to hash user
# passwords during login and registration.
flask_bcrypt = Bcrypt(app)

# Default role assigned to new users upon registration.
DEFAULT_USER_ROLE = 'participant'

# Service locations
AVAILABLE_LOCATIONS = [
    'Christchurch',
    'Dunedin', 
    'Nelson',
    'Queenstown',
    'Tekapo'
]

AVAILABLE_EVENT_TYPES = [
    '5km Run',
    '10km Walk', 
    'Cycling',
    'Park Walk',
    'Fun Run'
]

# File upload configuration
UPLOAD_FOLDER = 'static/uploads/profile_pics'
PROFILE_ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}
CSV_ALLOWED_EXTENSIONS = {'csv'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# CSV upload configuration
CSV_UPLOAD_FOLDER = 'static/uploads/csv_results'
app.config['CSV_UPLOAD_FOLDER'] = CSV_UPLOAD_FOLDER


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def allowed_file(filename, allowed_extensions):
    """Check if uploaded file has allowed extension
    
    Args:
        filename (str): Name of the uploaded file
        allowed_extensions (set): Set of allowed file extensions
    
    Returns:
        bool: True if file extension is allowed, False otherwise
    
    Example:
        allowed_file('photo.jpg', PROFILE_ALLOWED_EXTENSIONS)
        allowed_file('data.csv', CSV_ALLOWED_EXTENSIONS)
    """
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions

def login_required(f):
    """Decorator to require login for protected routes
    
    This decorator checks if the user is logged in by verifying the 'loggedin' 
    session variable. If not logged in, redirects to the login page.
    
    Args:
        f: The function to be decorated
        
    Returns:
        function: The decorated function
        
    Usage:
        @app.route('/protected-page')
        @login_required
        def protected_page():
            return render_template('protected.html')
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'loggedin' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(*allowed_roles):
    """
    Role-based access control decorator
    
    This decorator ensures that only users with specific roles can access 
    protected routes. It checks both login status and user role.
    
    Args:
        *allowed_roles: Variable number of role strings that are allowed access
        
    Returns:
        function: The decorator function
        
    Usage:
        @app.route('/admin-only')
        @role_required('admin')
        def admin_page():
            return render_template('admin.html')
            
        @app.route('/staff-only')
        @role_required('admin', 'volunteer')
        def staff_page():
            return render_template('staff.html')
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'loggedin' not in session:
                return redirect(url_for('login'))
            
            user_role = session.get('role')
            if user_role not in allowed_roles:
                return render_template('access_denied.html'), 403
            
            # Prevent browser caching
            response = make_response(f(*args, **kwargs))
            response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            response.headers['Pragma'] = 'no-cache'
            response.headers['Expires'] = '0'
            return response
        return decorated_function
    return decorator

def has_permission(required_role):
    """
    Check user has specific authority based on their role
    """
    if 'loggedin' not in session:
        return False
    
    user_role = session.get('role')
    
    role_hierarchy = {
        'admin': ['admin', 'volunteer', 'participant'],
        'volunteer': ['volunteer', 'participant'],
        'participant': ['participant']
    }
    
    return required_role in role_hierarchy.get(user_role, [])

def user_home_url():
    """Return the appropriate home URL based on user role
    
    Returns:
        str: URL for the user's role-specific homepage
    """
    if 'loggedin' in session:
        role = session.get('role', None)

        if role == 'participant':
            home_endpoint = 'participant_home'
        elif role == 'volunteer':
            home_endpoint = 'volunteer_home'
        elif role == 'admin':
            home_endpoint = 'admin_home'
        else:
            home_endpoint = 'logout'
    else:
        home_endpoint = 'login' 
    
    return url_for(home_endpoint)

def redirect_to_dashboard():
    """Helper function to redirect users to their appropriate dashboard based on role in event.py"""
    return redirect(user_home_url())

# =============================================================================
# BASIC ROUTES
# =============================================================================

@app.route('/')
def main_home():
    """displays main homepage with real upcoming events"""
    upcoming_events = []
    
    try:
        with db.get_cursor() as cursor:
            # Get only 3 upcoming scheduled events
            cursor.execute("""
                SELECT 
                    event_id,
                    event_title,
                    event_date,
                    event_time,
                    event_location,
                    event_type,
                    event_photo_path
                FROM events
                WHERE status = 'scheduled' 
                  AND event_date >= CURDATE()
                ORDER BY event_date ASC, event_time ASC
                LIMIT 3
            """)
            events = cursor.fetchall()
            
            # Format each event's date/time (same format as other pages)
            for event in events:
                event['nz_date'] = format_nz_date(event.get('event_date'))
                event['nz_time'] = format_nz_time(event.get('event_time'))



            # Default image (the file name must be consistent with the static/images/events)
            TYPE_IMAGE = {
                "5km Run": "images/events/5km_run.jpg",
                "10km Walk": "images/events/10km_walk.jpg",
                "Cycling": "images/events/cycling.jpg",
                "Fun Run": "images/events/fun_run.jpg",
                "Park Walk": "images/events/park_walk.jpg",
            }
            DEFAULT_IMAGE = "images/events/coming_soon.jpg"  #if not prepare or upload picture, will show the pic

            for eventpic in events:
                custom = (eventpic.get("event_photo_path") or "").strip() 
            # Event add resolved_photo_path
                event_type = eventpic.get("event_type")
                fallback = TYPE_IMAGE.get(event_type, DEFAULT_IMAGE)
                eventpic["resolved_photo_path"] = custom if custom else fallback
            
            upcoming_events = events
            
    except Exception as e:
        print(f"Error fetching upcoming events: {e}")
        # Even if error occurs, show the page but handle with empty list
        upcoming_events = []
    
    return render_template('main_home.html', upcoming_events=upcoming_events)

@app.route('/home')
@login_required
def home():
    """Home endpoint - redirects to role-specific dashboard"""
    role = session.get('role', None)
    if role == 'participant':
        return redirect(url_for('participant_home'))
    elif role == 'volunteer':
        return redirect(url_for('volunteer_home'))
    elif role == 'admin':
        return redirect(url_for('admin_home'))
    else:
        return redirect(url_for('logout'))

# =============================================================================
# AUTHENTICATION ROUTES 
# =============================================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login endpoint with authentication"""
    if 'loggedin' in session:
        return redirect(user_home_url())

    if request.method == 'POST' and 'username' in request.form and 'password' in request.form:
        username = request.form['username']
        password = request.form['password']

        with db.get_cursor() as cursor:
            cursor.execute('''
                           SELECT user_id, username, password_hash, role, status
                           FROM users
                           WHERE username = %s;
                           ''', (username,))
            account = cursor.fetchone()
            
            if account is not None:
                if account['status'] == 'banned':
                    flash('Your account has been deactivated. Please contact administrator.', 'warning')
                    return render_template('login.html', username=username)
                
                if flask_bcrypt.check_password_hash(account['password_hash'], password):
                    # Login successful
                    session['loggedin'] = True
                    session['user_id'] = account['user_id']
                    session['username'] = account['username']
                    session['role'] = account['role']
                    return redirect(user_home_url())
            
            # Login failed - generic message for security
            flash('Username or password is incorrect.', 'danger')
            return render_template('login.html', username=username)
    
    return render_template('login.html')

@app.route('/signup', methods=['GET','POST'])
def signup():
    """User registration endpoint
    """
    if 'loggedin' in session:
         return redirect(user_home_url())
    
    if request.method == 'POST':
        # Get all required form fields
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        password_confirm = request.form.get('password_confirm', '')
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        location = request.form.get('location', '').strip()

        # Initialize error variables
        username_error = None
        email_error = None
        password_error = None
        password_confirm_error = None
        first_name_error = None
        last_name_error = None
        location_error = None

        # Validate all required fields are present
        if not username:
            username_error = 'Username is required.'
        elif len(username) > 50:
            username_error = 'Username cannot exceed 50 characters.'
        elif not re.match(r'^[A-Za-z0-9_]+$', username):
            username_error = 'Username can only contain letters, numbers, and underscores.'
        else:
            # Check if username already exists
            with db.get_cursor() as cursor:
                cursor.execute('SELECT user_id FROM users WHERE username = %s;', (username,))
                if cursor.fetchone() is not None:
                    username_error = 'An account already exists with this username.'

        if not email:
            email_error = 'Email address is required.'
        elif len(email) > 100:
            email_error = 'Email address cannot exceed 100 characters.'
        elif email.count('@') != 1:
            email_error = 'Email address must contain exactly one @ symbol.'
        elif email.startswith('@') or email.endswith('@'):
            email_error = 'Email address cannot start or end with @.'
        elif '..' in email:
            email_error = 'Email address cannot contain consecutive dots.'
        elif not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
            email_error = 'Please enter a valid email address (e.g., user@example.com).'
        elif email.endswith('.'):
            email_error = 'Email address cannot end with a dot.'
        else:
            # Check if email already exists
            with db.get_cursor() as cursor:
                cursor.execute('SELECT user_id FROM users WHERE email = %s;', (email,))
                if cursor.fetchone() is not None:
                    email_error = 'An account already exists with this email address.'

        if not password:
            password_error = 'Password is required.'
        elif len(password) < 8:
            password_error = 'Password must be at least 8 characters long.'
        elif not re.search(r'[A-Za-z]', password):
            password_error = 'Password must contain at least one letter.'
        elif not re.search(r'[0-9]', password):
            password_error = 'Password must contain at least one number.'
        elif not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            password_error = 'Password must contain at least one special character.'

        if not password_confirm:
            password_confirm_error = 'Please confirm your password.'
        elif password != password_confirm:
            password_confirm_error = 'Passwords do not match.'

        if not first_name:
            first_name_error = 'First name is required.'
        elif len(first_name) > 50:
            first_name_error = 'First name cannot exceed 50 characters.'

        if not last_name:
            last_name_error = 'Last name is required.'
        elif len(last_name) > 50:
            last_name_error = 'Last name cannot exceed 50 characters.'

        if not location:
            location_error = 'Please select your location.'
        elif location not in AVAILABLE_LOCATIONS:
            location_error = 'Please select a valid location from the list.'

        # If there are any errors, redisplay the form with error messages
        if any([username_error, email_error, password_error, password_confirm_error,
                first_name_error, last_name_error, location_error]):
            return render_template('signup.html',
                                   username=username,
                                   email=email,
                                   first_name=first_name,
                                   last_name=last_name,
                                   location=location,
                                   available_locations=AVAILABLE_LOCATIONS,
                                   username_error=username_error,
                                   email_error=email_error,
                                   password_error=password_error,
                                   password_confirm_error=password_confirm_error,
                                   first_name_error=first_name_error,
                                   last_name_error=last_name_error,
                                   location_error=location_error)
        else:
            # All validation passed - create the account
            password_hash = flask_bcrypt.generate_password_hash(password)
            
            try:
                with db.get_cursor() as cursor:
                    cursor.execute('''
                                   INSERT INTO users (username, password_hash, email, first_name, last_name, location, role)
                                   VALUES (%s, %s, %s, %s, %s, %s, %s);
                                   ''',
                                   (username, password_hash, email, first_name, last_name, location, DEFAULT_USER_ROLE))
                
                # Registration successful - Automatically login
                with db.get_cursor() as cursor:
                    cursor.execute('SELECT user_id FROM users WHERE username = %s;', (username,))
                    new_user = cursor.fetchone()
                
                session['loggedin'] = True
                session['user_id'] = new_user['user_id']
                session['username'] = username
                session['role'] = DEFAULT_USER_ROLE
                
                flash('Registration successful! Welcome to EventBridge!', 'success')
                return redirect(url_for('participant_home'))
            except Exception as e:
                # Database error occurred
                return render_template('signup.html',
                                       username=username,
                                       email=email,
                                       first_name=first_name,
                                       last_name=last_name,
                                       location=location,
                                       available_locations=AVAILABLE_LOCATIONS,
                                       general_error="Registration failed. Please try again.")

    # This was a GET request, or an invalid POST
    return render_template('signup.html', available_locations=AVAILABLE_LOCATIONS)

@app.route('/logout')
def logout():
    """Logout endpoint - clears session and redirects to homepage
    
    Clears all session data and redirects user to the main homepage.
    Can be accessed by any logged-in user regardless of role.
    """
    session.pop('loggedin', None)
    session.pop('user_id', None)
    session.pop('username', None)
    session.pop('role', None)
    
    flash('You have been logged out successfully.', 'info')
    
    response = make_response(redirect(url_for('main_home')))
    
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    
    return response

def check_event_conflict(user_id, event_id, role_type):
    """
    Check before register events
    
    Args:
        user_id: user ID
        event_id: event ID  
        role_type: register as 'volunteer' or 'participant'
    
    Returns:
        tuple: (is_valid, error_message)
    """
    try:
        with db.get_cursor() as cursor:
            # 1. Get event date
            cursor.execute('SELECT event_date FROM events WHERE event_id = %s', (event_id,))
            event = cursor.fetchone()
            if not event:
                return False, "Event not found."
            
            event_date = event['event_date']
            
            # 2. Check if already registered in different role for same event
            if role_type == 'volunteer':
                # Applying as volunteer but already registered as participant?
                cursor.execute('''
                    SELECT 1 FROM event_participants 
                    WHERE user_id = %s AND event_id = %s AND status != 'cancelled'
                ''', (user_id, event_id))
                if cursor.fetchone():
                    return False, "You are already registered as a participant for this event."
                    
            else:  # participant
                # Applying as participant but already registered as volunteer?
                cursor.execute('''
                    SELECT evr.role_name FROM event_volunteers ev
                    JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                    WHERE ev.user_id = %s AND ev.event_id = %s AND ev.status != 'cancelled'
                ''', (user_id, event_id))
                volunteer_role = cursor.fetchone()
                if volunteer_role:
                    return False, f"You are already volunteering as '{volunteer_role['role_name']}' for this event."
            
            # 3. Check if registered for any other event on same date
            cursor.execute('''
                SELECT e.event_title, 'participant' as role FROM event_participants ep
                JOIN events e ON ep.event_id = e.event_id
                WHERE ep.user_id = %s AND e.event_date = %s AND e.event_id != %s AND ep.status != 'cancelled'
                
                UNION ALL
                
                SELECT e.event_title, 'volunteer' as role FROM event_volunteers ev
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                JOIN events e ON evr.event_id = e.event_id  
                WHERE ev.user_id = %s AND e.event_date = %s AND e.event_id != %s AND ev.status != 'cancelled'
            ''', (user_id, event_date, event_id, user_id, event_date, event_id))
            
            conflict = cursor.fetchone()
            if conflict:
                return False, f"You are already registered for '{conflict['event_title']}' at the same time as {conflict['role']}."
            
            return True, None
            
    except Exception as e:
        print(f"Conflict check error: {e}")
        return False, "Unable to check conflicts. Please try again."