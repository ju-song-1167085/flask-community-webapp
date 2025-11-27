from eventbridge import app, db
from eventbridge.util import format_nz_date, format_nz_time, get_upload_dirs
from eventbridge.user import ( 
    role_required,
    allowed_file, 
    PROFILE_ALLOWED_EXTENSIONS,
    AVAILABLE_LOCATIONS,
    AVAILABLE_EVENT_TYPES,
    flask_bcrypt
)
from flask import redirect, render_template, session, url_for, flash, request
from datetime import datetime, date, timedelta  
import re
import os

def parse_event_location(event_location):
    """
    Parse event_location string into venue and region components
    
    The event_location is stored in the format "Venue Name, Region Name".
    This function splits it into separate venue and region parts.
    
    Args:
        event_location (str): The full location string from database
        
    Returns:
        tuple: (venue, region) - both strings, empty if not found
        
    Example:
        parse_event_location("Hagley Park, Christchurch")
        # Returns: ("Hagley Park", "Christchurch")
    """
    if not event_location:
        return '', ''
    
    if ', ' in event_location:
        parts = event_location.rsplit(', ', 1)  # Split from right, only once
        if len(parts) == 2:
            venue, region = parts
            # Validate region is in our known list
            if region.strip() in AVAILABLE_LOCATIONS:
                return venue.strip(), region.strip()
    
    # Fallback: treat whole string as venue, no region
    return event_location.strip(), ''



@app.route('/admin/home', methods=['GET'])
@role_required('admin') 
def admin_home():
    """Admin Dashboard - Upcoming Events Management만 표시

    Methods:
    - GET: Admin dashboard with upcoming events overview

    Access: Admin only
    """
    try:
        # Get total number of users
        with db.get_cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS count FROM users")
            total = cursor.fetchone()
            total_users = total['count']

        # Get total number of participants
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*) AS count
                FROM users
                WHERE role='participant'
            """)
            total = cursor.fetchone()
            total_participants = total['count']

        # Get total number of volunteers
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*) AS count
                FROM users
                WHERE role='volunteer'
            """)
            total = cursor.fetchone()
            total_volunteer = total['count']

        # Get total number of active (scheduled) events
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*) AS count
                FROM events
                WHERE status='scheduled'
            """)
            total = cursor.fetchone()
            total_active = total['count']

            # get total number of events 
            cursor.execute("""SELECT COUNT(*) AS count
                                FROM events
                            """)
            total = cursor.fetchone()
            total_event = total['count']
        
            # Get volunteer role types
            cursor.execute("""SELECT DISTINCT role_name
                                FROM event_volunteer_roles 
                            """)
            volunteer_role_type = cursor.fetchall() 

        # GET: Retrieve all events
        with db.get_cursor() as cursor:
            cursor.execute('''
                SELECT event_id, event_title, event_description, event_type,
                    event_location, event_date, event_time, max_participants,
                    status, event_photo_path
                FROM events
                ORDER BY 
                    CASE 
                        WHEN status = 'scheduled' AND event_date >= CURDATE() THEN 1
                        WHEN status = 'cancelled' THEN 2  
                        WHEN status = 'scheduled' AND event_date < CURDATE() THEN 3
                        WHEN status = 'completed' THEN 3
                        ELSE 4
                    END,
                    event_date DESC, event_time DESC
            ''')
            events = cursor.fetchall()

            # Attach counts and formatted fields
            for event in events:
                cursor.execute('''
                    SELECT COUNT(*) as count
                    FROM event_participants
                    WHERE event_id = %s AND status = 'registered'
                ''', (event['event_id'],))
                result = cursor.fetchone()
                event['registered_count'] = result['count'] if result else 0

                # Auto mark completed when capacity reached
                registered_count = event.get('registered_count', 0) or 0
                max_participants = event.get('max_participants', 0) or 0
                event_date = event.get('event_date')

                if (event_date and event_date < date.today() and
                    registered_count >= max_participants and 
                    max_participants > 0 and 
                    event['status'] == 'scheduled'):
                    cursor.execute('''
                        UPDATE events 
                        SET status = 'completed' 
                        WHERE event_id = %s
                    ''', (event['event_id'],))
                    event['status'] = 'completed'

                elif (event_date and event_date >= date.today() and 
                    event['status'] == 'completed'):
                    cursor.execute('''
                        UPDATE events 
                        SET status = 'scheduled' 
                        WHERE event_id = %s
                    ''', (event['event_id'],))
                    event['status'] = 'scheduled'

                # Get actual volunteer counts from database            
                cursor.execute('''
                    SELECT SUM(required_count) as count
                    FROM event_volunteer_roles
                    WHERE event_id = %s 
                ''', (event['event_id'],))
                result = cursor.fetchone()
                event['required_volunteers'] = result['count'] if result else 0

                cursor.execute('''
                    SELECT SUM(current_count) as count
                    FROM event_volunteer_roles  
                    WHERE event_id = %s  
                ''', (event['event_id'],))
                result = cursor.fetchone()
                event['volunteer_count'] = result['count'] if result else 0

                # NZ date format
                event['nz_date'] = format_nz_date(event['event_date'])
                event['nz_time'] = format_nz_time(event['event_time'])

        return render_template(
            'admin_home.html',
            events=events,
            total_users=total_users,
            total_participants=total_participants,
            total_volunteer=total_volunteer,
            total_active=total_active,
            total_event=total_event,
            volunteer_role_type=volunteer_role_type,
            today_date=date.today()  # Added: For date comparison in HTML
        )

    except Exception as e:
        print(f"Admin home error: {e}")
        flash('Database error occurred. Please try again.', 'error')
        return render_template('admin_home.html', events=[], 
                             total_users=0, total_participants=0, 
                             total_volunteer=0, total_active=0,
                             total_event=0, volunteer_role_type=[],
                             today_date=date.today())


@app.route('/admin/create_event', methods=['GET', 'POST'])
@role_required('admin')
def create_event():
    """Create new event page and handler (dropdown+Add UI).

    Methods:
      - GET: Render the creation form (with event types).
      - POST: Validate, insert event, then insert volunteer roles.
    """
    try:
        if request.method == 'POST':
            # --- read fields ---
            title       = (request.form.get('title') or '').strip()
            event_type  = (request.form.get('type') or '').strip()
            region      = request.form.get('region', '').strip()
            venue       = request.form.get('venue', '').strip()
            description = (request.form.get('description') or '').strip()
            date_str    = (request.form.get('date') or '').strip()
            time_str    = (request.form.get('time') or '').strip()
            status      = "scheduled"
            

            # max_participants
            try:
                max_participants = int(request.form.get('max_participants', '0'))
            except ValueError:
                max_participants = 0

            # --- validation ---
            title_error = None
            max_participants_error = None
            date_error = None
            region_error = None
            venue_error = None
            errors = False
            
            # title duplicate/length
            if not title:
                title_error = 'Event title is required.'
                errors = True
            else:
                with db.get_cursor() as cursor:
                    cursor.execute('SELECT event_id FROM events WHERE event_title=%s;', (title,))
                    dup = cursor.fetchone() is not None
                if dup:
                    title_error = 'An event already exists with this title.'
                    errors = True
                elif len(title) > 200:
                    title_error = 'Your event title cannot exceed 200 characters.'
                    errors = True

            # max_participants validation
            if max_participants <= 0:
                max_participants_error = 'Participants number must be positive'
                errors = True

            # date validation
            if not date_str:
                date_error = 'Event date is required.'
                errors = True
            else:
                try:
                    event_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                    today = date.today()
                    
                    if event_date < today:
                        date_error = 'Event date cannot be in the past'
                        errors = True
                        
                except ValueError:
                    date_error = 'Invalid date format'
                    errors = True

            # region validation (dropdown)
            if not region:
                region_error = 'Please select a region.'
                errors = True
            elif region not in AVAILABLE_LOCATIONS:
                region_error = 'Please select a valid region from the list.'
                errors = True
                
            # venue validation (text input)
            if not venue:
                venue_error = 'Please enter a venue name.'
                errors = True
            elif len(venue.strip()) < 3:
                venue_error = 'Venue name must be at least 3 characters.'
                errors = True

            # --- roles from dropdown arrays ---
            # expected: roles[] / role_names[] / role_descs[] / counts[]
            slugs  = request.form.getlist('roles[]')
            names  = request.form.getlist('role_names[]')
            descs  = request.form.getlist('role_descs[]')
            counts = request.form.getlist('counts[]')

            if not slugs:
                flash('Please add at least one volunteer role.', 'error')
                errors = True

            # If there are validation errors, return form with errors
            if errors:
                return render_template(
                    'create_event.html',
                    types=AVAILABLE_EVENT_TYPES,
                    available_locations=AVAILABLE_LOCATIONS,
                    title_error=title_error,
                    max_participants_error=max_participants_error,
                    date_error=date_error,
                    region_error=region_error,
                    venue_error=venue_error,
                    form_data=request.form  # Pass form data to preserve values
                )

            # --- Combine location for database storage ---
            event_location = f"{venue}, {region}"

            # --- time parse to timedelta (consistent with DB TIME) ---
            try:
                hh, mm = time_str.split(':', 1)
                event_time_db = timedelta(hours=int(hh), minutes=int(mm))
            except Exception:
                event_time_db = timedelta(0)

            # --- insert event ---
            with db.get_cursor() as cursor:
                cursor.execute("""
                    INSERT INTO events
                        (event_title, event_description, event_type, event_location,
                         event_date, event_time, max_participants, status)
                    VALUES
                        (%s, %s, %s, %s, %s, %s, %s, %s);
                """, (title, description, event_type, event_location,
                      event_date, event_time_db, max_participants, status))
                event_id = cursor.lastrowid

            # --- build & insert roles (dedupe + clamp 1..99) ---
            role_rows, seen = [], set()
            for i, slug in enumerate(slugs):
                if slug in seen:
                    continue
                seen.add(slug)

                name = names[i] if i < len(names) else slug.replace('_', ' ').title()
                desc = descs[i] if i < len(descs) else ''
                try:
                    needed = int(counts[i]) if i < len(counts) else 1
                except Exception:
                    needed = 1
                needed = max(1, min(99, needed))

                role_rows.append((event_id, name, desc, needed))

            if role_rows:
                with db.get_cursor() as c2:
                    c2.executemany("""
                        INSERT INTO event_volunteer_roles
                            (event_id, role_name, role_description, required_count, current_count)
                        VALUES
                            (%s, %s, %s, %s, 0)
                    """, role_rows)

            flash('Event created successfully!', 'success')
            return redirect(url_for('admin_home'))

        # GET request - provide empty form_data
        empty_form_data = {}
        return render_template('create_event.html', 
                             types=AVAILABLE_EVENT_TYPES, 
                             available_locations=AVAILABLE_LOCATIONS,
                             form_data=empty_form_data)

    except Exception as e:
        print(f"[create_event] error: {e}")
        flash('Database error occurred. Please try again.', 'error')
        # Also provide empty form_data for exception handling
        empty_form_data = {}
        return render_template('create_event.html', 
                             types=AVAILABLE_EVENT_TYPES, 
                             available_locations=AVAILABLE_LOCATIONS,
                             form_data=empty_form_data)


# ========= Admin profile helpers =========
def _fetch_profile_row_admin(user_id: int):
    """Admin: fetch a single user's basic fields including user_id (template needs it)."""
    with db.get_cursor() as c:
        c.execute("""
            SELECT user_id, username, email, first_name, last_name, location, role,
                   user_image, created_at, updated_at, status, biography, ban_reason
              FROM users
             WHERE user_id = %s
        """, (user_id,))
        return c.fetchone()

def _load_profile_bundle_admin(user_id: int):
    """
    Return a bundle:
      (profile_row, event_participation, volunteer_history, num_participation, num_volunteer)
    """
    profile_row = _fetch_profile_row_admin(user_id)
    if not profile_row:
        return None, None, None, 0, 0

    # Event participation history
    with db.get_cursor() as c:
        c.execute("""
            SELECT e.event_title, e.event_date, ep.status
              FROM event_participants ep
              JOIN events e ON e.event_id = ep.event_id
             WHERE ep.user_id=%s
          ORDER BY e.event_date DESC, e.event_id DESC
        """, (user_id,))
        event_participation = c.fetchall()

    # Volunteer history
    with db.get_cursor() as c:
        c.execute("""
            SELECT e.event_title, e.event_date, r.role_name, ev.status
              FROM event_volunteers ev
              JOIN events e ON e.event_id = ev.event_id
              JOIN event_volunteer_roles r ON r.event_role_id = ev.event_role_id
             WHERE ev.user_id=%s
          ORDER BY e.event_date DESC, e.event_id DESC
        """, (user_id,))
        volunteer_history = c.fetchall()

    return (
        profile_row,
        event_participation,
        volunteer_history,
        len(event_participation or []),
        len(volunteer_history or [])
    )

@app.route('/admin/manage_users', methods=['GET', 'POST'])
@role_required('admin')
def manage_users():
    """User Management page

    Methods:
    - GET: Show user management interface
    - POST: Handle user role/status updates

    Access: Admin only
    """
    try:

        searchterm = None
        
        if request.method == 'POST':
            action = request.form.get('action')
            user_id = request.form.get('user_id')
            ban_reason = request.form.get('ban_reason')
            
            if action == 'change_role':
                new_role = request.form.get('new_role')
                with db.get_cursor() as cursor:
                    cursor.execute('''
                        UPDATE users 
                        SET role = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE user_id = %s
                    ''', (new_role, user_id))
                flash('User role updated successfully!', 'success')
                
            elif action == 'ban_user':
                with db.get_cursor() as cursor:
                    cursor.execute('''
                        UPDATE users 
                        SET status = 'banned', updated_at = CURRENT_TIMESTAMP, ban_reason= %s
                        WHERE user_id = %s
                    ''', (ban_reason, user_id,))
                flash('User has been banned.', 'success')
                
            elif action == 'unban_user':
                with db.get_cursor() as cursor:
                    cursor.execute('''
                        UPDATE users 
                        SET status = 'active', updated_at = CURRENT_TIMESTAMP
                        WHERE user_id = %s
                    ''', (user_id,))
                flash('User has been unbanned.', 'success')
    

            searchterm = request.form.get('searchterm')
            if searchterm:
                sqlsearch = f'%{searchterm}%'
                with db.get_cursor() as cursor:
                    cursor.execute("""
                        SELECT user_id, username, email, first_name, last_name, location, role, status, created_at
                        FROM users 
                        WHERE username LIKE %s OR first_name LIKE %s OR last_name LIKE %s OR CONCAT(first_name, ' ', last_name) LIKE %s
                    """, (sqlsearch, sqlsearch, sqlsearch, sqlsearch))
                    users = cursor.fetchall()
            else:
                with db.get_cursor() as cursor:
                    cursor.execute('''
                        SELECT user_id, username, email, first_name, last_name, 
                            location, role, status, created_at, updated_at
                        FROM users
                    ''')
                    users = cursor.fetchall()                

        else:

            time_order = request.args.get('time_order')
            user_order = request.args.get('user_order')
            
            if user_order:
                with db.get_cursor() as cursor:
                    cursor.execute('''
                        SELECT user_id, username, email, first_name, last_name, 
                            location, role, status, created_at, updated_at
                        FROM users
                        ORDER BY first_name ASC
                    ''')
                    users = cursor.fetchall()
            elif time_order: 
                with db.get_cursor() as cursor:
                    cursor.execute('''
                        SELECT user_id, username, email, first_name, last_name, 
                            location, role, status, created_at, updated_at
                        FROM users
                        ORDER BY created_at DESC
                    ''')
                    users = cursor.fetchall()
            else:
                with db.get_cursor() as cursor:
                    cursor.execute('''
                        SELECT user_id, username, email, first_name, last_name, 
                            location, role, status, created_at, updated_at
                        FROM users
                    ''')
                    users = cursor.fetchall()

        # Get user statistics
        with db.get_cursor() as cursor:
            cursor.execute('''
                SELECT 
                    COUNT(*) as total_users,
                    SUM(CASE WHEN role = 'participant' THEN 1 ELSE 0 END) as participants,
                    SUM(CASE WHEN role = 'volunteer' THEN 1 ELSE 0 END) as volunteers,
                    SUM(CASE WHEN role = 'admin' THEN 1 ELSE 0 END) as admins,
                    SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) as active_users,
                    SUM(CASE WHEN status = 'banned' THEN 1 ELSE 0 END) as banned_users
                FROM users
            ''')
            stats = cursor.fetchone()

        return render_template('manage_users.html', users=users, stats=stats, current_search=searchterm)

    except Exception as e:
        print(f"Manage users error: {e}")
        flash('Database error occurred. Please try again.', 'error')
        return render_template('manage_users.html', users=[], stats={})


@app.route('/admin/edit_event/<int:event_id>', methods=['GET'])
@role_required('admin')
def edit_event_page(event_id):
    """Edit event page - Admin only"""
    try:
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT event_id, event_title, event_description, event_type,
                       event_location, event_date, event_time, max_participants,
                       status, event_photo_path
                FROM events
                WHERE event_id = %s
            """, (event_id,))
            event = cursor.fetchone()
            if not event:
                flash('Event not found.', 'error')
                return redirect(url_for('admin_home'))

            # Parse existing location into venue and region
            venue, region = parse_event_location(event.get('event_location', ''))
            
            # Add parsed values to event data
            event['venue'] = venue
            event['region'] = region

            # Current registered count
            cursor.execute("""
                SELECT COUNT(*) AS cnt
                FROM event_participants
                WHERE event_id=%s AND status='registered'
            """, (event_id,))
            row = cursor.fetchone()
            event['registered_count'] = (row and row['cnt']) or 0

            # ======================
            # Add Event Records Data
            # ======================
            
            # Get volunteer statistics
            cursor.execute("""
            SELECT 
                COALESCE(SUM(required_count), 0) as required_volunteers,
                COALESCE(SUM(current_count), 0) as volunteer_count
                FROM event_volunteer_roles 
                WHERE event_id = %s
            """, (event_id,))
            volunteer_stats = cursor.fetchone()
            
            # Check if results have been uploaded
            cursor.execute("""
                SELECT COUNT(*) as result_count
                FROM race_results rr
                JOIN event_participants ep ON rr.participation_id = ep.participation_id
                WHERE ep.event_id = %s
            """, (event_id,))
            result_stats = cursor.fetchone()
            
            # Add additional data to event dictionary
            event['volunteer_count'] = volunteer_stats.get('volunteer_count', 0) if volunteer_stats else 0
            event['required_volunteers'] = volunteer_stats.get('required_volunteers', 0) if volunteer_stats else 0
            event['has_results'] = (result_stats.get('result_count', 0) > 0) if result_stats else False

            # Create form_data from existing event data for template
            form_data = {
                'title': event.get('event_title', ''),
                'type': event.get('event_type', ''),
                'venue': venue,
                'region': region,
                'description': event.get('event_description', ''),
                'date': str(event.get('event_date', '')) if event.get('event_date') else '',
                'time': str(event.get('event_time', ''))[:5] if event.get('event_time') else '',
                'max_participants': event.get('max_participants', '')
            }

        return render_template('edit_event.html', 
                             event=event,
                             available_locations=AVAILABLE_LOCATIONS,
                             available_event_types=AVAILABLE_EVENT_TYPES,
                             form_data=form_data)

    except Exception as e:
        print(f"Edit event page error: {e}")
        flash('Failed to load edit page.', 'error')
        return redirect(url_for('admin_home'))


@app.route('/admin/edit_event', methods=['POST'])
@role_required('admin')
def edit_event():
    """Update event - Admin only"""
    try:
        event_id = request.form.get('event_id')
        if not event_id:
            flash('Invalid event id.', 'error')
            return redirect(url_for('admin_home'))

        # Read form values
        title = (request.form.get('event_title') or '').strip()
        description = (request.form.get('event_description') or '').strip()
        region = request.form.get('region', '').strip()
        venue = request.form.get('venue', '').strip()
        event_date = request.form.get('event_date') or None
        event_time_str = (request.form.get('event_time') or '').strip()

        # Validation for region and venue
        region_error = None
        venue_error = None
        errors = False
        
        if not region:
            region_error = 'Please select a region.'
            errors = True
        elif region not in AVAILABLE_LOCATIONS:
            region_error = 'Please select a valid region from the list.'
            errors = True
            
        if not venue:
            venue_error = 'Please enter a venue name.'
            errors = True
        elif len(venue.strip()) < 3:
            venue_error = 'Venue name must be at least 3 characters.'
            errors = True

        # Return to form with errors if validation failed
        if errors:
            flash('Please fix the venue and region information.', 'error')
            return redirect(url_for('edit_event_page', event_id=event_id))

        # Combine location for database storage
        location = f"{venue}, {region}"

        # Date validation
        if event_date:
            try:
                parsed_date = datetime.strptime(event_date, "%Y-%m-%d").date()
                if parsed_date < datetime.today().date():
                    flash('Event date cannot be in the past', 'error')
                    return redirect(url_for('edit_event_page', event_id=event_id))
            except ValueError:
                flash('Invalid date format', 'error')
                return redirect(url_for('edit_event_page', event_id=event_id))

        # Max participants validation
        mp_raw = (request.form.get('max_participants') or '').strip()
        try:
            max_participants = int(mp_raw) if mp_raw != '' else 0
            if max_participants < 0:
                max_participants = 0
        except ValueError:
            max_participants = 0

        # Get current event data
        with db.get_cursor() as c0:
            c0.execute("SELECT event_type, event_time FROM events WHERE event_id=%s", (event_id,))
            prev = c0.fetchone()
            current_db_type = (prev and prev['event_type']) or None
            prev_time = (prev and prev['event_time'])

        # Handle event_type
        event_type_in = (request.form.get('event_type') or '').strip()
        event_type_db = event_type_in or current_db_type or '5km Run'

        # Handle event_time
        if event_time_str:
            try:
                hh, mm = event_time_str.split(':', 1)
                h = int(hh); m = int(mm)
                event_time_db = timedelta(hours=h, minutes=m)
            except Exception:
                event_time_db = prev_time if prev_time is not None else timedelta(0)
        else:
            event_time_db = prev_time if prev_time is not None else timedelta(0)

        # Update DB
        with db.get_cursor() as cursor:
            cursor.execute("""
                UPDATE events
                SET event_title=%s,
                    event_description=%s,
                    event_type=%s,
                    event_location=%s,
                    event_date=%s,
                    event_time=%s,
                    max_participants=%s,
                    updated_at=CURRENT_TIMESTAMP
                WHERE event_id=%s
            """, (title, description, event_type_db, location,
                  event_date, event_time_db, max_participants, event_id))

            # Update status based on registrations
            cursor.execute("""
                SELECT COUNT(*) AS cnt
                FROM event_participants
                WHERE event_id=%s AND status='registered'
            """, (event_id,))
            row = cursor.fetchone()
            registered_count = (row and row['cnt']) or 0

            cursor.execute("SELECT event_date FROM events WHERE event_id=%s", (event_id,))
            date_row = cursor.fetchone()
            current_event_date = date_row['event_date'] if date_row else None

            if (current_event_date and current_event_date < date.today() and
                registered_count >= (max_participants or 0) and max_participants > 0):
                new_status = 'completed'
            else:
                new_status = 'scheduled'

            cursor.execute("""
                UPDATE events
                SET status = CASE
                    WHEN status='cancelled' THEN status
                    ELSE %s
                END
                WHERE event_id=%s
            """, (new_status, event_id))

        flash('Event updated successfully.', 'success')
        return redirect(url_for('admin_home'))

    except Exception as e:
        print(f"Edit event error: {e}")
        flash('Failed to update event.', 'error')
        return redirect(url_for('admin_home'))


@app.route('/admin/edit_volunteer/<int:event_id>', methods=['GET','POST'])
@role_required('admin')
def edit_volunteer(event_id):
    """Update event - Admin only"""
    try:
        if not event_id:
            flash('Invalid event id.', 'error')
            return redirect(url_for('admin_home'))
        
        # Get volunteer role types
        with db.get_cursor() as cursor:
            cursor.execute("""SELECT DISTINCT role_name
                                FROM event_volunteer_roles 
                            """)
            all_volunteer_role = cursor.fetchall()      
        

        # Get volunteer role types for select event
        with db.get_cursor() as cursor:  
            cursor.execute("""
                                SELECT role_name, required_count
                                FROM event_volunteer_roles
                                WHERE event_id=%s
                            """, (event_id,))
            volunteer_roles = cursor.fetchall()  

        # get the existing roles for select event and send to a list
        existing_roles = []  
        for role in volunteer_roles: 
            existing_roles.append(role['role_name']) 

        if request.method == 'POST':

            volunteer_num = request.form.getlist('volunteer_num[]')
            volunteer_roletype = request.form.getlist('volunteer_roletype[]')

            new_volunteer = None
            new_volunteer_count = 0
            new_volunteer = request.form.get('role')
            new_volunteer_count = request.form.get('new_volunteer_count')
            
            if new_volunteer and int(new_volunteer_count) > 0:
                with db.get_cursor() as cursor:
                    # get the role description of the role for new events
                    cursor.execute("SELECT role_description FROM event_volunteer_roles WHERE role_name=%s", (new_volunteer,))
                    row = cursor.fetchone()
                    role_description = row['role_description']
                    cursor.execute('''INSERT INTO event_volunteer_roles (event_id, role_name, role_description, required_count)
                                    VALUES (%s, %s, %s, %s)''', (event_id, new_volunteer, role_description, new_volunteer_count))
                return redirect(url_for('edit_volunteer', event_id=event_id))


            # update existing role
            with db.get_cursor() as cursor:
                    for role_name, required_count in zip(volunteer_roletype, volunteer_num):
                        required_count = int(required_count)
                        if required_count > 0:
                            cursor.execute("""UPDATE event_volunteer_roles
                                              SET required_count = %s
                                              WHERE event_id = %s AND role_name = %s;""",(required_count, event_id,role_name, ))
                        else:
                            cursor.execute('DELETE FROM event_volunteer_roles WHERE event_id = %s AND role_name = %s;', (event_id,role_name,))

            

            flash('Event updated successfully.', 'success')
            return redirect(url_for('admin_home'))

            

        else:
            return render_template('edit_volunteer.html', volunteer_roles=volunteer_roles, event_id=event_id, all_volunteer_role=all_volunteer_role, existing_roles= existing_roles)


    except Exception as e:
        print(f"Edit volunteer error: {e}")
        flash('Failed to update volunteer.', 'error')
        return redirect(url_for('admin_home'))
    

@app.route('/adminprofile')
@role_required('admin')
def adminprofile():
    """Legacy shim: validate ?user_id then redirect to the new admin_profile route."""
    user_id = (request.args.get("user_id") or "").strip()

    # Validate user_id
    if not user_id:
        flash('No user ID provided.', 'error')
        return redirect(url_for('manage_users'))

    if not user_id.isdigit():
        flash('Invalid user ID format.', 'error')
        return redirect(url_for('manage_users'))

    # Redirect to the canonical route
    return redirect(url_for("admin_profile", user_id=int(user_id)))

    

@app.route("/admin/users/<int:user_id>/profile", methods=["GET"])
@role_required("admin")
def admin_profile(user_id: int):
    """
    Admin view of a user's profile:
    - Left side: editable profile card (admin can edit fields or avatar)
    - Right side: user's participation/volunteer history
    """
    try:
        (profile_row,
         event_participation,
         volunteer_history,
         num_participation,
         num_volunteer) = _load_profile_bundle_admin(user_id)

        if not profile_row:
            flash("User not found.", "error")
            return redirect(url_for("manage_users"))

        return render_template(
            "admin_profile.html",
            profile=profile_row,
            event_participation=event_participation,
            volunteer_history=volunteer_history,
            num_participation=num_participation,
            num_volunteer=num_volunteer,
            available_locations=AVAILABLE_LOCATIONS,
            is_admin=True,  # tells template to render editable fields on left side
        )
    except Exception as e:
        print(f"Admin profile error(GET): {e}")
        flash("Database error occurred while loading user profile.", "error")
        return redirect(url_for("manage_users"))


@app.route("/admin/users/<int:user_id>/profile/edit", methods=["GET", "POST"])
@role_required("admin")
def admin_edit_profile(user_id: int):
    """
    Admin save handler for the left-side form:
      - action=update_info   : update textual fields (names, username, email, role, status, etc.)
      - action=update_avatar : upload/remove profile image
    """
    action = (request.form.get("action") or "").strip()

    # Load current record to perform delta update and validations
    current = _fetch_profile_row_admin(user_id)
    if not current:
        flash("User not found.", "error")
        return redirect(url_for("manage_users"))

    # ---------- A) Update basic info ----------
    if action == "update_info":
        first_name = (request.form.get("first_name") or "").strip()
        last_name  = (request.form.get("last_name")  or "").strip()
        username   = (request.form.get("username")   or "").strip()
        email      = (request.form.get("email")      or "").strip()
        location   = (request.form.get("location")   or "").strip()
        role       = (request.form.get("role")       or current["role"]).strip()
        status     = (request.form.get("status")     or current["status"]).strip()
        ban_reason = (request.form.get("ban_reason") or "").strip()
        biography  = (request.form.get("bio") or request.form.get("biography") or "").strip()

        errs = {}
        if not first_name:
            errs["first_name_error"] = "First name is required."
        if not last_name:
            errs["last_name_error"]  = "Last name is required."
        if not username or not re.match(r"^[A-Za-z0-9_]+$", username):
            errs["username_error"] = "Username: letters, numbers, underscores only."
        if not email or not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[A-Za-z]{2,}$', email):
            errs["email_error"] = "Invalid email format."
        if not location or location not in AVAILABLE_LOCATIONS:
            errs["location_error"] = "Select a valid location."

        # Uniqueness checks excluding the same user
        with db.get_cursor() as c:
            c.execute("SELECT user_id FROM users WHERE username=%s AND user_id<>%s", (username, user_id))
            if c.fetchone():
                errs["username_error"] = "Username already taken."
            c.execute("SELECT user_id FROM users WHERE email=%s AND user_id<>%s", (email, user_id))
            if c.fetchone():
                errs["email_error"] = "Email already in use."

        if errs:
            for msg in errs.values():
                flash(msg, "error")
            return redirect(url_for("admin_profile", user_id=user_id))

        # Build delta SQL
        sets, params = [], []
        def add(col, val, key):
            if (current.get(key) or "") != val:
                sets.append(f"{col}=%s"); params.append(val)

        add("first_name", first_name, "first_name")
        add("last_name",  last_name,  "last_name")
        add("username",   username,   "username")
        add("email",      email,      "email")
        add("location",   location,   "location")
        add("role",       role,       "role")
        add("status",     status,     "status")
        add("ban_reason", ban_reason, "ban_reason")
        add("biography",  biography,  "biography")

        if not sets:
            flash("No changes detected.", "info")
            return redirect(url_for("admin_profile", user_id=user_id))

        sets.append("updated_at=CURRENT_TIMESTAMP")
        sql = f"UPDATE users SET {', '.join(sets)} WHERE user_id=%s"
        params.append(user_id)

        try:
            with db.get_cursor() as c:
                c.execute(sql, params)
                c.connection.commit()
            flash("Profile updated.", "success")
        except Exception as e:
            print("admin_edit_profile(update_info) failed:", e)
            flash("Database error while updating profile.", "error")

        return redirect(url_for("admin_profile", user_id=user_id))

    # ---------- B) Avatar upload/remove ----------
    elif action == "update_avatar":
        remove_image = request.form.get("remove_image")

        # Read current relative path
        with db.get_cursor() as c:
            c.execute("SELECT user_image FROM users WHERE user_id=%s", (user_id,))
            row = c.fetchone()
            current_rel = row["user_image"] if row else None

        # Resolve target directory (static/<UPLOAD_FOLDER>)
        abs_dir, upload_subdir = get_upload_dirs()
        os.makedirs(abs_dir, exist_ok=True)


        # Remove avatar
        if remove_image:
            if current_rel:
                abs_old = os.path.join(app.root_path, "static", current_rel)
                if os.path.exists(abs_old):
                    try:
                        os.remove(abs_old)
                    except Exception:
                        pass
            with db.get_cursor() as c:
                c.execute("UPDATE users SET user_image=NULL, updated_at=CURRENT_TIMESTAMP WHERE user_id=%s", (user_id,))
                c.connection.commit()
            flash("Profile image removed.", "success")
            return redirect(url_for("admin_profile", user_id=user_id))

        # Upload avatar
        file = request.files.get("profile_picture")
        if not file or not file.filename:
            flash("Please choose an image file.", "error")
            return redirect(url_for("admin_profile", user_id=user_id))

        if not allowed_file(file.filename, PROFILE_ALLOWED_EXTENSIONS):
            flash("Invalid file type. Please upload PNG/JPG/JPEG only.", "error")
            return redirect(url_for("admin_profile", user_id=user_id))

        ext = os.path.splitext(file.filename)[1].lower()
        if ext == ".jpeg":
            ext = ".jpg"
        if ext not in (".jpg", ".png"):
            flash("Only JPG or PNG is allowed.", "error")
            return redirect(url_for("admin_profile", user_id=user_id))

        # Clear residual old extension files
        for old_ext in (".jpg", ".png"):
            old_path = os.path.join(abs_dir, f"users_{user_id}{old_ext}")
            if os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except Exception:
                    pass

        target_name = f"users_{user_id}{ext}"
        target_abs  = os.path.join(abs_dir, target_name)
        try:
            file.save(target_abs)
            rel_path = f"{upload_subdir}/{target_name}"
            with db.get_cursor() as c:
                c.execute("""
                    UPDATE users
                       SET user_image=%s, updated_at=CURRENT_TIMESTAMP
                     WHERE user_id=%s
                """, (rel_path, user_id))
                c.connection.commit()
            flash("Profile image updated.", "success")
        except Exception as e:
            print("admin_edit_profile(update_avatar) failed:", e)
            flash("Failed to upload profile picture.", "error")

        return redirect(url_for("admin_profile", user_id=user_id))

    # Unknown action
    flash("Unsupported action.", "error")
    return redirect(url_for("admin_profile", user_id=user_id))



@app.route('/admin/cancel_event/<int:event_id>', methods=['POST'])
@role_required('admin')
def cancel_event(event_id):
    """Cancel an event - Admin only"""
    try:
        with db.get_cursor() as cursor:
            # Check if event exists and get current status
            cursor.execute("""
                SELECT event_title, status, event_date
                FROM events
                WHERE event_id = %s
            """, (event_id,))
            
            event = cursor.fetchone()
            
            if not event:
                flash('Event not found.', 'error')
                return redirect(url_for('admin_home'))
            
            # Check if event is already cancelled
            if event['status'] == 'cancelled':
                flash('This event is already cancelled.', 'warning')
                return redirect(url_for('admin_home'))
            
            # Cannot cancel completed events
            if event['status'] == 'completed':
                flash('Cannot cancel a completed event.', 'error')
                return redirect(url_for('admin_home'))
            
            # Change event status to 'cancelled'
            cursor.execute("""
                UPDATE events 
                SET status = 'cancelled', updated_at = CURRENT_TIMESTAMP
                WHERE event_id = %s
            """, (event_id,))
            
            # Cancel registered participants as well (optional)
            cursor.execute("""
                UPDATE event_participants 
                SET status = 'cancelled', updated_at = CURRENT_TIMESTAMP
                WHERE event_id = %s AND status = 'registered'
            """, (event_id,))
            
            # Cancel accepted volunteers as well (optional)
            cursor.execute("""
                UPDATE event_volunteers 
                SET status = 'cancelled', updated_at = CURRENT_TIMESTAMP
                WHERE event_id = %s AND status = 'accepted'
            """, (event_id,))
            
            flash(f'Event "{event["event_title"]}" has been cancelled successfully.', 'success')
            
    except Exception as e:
        print(f"Cancel event error: {e}")
        flash('Failed to cancel event. Please try again.', 'error')
    
    return redirect(url_for('admin_home'))
