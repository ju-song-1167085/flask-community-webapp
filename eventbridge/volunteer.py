from eventbridge import app, db
from eventbridge.user import login_required, role_required, check_event_conflict 
from eventbridge.util import format_nz_date, format_nz_time
from flask import redirect, render_template, session, url_for, request, flash, send_file, make_response, jsonify
from datetime import datetime, date, timedelta
import csv
import re
from io import StringIO, BytesIO
from markupsafe import Markup

# ReportLab PDF generation imports
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm


# =============================================================================
# VOLUNTEER ROUTES 
# =============================================================================

@app.route('/volunteer/home')
@role_required('admin', 'volunteer')  
def volunteer_home():
    """Simplified Volunteer dashboard - display summary only"""
    
    user_id = session['user_id']
    
    try:
        with db.get_cursor() as cursor:
            # Count upcoming roles
            cursor.execute('''
                SELECT COUNT(*) as count
                FROM event_volunteers ev
                JOIN events e ON ev.event_id = e.event_id
                WHERE ev.user_id = %s AND e.event_date >= CURDATE()
            ''', (user_id,))
            upcoming_count = cursor.fetchone()['count']
            
            # Count available roles
            cursor.execute('''
                SELECT COUNT(*) as count
                FROM event_volunteer_roles evr
                JOIN events e ON evr.event_id = e.event_id
                WHERE e.event_date >= CURDATE()
                AND evr.current_count < evr.required_count
            ''')
            available_count = cursor.fetchone()['count']

            # Upcoming Events (simple list)
            cursor.execute('''
                SELECT
                    e.event_id,
                    e.event_title,
                    e.event_date,
                    e.event_time,
                    e.event_location,
                    e.event_type
                FROM events e
                WHERE e.status = 'scheduled'
                  AND e.event_date >= CURDATE()
                ORDER BY e.event_date ASC, e.event_time ASC
                LIMIT 5
            ''')
            latest_events = cursor.fetchall()

            # My next 3 volunteer assignments
            cursor.execute('''
                SELECT
                    e.event_id,
                    e.event_title,
                    e.event_location,
                    e.event_date,
                    e.event_time,
                    evr.role_name,
                    ev.status
                FROM event_volunteers ev
                JOIN events e ON ev.event_id = e.event_id
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                WHERE ev.user_id = %s
                  AND e.event_date >= CURDATE()
                ORDER BY e.event_date ASC, e.event_time ASC
                LIMIT 3
            ''', (user_id,))
            my_schedule = cursor.fetchall()

        return render_template(
            'volunteer_home.html',  # New simple template
            upcoming_count=upcoming_count,
            available_count=available_count,
            latest_events=latest_events,
            my_schedule=my_schedule
        )

    except Exception as e:
        flash('Error loading dashboard. Please try again.', 'error')
        return render_template(
            'volunteer_home.html',
            upcoming_count=0,
            available_count=0,
            latest_events=[],
            my_schedule=[]
        )

@app.route('/volunteer/my-roles')
@role_required('admin', 'volunteer')
def my_volunteer_list():
    """Redirect to unified volunteer page"""
    return redirect(url_for('my_volunteer_page'))


@app.route('/volunteer/available-roles', endpoint='my_volunteer_page')
@role_required('admin', 'volunteer')  
def my_volunteer_page():
    """Unified volunteer roles page - browse and manage (with role filter added)"""
    
    user_id = session['user_id']
    
    # Handle POST (volunteer application)
    if request.method == 'POST':
        return apply_volunteer_role()  # Reuse existing function
    
    # GET - display page
    # Filter parameters (role_filter added)
    interest_filter = request.args.get('interest', '')
    time_filter = request.args.get('time', '')
    location_filter = request.args.get('location', '')
    role_filter = request.args.get('role_filter', '')  # New filter

    try:
        with db.get_cursor() as cursor:
            # FIRST: Get user's applied events (existing logic unchanged)
            cursor.execute('''
                SELECT DISTINCT ev.event_id, evr.role_name, ev.volunteer_assignment_id
                FROM event_volunteers ev
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                WHERE ev.user_id = %s AND ev.status = 'confirmed'
            ''', (user_id,))
            
            user_applied_events = {}
            user_applied_event_ids = set()
            for applied in cursor.fetchall():
                user_applied_events[applied['event_id']] = {
                    'role_name': applied['role_name'],
                    'assignment_id': applied['volunteer_assignment_id']
                }
                user_applied_event_ids.add(applied['event_id'])

            # SECOND: Get events with available roles OR events user has already applied for
            # Modified section: Use completely different queries based on role_filter
            
            if role_filter:
                # When role filter exists: only events with that specific role
                query = '''
                    SELECT DISTINCT 
                        e.event_id, e.event_title, e.event_date, e.event_time,
                        e.event_location, e.event_type, e.event_description
                    FROM events e
                    JOIN event_volunteer_roles evr ON e.event_id = evr.event_id
                    WHERE e.event_date >= CURDATE()
                      AND e.status = 'scheduled'
                      AND (evr.required_count - evr.current_count) > 0
                      AND evr.role_name = %s
                '''
                params = [role_filter]
                
            else:
                # When no role filter: use existing logic unchanged
                query = '''
                    SELECT DISTINCT 
                        e.event_id, e.event_title, e.event_date, e.event_time,
                        e.event_location, e.event_type, e.event_description
                    FROM events e
                    WHERE e.event_date >= CURDATE()
                      AND e.status = 'scheduled'
                      AND (
                        -- Events with available roles
                        EXISTS (
                            SELECT 1 FROM event_volunteer_roles evr 
                            WHERE evr.event_id = e.event_id 
                            AND (evr.required_count - evr.current_count) > 0
                        )
                        -- OR events user has already applied for
                        OR e.event_id IN (''' + ','.join(['%s'] * len(user_applied_event_ids)) + ''')
                      )
                '''
                params = list(user_applied_event_ids) if user_applied_event_ids else []
                
                # Handle case when user has no applied events
                if not user_applied_event_ids:
                    query = query.replace('OR e.event_id IN ()', '')

            # Apply remaining filters (existing logic)
            if interest_filter:
                query += ' AND e.event_type = %s'
                params.append(interest_filter)
                
            # Restore existing time_filter logic
            if time_filter == 'morning':
                query += ' AND TIME(e.event_time) BETWEEN "06:00:00" AND "12:00:00"'
            elif time_filter == 'afternoon':
                query += ' AND TIME(e.event_time) BETWEEN "12:00:00" AND "18:00:00"'
            elif time_filter == 'evening':
                query += ' AND TIME(e.event_time) BETWEEN "18:00:00" AND "22:00:00"'

            if location_filter:
                query += ' AND e.event_location LIKE %s'
                params.append(f'%{location_filter}%')
                
            query += ' ORDER BY e.event_date ASC, e.event_time ASC'
            
            cursor.execute(query, tuple(params))
            events = cursor.fetchall() or []

            # Process events for display (maintain existing logic)
            upcoming_events = []
            for event in events:
                # Get available roles for this event
                cursor.execute('''
                    SELECT event_role_id, role_name, role_description, 
                           required_count, current_count,
                           (required_count - current_count) AS available_slots
                    FROM event_volunteer_roles 
                    WHERE event_id = %s 
                    AND (required_count - current_count) > 0
                    ORDER BY role_name
                ''', (event['event_id'],))
                
                available_roles_for_event = cursor.fetchall() or []
                
                upcoming_events.append({
                    'event': event,
                    'available_roles': available_roles_for_event,
                    'user_applied': user_applied_events.get(event['event_id'])
                })

            # Get all user's roles (for My Schedule section)
            cursor.execute('''
                SELECT 
                    e.event_id, e.event_title, e.event_date, e.event_time,
                    e.event_location, e.event_type,
                    evr.role_name, ev.status, ev.volunteer_assignment_id
                FROM event_volunteers ev
                JOIN events e ON ev.event_id = e.event_id
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                WHERE ev.user_id = %s
                ORDER BY e.event_date DESC
            ''', (user_id,))
            
            all_roles = cursor.fetchall()
            
            # Separate upcoming vs past
            upcoming_roles = []
            past_roles = []
            
            for role in all_roles:
                if role['event_date'] and role['event_date'] >= datetime.now().date():
                    upcoming_roles.append(role)
                else:
                    past_roles.append(role)

            # Filter dropdown options
            cursor.execute('''
                SELECT DISTINCT event_type 
                FROM events 
                WHERE event_date >= CURDATE() AND status = 'scheduled'
                ORDER BY event_type
            ''')
            event_types = [row['event_type'] for row in cursor.fetchall()]
            
            # Define 13 volunteer roles list (for filter dropdown)
            roles = [
                {'name': 'Event Coordinator', 'desc': "Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues."},
                {'name': 'Registration Assistant', 'desc': "Welcomes participants, checks them in, and helps with new registrations."},
                {'name': 'Course Marshal', 'desc': "Positioned along the course to guide participants, cheer them on, and report any incidents."},
                {'name': 'Timekeeper', 'desc': "Records finish times for participants, either manually or with basic timing software."},
                {'name': 'Results Recorder', 'desc': "Assists with entering and uploading participant times and attendance after the event."},
                {'name': 'Route Setup Crew', 'desc': "Arrives early to set up signage, cones, and markers along the course."},
                {'name': 'Pack-down Crew', 'desc': "Helps dismantle and store equipment after the event."},
                {'name': 'Tail Walker/Cyclist', 'desc': "Walks or cycles behind the last participant to ensure no one is left behind and everyone returns safely."},
                {'name': 'Photographer/Social Media Volunteer', 'desc': "Captures event photos and helps create content for EventBridge's online platforms."},
                {'name': "First Timers' Host", 'desc': "Greets and orients new participants, explains the course, and answers any questions."},
                {'name': 'Safety & First Aid Support', 'desc': "On-site volunteer trained in basic first aid, ready to respond to minor injuries or emergencies."},
                {'name': 'Volunteer Coordinator', 'desc': "Confirms who's volunteering at each event, assigns roles, and ensures volunteers are briefed and supported."},
                {'name': 'Bike Marshal', 'desc': "Guides cyclists at key points, helps manage spacing, and ensures route safety (for cycling events)."}
            ]

        return render_template(
            'my_volunteer_page.html',
            upcoming_events=upcoming_events,
            event_types=event_types,
            roles=roles,  # Add roles list
            current_filters={
                'interest': interest_filter,
                'time': time_filter,
                'location': location_filter,
                'role_filter': role_filter  # Role filter state
            },
            upcoming_roles=upcoming_roles,
            past_roles=past_roles,
            total_roles=len(all_roles),
            confirmed_upcoming=len([r for r in upcoming_roles if r['status'] == 'confirmed'])
        )

    except Exception as e:
        print(f"[unified_volunteer_roles] error: {e}")
        flash('Error loading volunteer roles. Please try again.', 'error')
        
        # Even on error, provide roles list (so dropdown doesn't break)
        roles = [
            {'name': 'Event Coordinator', 'desc': "Oversees the entire event on the day, ensures safety protocols are followed, and resolves any on-site issues."},
            {'name': 'Registration Assistant', 'desc': "Welcomes participants, checks them in, and helps with new registrations."},
            {'name': 'Course Marshal', 'desc': "Positioned along the course to guide participants, cheer them on, and report any incidents."},
            {'name': 'Timekeeper', 'desc': "Records finish times for participants, either manually or with basic timing software."},
            {'name': 'Results Recorder', 'desc': "Assists with entering and uploading participant times and attendance after the event."},
            {'name': 'Route Setup Crew', 'desc': "Arrives early to set up signage, cones, and markers along the course."},
            {'name': 'Pack-down Crew', 'desc': "Helps dismantle and store equipment after the event."},
            {'name': 'Tail Walker/Cyclist', 'desc': "Walks or cycles behind the last participant to ensure no one is left behind and everyone returns safely."},
            {'name': 'Photographer/Social Media Volunteer', 'desc': "Captures event photos and helps create content for EventBridge's online platforms."},
            {'name': "First Timers' Host", 'desc': "Greets and orients new participants, explains the course, and answers any questions."},
            {'name': 'Safety & First Aid Support', 'desc': "On-site volunteer trained in basic first aid, ready to respond to minor injuries or emergencies."},
            {'name': 'Volunteer Coordinator', 'desc': "Confirms who's volunteering at each event, assigns roles, and ensures volunteers are briefed and supported."},
            {'name': 'Bike Marshal', 'desc': "Guides cyclists at key points, helps manage spacing, and ensures route safety (for cycling events)."}
        ]
        
        return render_template(
            'my_volunteer_page.html',
            upcoming_events=[],
            event_types=[],
            roles=roles,  # Provide roles list even in error situation
            current_filters={
                'interest': interest_filter,
                'time': time_filter,
                'location': location_filter,
                'role_filter': role_filter
            },
            upcoming_roles=[],
            past_roles=[],
            total_roles=0,
            confirmed_upcoming=0
        )

@app.route('/volunteer/apply', methods=['POST'])
@role_required('admin', 'volunteer')  
def apply_volunteer_role():
    """Apply for volunteer role - admin can also use"""
    
    event_role_id = request.form.get('event_role_id')
    
    # Simple validation
    if not event_role_id:
        flash('Please select a role.', 'error')
        return redirect(url_for('my_volunteer_page'))
    
    user_id = session['user_id']
    
    try:
        with db.get_cursor() as cursor:
            # Check if role exists and available
            cursor.execute('''
                SELECT evr.event_role_id, evr.event_id, evr.role_name, 
                       evr.required_count, evr.current_count,
                       e.event_title, e.event_date
                FROM event_volunteer_roles evr
                JOIN events e ON evr.event_id = e.event_id
                WHERE evr.event_role_id = %s
                AND e.event_date >= CURDATE()
                AND e.status = 'scheduled'
            ''', (event_role_id,))
            
            role_info = cursor.fetchone()
            
            if not role_info:
                flash('Role not available.', 'error')
                return redirect(url_for('my_volunteer_page'))
            
            # Check if user already applied for ANY role in this event (ONE ROLE PER EVENT)
            cursor.execute('''
                SELECT ev.volunteer_assignment_id, evr.role_name
                FROM event_volunteers ev
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                WHERE ev.user_id = %s AND ev.event_id = %s
            ''', (user_id, role_info['event_id']))
            
            existing_application = cursor.fetchone()
            if existing_application:
                flash(f'You have already applied for "{existing_application["role_name"]}" in this event. You can only volunteer for one role per event.', 'warning')
                return redirect(url_for('my_volunteer_page'))
            
            # Check if role is full
            if role_info['current_count'] >= role_info['required_count']:
                flash(f'{role_info["role_name"]} role is now full.', 'error')
                return redirect(url_for('my_volunteer_page'))
            
            # Check conflict with same date event
            is_valid, error_msg = check_event_conflict(user_id, role_info['event_id'], 'volunteer')
            if not is_valid:
                flash(error_msg, 'warning')
                return redirect(url_for('my_volunteer_page'))
            
            # Apply for role
            cursor.execute('''
                INSERT INTO event_volunteers 
                (user_id, event_id, event_role_id, status, application_date)
                VALUES (%s, %s, %s, 'confirmed', NOW())
            ''', (user_id, role_info['event_id'], event_role_id))
            
            # Update count
            cursor.execute('''
                UPDATE event_volunteer_roles 
                SET current_count = current_count + 1
                WHERE event_role_id = %s
            ''', (event_role_id,))
            
            flash(f'Successfully applied for {role_info["role_name"]} in {role_info["event_title"]}!', 'success')
            
    except Exception as e:
        flash('Error submitting application. Please try again.', 'error')
    
    return redirect(url_for('my_volunteer_list'))


@app.route('/volunteer/cancel/<int:assignment_id>', methods=['POST'])
@role_required('admin', 'volunteer')  # Admin can also access
def cancel_volunteer_application(assignment_id):
    """Cancel volunteer application - admin can also use"""
    
    user_id = session['user_id']
    
    try:
        with db.get_cursor() as cursor:
            # Check if it's user's application and can be cancelled
            cursor.execute('''
                SELECT ev.event_role_id, e.event_title, evr.role_name
                FROM event_volunteers ev
                JOIN events e ON ev.event_id = e.event_id
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                WHERE ev.volunteer_assignment_id = %s
                AND ev.user_id = %s
                AND ev.status = 'confirmed'
            ''', (assignment_id, user_id))
            
            application = cursor.fetchone()
            
            if not application:
                flash('Cannot cancel this application.', 'error')
                return redirect(url_for('my_volunteer_page'))
            
            # Delete application
            cursor.execute('''
                DELETE FROM event_volunteers 
                WHERE volunteer_assignment_id = %s AND user_id = %s
            ''', (assignment_id, user_id))
            
            # Update count
            cursor.execute('''
                UPDATE event_volunteer_roles 
                SET current_count = current_count - 1
                WHERE event_role_id = %s
            ''', (application['event_role_id'],))
            
            flash(f'Application for {application["role_name"]} cancelled.', 'success')
            
    except Exception as e:
        flash('Error cancelling application.', 'error')
    
    return redirect(url_for('my_volunteer_page'))  # Changed from my_volunteer_list


@app.route('/volunteer/history')
@role_required('admin', 'volunteer')  # Admin can also access
def volunteer_history():
    """Volunteer history - admin can also use"""
    
    user_id = session['user_id']
    
    try:
        with db.get_cursor() as cursor:
            # My next 3 volunteer assignments (newly added)
            cursor.execute('''
                SELECT
                    e.event_id,
                    e.event_title,
                    e.event_location,
                    e.event_date,
                    e.event_time,
                    evr.role_name,
                    ev.status
                FROM event_volunteers ev
                JOIN events e ON ev.event_id = e.event_id
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                WHERE ev.user_id = %s
                  AND e.event_date >= CURDATE()
                ORDER BY e.event_date ASC, e.event_time ASC
                LIMIT 3
            ''', (user_id,))
            my_schedule = cursor.fetchall()
            
            # Date formatting (newly added)
            for s in my_schedule:
                s['nz_date'] = format_nz_date(s.get['event_date'])
            
            # Existing volunteer history query
            cursor.execute('''
                SELECT 
                    e.event_title,
                    e.event_date,
                    e.event_time,
                    e.event_location,
                    e.event_type,
                    evr.role_name,
                    ev.status,
                    CASE 
                        WHEN evr.role_name = 'Event Coordinator' THEN 5
                        WHEN evr.role_name = 'Timekeeper' THEN 4
                        WHEN evr.role_name = 'Course Marshal' THEN 3
                        ELSE 2.5
                    END as service_hours
                FROM event_volunteers ev
                JOIN events e ON ev.event_id = e.event_id
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                WHERE ev.user_id = %s
                AND e.event_date < CURDATE()
                ORDER BY e.event_date DESC
            ''', (user_id,))
            
            volunteer_history = cursor.fetchall()
            
            # Simple stats
            total_events = len(volunteer_history)
            attended_events = len([h for h in volunteer_history if h['status'] == 'attended'])
            total_service_hours = sum(h['service_hours'] for h in volunteer_history if h['status'] == 'attended')
            
            # Most frequent role
            role_counts = {}
            for history in volunteer_history:
                if history['status'] == 'attended':
                    role = history['role_name']
                    role_counts[role] = role_counts.get(role, 0) + 1
            
            most_frequent_role = max(role_counts.items(), key=lambda x: x[1])[0] if role_counts else 'None'

        return render_template('volunteer_history.html',
                             volunteer_history=volunteer_history,
                             my_schedule=my_schedule,  # Newly added
                             total_events=total_events,
                             attended_events=attended_events,
                             total_service_hours=int(total_service_hours),
                             most_frequent_role=most_frequent_role,
                             role_stats=role_counts)
                             
    except Exception as e:
        flash('Error loading volunteer history.', 'error')
        return render_template('volunteer_history.html',
                             volunteer_history=[], 
                             my_schedule=[],  # Newly added
                             total_events=0, attended_events=0,
                             total_service_hours=0, most_frequent_role='None', role_stats={})
    


# Strict HH:MM:SS (24h, zero-padded) - keep for places that truly require strict format
TIME_STRICT_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d$")

# Lenient parser: accepts H:MM, HH:MM, H:MM:SS, HH:MM:SS and normalizes to HH:MM:SS
TIME_LAX_RE = re.compile(r"^\s*(\d{1,2}):([0-5]?\d)(?::([0-5]?\d))?\s*$")

def _is_csv(filename: str) -> bool:
    ''' Return True if filename looks like a .csv file (case-insensitive).'''
    return bool(filename) and filename.lower().endswith(".csv")


def _normalize_time(raw: str) -> tuple[bool, str]:
    """
    Try to normalize a time string to HH:MM:SS.
    Returns (ok, normalized). If ok is False, normalized echoes the original input.
    Accepted inputs include: '7:00', '07:00', '7:00:00', '08:32', '08:32:01'.
    """
    s = (raw or "").strip()
    m = TIME_LAX_RE.match(s)
    if not m:
        return False, raw
    h = int(m.group(1))
    mnt = int(m.group(2))
    sec = int(m.group(3) or 0)
    if not (0 <= h <= 23 and 0 <= mnt <= 59 and 0 <= sec <= 59):
        return False, raw
    return True, f"{h:02d}:{mnt:02d}:{sec:02d}"

def _get_event_date(event_id: int) -> date | None:
    ''' Fetch events. event_date; return date or None.'''
    with db.get_cursor() as cursor:
        cursor.execute("SELECT event_date FROM events WHERE event_id=%s", (event_id,))
        row = cursor.fetchone()
        return row["event_date"] if row else None

def _get_event_title(event_id: int) -> str | None:
    """Return the event title for display; None if not found."""
    with db.get_cursor() as cursor:
        cursor.execute("SELECT event_title FROM events WHERE event_id=%s", (event_id,))
        row = cursor.fetchone()
        return row["event_title"] if row else None



def _get_event_pid_user_maps(event_id: int):
    """
    Return two dicts for a given event:
      - pid2user: {participation_id:int -> username:str}
      - user2pid: {username_lower:str -> participation_id:int}
    """
    with db.get_cursor() as cursor:
        cursor.execute("""
            SELECT ep.participation_id, u.username
            FROM event_participants ep
            JOIN users u ON u.user_id = ep.user_id
            WHERE ep.event_id = %s
        """, (event_id,))
        rows = cursor.fetchall()

    pid2user: dict[int, str] = {}
    user2pid: dict[str, int] = {}
    for r in rows:
        pid = int(r["participation_id"])
        uname = (r["username"] or "").strip()
        pid2user[pid] = uname
        user2pid[uname.lower()] = pid
    return pid2user, user2pid


# --- Unified error responder: saves errors to session and returns CSV/PDF links ---
def _return_errors(errors_list, is_ajax, who=None, event_id=None):
    """Save errors to session and return a response with CSV/PDF download links."""
    session['last_upload_errors'] = errors_list or []
    if who:
        session['last_upload_prepared_by'] = who
    if event_id is not None:
        session['last_upload_event_id'] = event_id
    if not session.get('last_results_recorded_at'):
        session['last_results_recorded_at'] = datetime.now().strftime("%d/%m/%Y %H:%M")  # 24h

    link_csv = url_for("download_last_errors")
    link_pdf = url_for("download_last_errors_pdf")

    if is_ajax:
        return jsonify({
            "ok": False,
            "errors": errors_list or ["Unknown error."],
            "download_csv": link_csv,
            "download_pdf": link_pdf
        }), 400

    # HTML flow: flash top errors and links, then redirect
    for e in (errors_list or [])[:25]:
        flash(e, "error")
    if len(errors_list or []) > 25:
        flash(f"... and {len(errors_list)-25} more errors.", "error")

    flash(Markup(
        f"{len(errors_list or [])} error(s) found. No data was saved. "
        f"<a href='{link_csv}'>Download CSV</a> | "
        f"<a href='{link_pdf}'>Download PDF</a>."
    ), "error")
    return redirect(url_for('upload_results'))


@app.route('/volunteer/upload-results', methods=['GET', 'POST'])
@role_required('admin', 'volunteer')
def upload_results():
    """Upload CSV to record results; supports dry-run validation and error report download (CSV/PDF)."""

    # Load events for the dropdown
    with db.get_cursor() as cursor:
        cursor.execute("""
                       SELECT event_id, event_title, event_date, event_time, event_location, status
                       FROM events
                       ORDER BY event_date DESC, event_id DESC
                       """
                       )
        events = cursor.fetchall()

    # Build two lists for optgroups
    today = date.today()
    cutoff = today - timedelta(days=90)

    events_upcoming = []  # "Upcoming / Today"
    events_past = []      # "Past (last 90 days)"

    for e in events:
        d = e.get('event_date')
        s = e.get('status')

        # Skip cancelled events in the picker
        if not d or s == 'cancelled':
            continue

        # Upcoming or today (only scheduled ones)
        if d >= today and s == 'scheduled':
            events_upcoming.append(e)
        # Past window (allow scheduled or completed)
        elif d <= today and d >= cutoff and s in ('completed', 'scheduled'):
            events_past.append(e)

    # Sort once after the loop (moved out of the for-loop)
    events_upcoming.sort(key=lambda e: (e['event_date'], e['event_id']))
    events_past.sort(key=lambda e: (e['event_date'], e['event_id']), reverse=True)

    if request.method == 'GET':
        # Render page with grouped lists for the dropdowns
        return render_template(
            'upload_results.html',
            events_upcoming=events_upcoming,
            events_past=events_past
        )

    # POST - handle upload
    event_id_raw = (request.form.get("event_id") or "").strip()
    file = request.files.get("csv_file")
    replace_all = request.form.get("replace_all") == "1"
    validate_only = request.form.get("validate_only") == "1"  # dry-run flag

    # Detect AJAX (our fetch sets X-Requested-With: fetch and Accept: application/json)
    hdr_xrw = (request.headers.get("X-Requested-With") or "").lower()
    is_ajax = (hdr_xrw in ("fetch", "xmlhttprequest")) or ("application/json" in (request.headers.get("Accept") or ""))

    # Compute display name once; used for error PDFs too
    who = (
            (request.form.get("prepared_by") or "").strip()
            or f"{(session.get('first_name') or '').strip()} {(session.get('last_name') or '').strip()}".strip()
            or (session.get('username') or '').strip()
            or "Unknown"
        )

    # Basic validations
    if not event_id_raw.isdigit():
        return _return_errors(["Please choose a valid event."], is_ajax, who)

    event_id = int(event_id_raw)
    event_date = _get_event_date(event_id)
    if not event_date:
        return _return_errors(["Event not found."], is_ajax, who)

    # Gate 1: future events are not allowed
    if event_date > date.today():
        return _return_errors(
            ["This event hasn't happened yet. Import is only allowed on or after the event date."],
            is_ajax, who, event_id
        )

    # Gate 2: only allow within last 90 days
    if event_date < cutoff:
        return _return_errors(
            ["This event is older than the allowed import window (90 days)."],
            is_ajax, who, event_id
        )

    if not file or file.filename == "":
        return _return_errors(["Please choose a CSV file."], is_ajax, who, event_id)

    if not _is_csv(file.filename):
        return _return_errors(["Only .csv files are accepted."], is_ajax, who, event_id)

    # Decode the CSV file (UTF-8) and parse with DictReader
    try:
        text = file.read().decode("utf-8-sig")
        reader = csv.DictReader(StringIO(text), skipinitialspace=True)
    except Exception as e:
        print("CSV read error:", e)
        return _return_errors(["Could not read the CSV file (encoding/format issue)."], is_ajax, who, event_id)

    # Accept either participation_id or username
    pid2user, user2pid = _get_event_pid_user_maps(event_id)

    # --- Header normalization: accept headers with trailing parentheses/notes, e.g. "start_time (HH:MM:SS, 24h)"
    raw_fields = reader.fieldnames or []
    clean_norm_map = {}
    for h in raw_fields:
        key = (h or "").strip().lower()
        key = re.sub(r"\s*\(.*\)\s*$", "", key)  # strip trailing " ( ... )"
        clean_norm_map[key] = h  # map normalized key -> original header

    has_pid = "participation_id" in clean_norm_map
    has_user = "username" in clean_norm_map

    if not has_pid and not has_user:
        return _return_errors(
            ["CSV must include 'participation_id' or 'username' column."],
            is_ajax, who, event_id
        )

    id_key = clean_norm_map.get("participation_id") if has_pid else None
    user_key = clean_norm_map.get("username") if has_user else None
    # If only username is present, resolve by username; if both exist, use ID and cross-check username.
    use_username = (not has_pid) and has_user

    st_key = clean_norm_map.get("start_time")
    et_key = clean_norm_map.get("end_time")
    if not st_key or not et_key:
        return _return_errors(
            ["CSV must include 'start_time' and 'end_time' columns (accepts H:MM(:SS) or HH:MM(:SS))."],
            is_ajax, who, event_id
        )

    # Normalize full-width colon to half-width
    colon_fix = {ord('：'): ':'}

    # Collect valid rows and errors
    errors = []  # structured errors
    valid_rows: list[tuple[int, str, str]] = []
    seen = set()  # within-file duplicates
    line_no = 1   # header = 1 for user-friendly counting

    for row in reader:
        line_no += 1

        # Original values from CSV
        raw_pid  = (row.get(id_key) or "").strip() if id_key else ""
        raw_user = (row.get(user_key) or "").strip() if user_key else ""

        # Normalize colons in time fields (e.g., full-width → half-width)
        st_raw = (row.get(st_key) or "").strip().translate(colon_fix)
        et_raw = (row.get(et_key) or "").strip().translate(colon_fix)

        if not raw_pid and not raw_user and not st_raw and not et_raw:
            # Empty line; skip quietly
            continue

        # Resolve participation_id
        if use_username:
            if not raw_user:
                errors.append(f"Row {line_no}: username is empty.")
                continue
            participation_id = user2pid.get(raw_user.lower())
            if not participation_id:
                errors.append(f"Row {line_no}: username '{raw_user}' is not in this event.")
                continue
        else:
            # We have participation_id (and possibly username too)
            if not raw_pid.isdigit():
                errors.append(f"Row {line_no}: participation_id '{raw_pid}' is not a number.")
                continue
            participation_id = int(raw_pid)

        # Verify the participation_id belongs to this event
        if participation_id not in pid2user:
            errors.append(
                f"Row {line_no}: participation_id {participation_id} does not belong to event {event_id}."
            )
            continue

        # If a username is also provided, cross-check (case-insensitive)
        if user_key and raw_user:
            expected_uname = pid2user[participation_id] or ""
            if raw_user.strip().lower() != expected_uname.strip().lower():
                errors.append(
                    f"Row {line_no}: participation_id {participation_id} belongs to '{expected_uname}', "
                    f"but CSV provided '{raw_user}'."
                )
                continue

        # Required times present
        if not st_raw:
            errors.append(f"Row {line_no}: start_time is empty.")
            continue
        if not et_raw:
            errors.append(f"Row {line_no}: end_time is empty.")
            continue

        # ---- time format (collect all row errors; do not short-circuit after first failure)
        row_errs = []

        ok_s, st_hms = _normalize_time(st_raw)
        if not ok_s:
            row_errs.append(
                f"Row {line_no}: start_time '{st_raw}' is not accepted. "
                f"Use 24-hour HH:MM[:SS] (zero-padded), e.g. 07:05:00."
            )

        ok_e, et_hms = _normalize_time(et_raw)
        if not ok_e:
            row_errs.append(
                f"Row {line_no}: end_time '{et_raw}' is not accepted. "
                f"Use 24-hour HH:MM[:SS] (zero-padded), e.g. 07:05:00."
            )

        # Only compare when both times are valid
        if ok_s and ok_e:
            try:
                # Build date object for comparison
                if isinstance(event_date, datetime):
                    ev_date = event_date.date()
                elif isinstance(event_date, date):
                    ev_date = event_date
                else:
                    ev_date = datetime.strptime(str(event_date), "%Y-%m-%d").date()

                start_dt_obj = datetime.combine(ev_date, datetime.strptime(st_hms, "%H:%M:%S").time())
                end_dt_obj   = datetime.combine(ev_date, datetime.strptime(et_hms, "%H:%M:%S").time())

                if end_dt_obj <= start_dt_obj:
                    row_errs.append(
                        f"Row {line_no}: end_time '{et_hms}' must be after start_time '{st_hms}'."
                    )
            except Exception:
                row_errs.append(f"Row {line_no}: unable to compare start/end times.")

        # If any time errors exist, record and skip this row
        if row_errs:
            errors.extend(row_errs)
            continue

        # Times are valid and normalized: build strings for DB
        event_date_str = event_date.strftime("%Y-%m-%d") if hasattr(event_date, "strftime") else str(event_date)
        start_dt = f"{event_date_str} {st_hms}"
        end_dt   = f"{event_date_str} {et_hms}"

        # within-file duplicate
        if participation_id in seen:
            errors.append(f"Row {line_no}: duplicate participation_id {participation_id}.")
            continue
        seen.add(participation_id)

        valid_rows.append((participation_id, start_dt, end_dt))

    # Persist meta for error report header regardless
    session['last_upload_prepared_by'] = who
    session['last_upload_event_id'] = event_id
    session['last_results_recorded_at'] = datetime.now().strftime("%d/%m/%Y %H:%M")  # "DD/MM/YYYY HH:MM"

    if errors:
        return _return_errors(errors, is_ajax, who, event_id)

    # No errors but also no data rows
    if not valid_rows:
        return _return_errors(["The CSV contains no data rows."], is_ajax, who, event_id)

    # ---- Validate-only short-circuit (no DB writes)
    if validate_only:
        event_title = _get_event_title(event_id) or f"#{event_id}"
        if is_ajax:
            return jsonify({"ok": True, "rows": len(valid_rows), "event_title": event_title}), 200

        flash(f"Validation passed for {len(valid_rows)} row(s) for event '{event_title}'. No data was saved (validate-only).",
              "success")
        return redirect(url_for('upload_results'))

    # From here on, we know there are zero errors -> safe to write to DB
    try:
        with db.get_cursor() as cursor:
            # Optional full replace for this event
            if replace_all:
                cursor.execute("DELETE FROM race_results WHERE event_id = %s", (event_id,))

            # Upsert results with rank reset to 0 (finish_time is computed column)
            for participation_id, start_dt, end_dt in valid_rows:
                cursor.execute("""
                    INSERT INTO race_results (event_id, participation_id, start_time, end_time, race_rank, source)
                    VALUES (%s, %s, %s, %s, 0, 'manual_upload')
                    ON DUPLICATE KEY UPDATE
                        start_time = VALUES(start_time),
                        end_time   = VALUES(end_time),
                        race_rank  = 0,
                        source     = 'manual_upload',
                        updated_at = CURRENT_TIMESTAMP
                """, (event_id, participation_id, start_dt, end_dt))

            # Recompute ranks by finish_time ASC (NULL handling depends on DB; consider adding 'finish_time IS NULL' if needed)
            cursor.execute("""
                SELECT participation_id
                FROM race_results
                WHERE event_id = %s
                ORDER BY finish_time ASC, participation_id ASC
            """, (event_id,))
            rank_list = cursor.fetchall()

            rank = 1
            for r in rank_list:
                pid = r["participation_id"]
                cursor.execute("""
                    UPDATE race_results
                    SET race_rank = %s
                    WHERE event_id = %s AND participation_id = %s
                """, (rank, event_id, pid))
                cursor.execute("""
                    UPDATE event_participants
                    SET event_rank = %s
                    WHERE participation_id = %s
                """, (rank, pid))
                rank += 1

            cursor.connection.commit()

        # Success message
        ok = len(valid_rows)
        event_title = _get_event_title(event_id) or f"#{event_id}"
        flash(f"Imported {ok} result row(s) for event '{event_title}' by {who}. Ranks recalculated.", "success")
        return redirect(url_for('upload_results'))

    except Exception as e:
        import traceback
        print("upload_results failed:", e)
        print(traceback.format_exc())
        return _return_errors(["Server error while processing CSV. Please try again."], is_ajax, who, event_id)


@app.route("/volunteer/results/template/<int:event_id>.csv", methods=["GET"])
@role_required("admin", "volunteer")
def download_results_template(event_id: int):
    """
    Download a CSV template for a given event, pre-filled with participation_id & username,
    but blank start_time/end_time, so volunteers only fill times.
    NOTE: Headers intentionally include '(HH:MM:SS, 24h)' to show time system to users.
          Backend will accept them thanks to header normalization.
    """
    with db.get_cursor() as cursor:
        cursor.execute("""
            SELECT event_id, event_title
            FROM events
            WHERE event_id = %s
        """, (event_id,))
        event = cursor.fetchone()
        if not event:
            flash("Event not found.", "error")
            return redirect(url_for('upload_results'))

        cursor.execute("""
            SELECT ep.participation_id, u.username
            FROM event_participants ep
            JOIN users u ON u.user_id = ep.user_id
            WHERE ep.event_id = %s
            ORDER BY ep.participation_id ASC
        """, (event_id,))
        rows = cursor.fetchall()

    # Build CSV in-memory
    output = StringIO()
    writer = csv.writer(output)
    # Keep '(HH:MM:SS, 24h)' for user clarity. Backend strips parentheses when parsing.
    writer.writerow(["participation_id", "username",
                     "start_time (HH:MM:SS, 24h)",
                     "end_time (HH:MM:SS, 24h)"])
    for r in rows:
        writer.writerow([r["participation_id"], r["username"], "", ""])

    # Return as downloadable file
    safe_title = re.sub(r"[^A-Za-z0-9_-]+", "_", event["event_title"])
    resp = make_response(output.getvalue())
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    resp.headers["Content-Disposition"] = (
        f"attachment; filename=event_{event['event_id']}_{safe_title}_results_records.csv"
    )
    return resp


@app.route("/volunteer/results/export/<int:event_id>.csv", methods=["GET"])
@role_required("admin", "volunteer")
def export_results(event_id: int):
    """
    Export computed results for this event (username, finish_time, race_rank) as CSV.
    Useful for verification or sharing with organizers.
    """
    with db.get_cursor() as cursor:
        cursor.execute("""
            SELECT e.event_id, e.event_title, e.event_location, e.event_date, e.event_time
            FROM events e
            WHERE e.event_id = %s
        """, (event_id,))
        event = cursor.fetchone()
        if not event:
            flash("Event not found.", "error")
            return redirect(url_for('upload_results'))

        cursor.execute("""
            SELECT ep.participation_id, u.username, rr.start_time, rr.end_time, rr.finish_time, rr.race_rank
            FROM race_results rr
            JOIN event_participants ep ON ep.participation_id = rr.participation_id
            JOIN users u ON u.user_id = ep.user_id
            WHERE rr.event_id = %s
            ORDER BY rr.race_rank ASC, rr.finish_time ASC, ep.participation_id ASC
        """, (event_id,))
        rows = cursor.fetchall()

    output = StringIO()
    writer = csv.writer(output)

    # Fixed header text: keep " (24h)" visible to users
    writer.writerow(["event_id", "event_title", "event_location", "event_date", "scheduled_start (24h)"])
    writer.writerow([
        event["event_id"],
        event["event_title"],
        event["event_location"],
        event["event_date"].strftime("%d/%m/%Y") if hasattr(event["event_date"], "strftime") else str(event["event_date"]),
        str(event["event_time"])
    ])
    writer.writerow(["participation_id", "username", "start_time", "end_time", "finish_time", "race_rank"])

    for r in rows:
        writer.writerow([
            r["participation_id"],
            r["username"],
            r["start_time"].strftime("%H:%M:%S") if r["start_time"] else "",
            r["end_time"].strftime("%H:%M:%S") if r["end_time"] else "",
            str(r["finish_time"]) if r["finish_time"] is not None else "",  # 'HH:MM:SS'
            r["race_rank"]
        ])

    csv_data = output.getvalue()
    resp = make_response(csv_data)
    safe_title = re.sub(r"[^A-Za-z0-9_-]+", "_", event["event_title"])
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    resp.headers["Content-Disposition"] = (
        f"attachment; filename=event_{event['event_id']}_{safe_title}_results_export.csv"
    )
    return resp


@app.route("/volunteer/results/export/<int:event_id>.pdf", methods=["GET"])
@role_required("admin", "volunteer")
def export_results_pdf(event_id: int):
    """
    Export current results as a styled PDF (with grey header).
    No change to your DB or CSV export; this is an additional option.
    """
    # 1) Fetch event metadata
    with db.get_cursor() as cursor:
        cursor.execute("""
            SELECT e.event_id, e.event_title, e.event_location, e.event_date, e.event_time
            FROM events e
            WHERE e.event_id = %s
        """, (event_id,))
        event = cursor.fetchone()
        if not event:
            flash("Event not found.", "error")
            return redirect(url_for("upload_results"))

        # 2) Fetch results
        cursor.execute("""
            SELECT ep.participation_id, u.username, rr.start_time, rr.end_time, rr.finish_time, rr.race_rank
            FROM race_results rr
            JOIN event_participants ep ON ep.participation_id = rr.participation_id
            JOIN users u ON u.user_id = ep.user_id
            WHERE rr.event_id = %s
            ORDER BY rr.race_rank ASC, rr.finish_time ASC, ep.participation_id ASC
        """, (event_id,))
        rows = cursor.fetchall()

    # 3) Build PDF
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        rightMargin=12*mm, leftMargin=12*mm,
        topMargin=15*mm, bottomMargin=15*mm
    )
    styles = getSampleStyleSheet()
    story = []

    # Title
    story.append(Paragraph(f"Race Results — {event['event_title']}", styles["Title"]))
    story.append(Spacer(1, 6))

    # Event metadata table
    with db.get_cursor() as cursor:
        cursor.execute("""
            SELECT MAX(updated_at) AS last_updated
            FROM race_results
            WHERE event_id = %s
        """, (event_id,))
        _lu = cursor.fetchone()
    last_updated = _lu["last_updated"] if _lu else None
    last_updated_str = last_updated.strftime("%d/%m/%Y %H:%M") if last_updated else "-"

    # Export time (now)
    exported_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    ev_date = event["event_date"]
    ev_date_str = ev_date.strftime("%d/%m/%Y") if hasattr(ev_date, "strftime") else str(ev_date)

    meta_data = [
        ["Event ID:", str(event["event_id"]), "Location:", event["event_location"]],
        ["Date:", ev_date_str, "Start (scheduled):", f"{str(event['event_time'])} (24h)"],
        ["Results updated:", f"{last_updated_str} (24h)", "Exported at:", f"{exported_str} (24h NZT)"],
    ]
    meta_tbl = Table(meta_data, colWidths=[32*mm, 65*mm, 44*mm, 55*mm])
    meta_tbl.setStyle(TableStyle([
        ("FONTNAME", (0,0), (-1,-1), "Helvetica"),
        ("FONTSIZE", (0,0), (-1,-1), 10),
        ("TEXTCOLOR", (0,0), (-1,-1), colors.black),
        ("BACKGROUND", (0,0), (-1,0), colors.whitesmoke),
        ("GRID", (0,0), (-1,-1), 0.25, colors.lightgrey),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("ALIGN", (0,0), (-1,-1), "LEFT"),
        ("LEFTPADDING", (0,0), (-1,-1), 10),
        ("RIGHTPADDING", (0,0), (-1,-1), 10),
        ("TOPPADDING", (0,0), (-1,-1), 6),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 10))

    # Results table (grey header)
    header = ["participation_id", "username", "start_time", "end_time", "finish_time", "race_rank"]
    data = [header]
    for r in rows:
        data.append([
            r["participation_id"],
            r["username"],
            r["start_time"].strftime("%H:%M:%S") if r["start_time"] else "",
            r["end_time"].strftime("%H:%M:%S") if r["end_time"] else "",
            str(r["finish_time"]) if r["finish_time"] is not None else "",
            r["race_rank"]
        ])

    col_widths = [30*mm, 40*mm, 25*mm, 25*mm, 25*mm, 20*mm]
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        # header style
        ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
        ("TEXTCOLOR", (0,0), (-1,0), colors.black),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("ALIGN", (0,0), (-1,0), "CENTER"),
        ("VALIGN", (0,0), (-1,0), "MIDDLE"),
        ("FONTSIZE", (0,0), (-1,0), 10),
        ("BOTTOMPADDING", (0,0), (-1,0), 6),

        # body
        ("FONTNAME", (0,1), (-1,-1), "Helvetica"),
        ("FONTSIZE", (0,1), (-1,-1), 10),
        ("ALIGN", (0,1), (0,-1), "CENTER"),  # participation_id
        ("ALIGN", (2,1), (-1,-1), "CENTER"), # time/rank columns
        ("VALIGN", (0,1), (-1,-1), "MIDDLE"),
        ("GRID", (0,0), (-1,-1), 0.25, colors.lightgrey),

        ("LEFTPADDING", (0,0), (-1,-1), 6),
        ("RIGHTPADDING", (0,0), (-1,-1), 6),
        ("TOPPADDING", (0,1), (-1,-1), 4),
        ("BOTTOMPADDING", (0,1), (-1,-1), 4),
    ]))
    story.append(tbl)

    doc.build(story)
    buf.seek(0)

    safe_title = re.sub(r"[^A-Za-z0-9_-]+", "_", event["event_title"])
    file_name = f"event_{event['event_id']}_{safe_title}_results.pdf"
    return send_file(buf, as_attachment=True, download_name=file_name, mimetype="application/pdf")


@app.route("/volunteer/results/last-errors.csv", methods=["GET"])
@role_required("admin", "volunteer")
def download_last_errors():
    """Download the last upload error report as a CSV attachment."""
    errs = session.get("last_upload_errors", [])
    out = StringIO()
    w = csv.writer(out)
    w.writerow(["message"])
    for msg in errs:
        w.writerow([msg])
    resp = make_response(out.getvalue())
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    resp.headers["Content-Disposition"] = "attachment; filename=upload_error_report.csv"
    return resp


@app.route("/volunteer/results/last-errors.pdf", methods=["GET"])
@role_required("admin", "volunteer")
def download_last_errors_pdf():
    """Download the last upload error report as a PDF attachment."""
    errs = session.get("last_upload_errors", [])
    prepared_by = session.get("last_upload_prepared_by", "Unknown")
    event_id = session.get("last_upload_event_id", "-")
    recorded_at = session.get("last_results_recorded_at", "-")

    if not errs:
        flash("No error report found in this session.", "warning")
        return redirect(url_for("upload_results"))

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        rightMargin=12*mm, leftMargin=12*mm,
        topMargin=15*mm, bottomMargin=15*mm
    )
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("Upload Error Report", styles["Title"]))
    story.append(Spacer(1, 6))

    meta = [
        ["Event ID:", str(event_id), "Prepared by:", prepared_by],
        ["Recorded at:", f"{recorded_at} (24h)", "Total errors:", str(len(errs))]
    ]
    meta_tbl = Table(meta, colWidths=[30*mm, 65*mm, 30*mm, 65*mm])
    meta_tbl.setStyle(TableStyle([
        ("FONTNAME", (0,0), (-1,-1), "Helvetica"),
        ("FONTSIZE", (0,0), (-1,-1), 10),
        ("GRID", (0,0), (-1,-1), 0.25, colors.lightgrey),
        ("BACKGROUND", (0,0), (-1,0), colors.whitesmoke),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("LEFTPADDING", (0,0), (-1,-1), 6),
        ("RIGHTPADDING", (0,0), (-1,-1), 6),
        ("TOPPADDING", (0,0), (-1,-1), 4),
        ("BOTTOMPADDING", (0,0), (-1,-1), 4),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 10))

    data = [["#", "message"]]
    for i, msg in enumerate(errs, start=1):
        data.append([i, msg])

    tbl = Table(data, colWidths=[12*mm, 160*mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("ALIGN", (0,0), (0,-1), "CENTER"),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("GRID", (0,0), (-1,-1), 0.25, colors.lightgrey),
        ("FONTSIZE", (0,0), (-1,-1), 10),
        ("LEFTPADDING", (0,0), (-1,-1), 6),
        ("RIGHTPADDING", (0,0), (-1,-1), 6),
        ("TOPPADDING", (0,1), (-1,-1), 4),
        ("BOTTOMPADDING", (0,1), (-1,-1), 4),
    ]))
    story.append(tbl)

    doc.build(story)
    buf.seek(0)

    return send_file(buf, as_attachment=True,
                     download_name="upload_error_report.pdf",
                     mimetype="application/pdf")
