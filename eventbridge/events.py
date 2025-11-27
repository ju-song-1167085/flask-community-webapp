from eventbridge import app
from eventbridge import db
from flask import redirect, render_template, session, url_for, request, flash
from eventbridge.user import role_required, redirect_to_dashboard, AVAILABLE_LOCATIONS, AVAILABLE_EVENT_TYPES, check_event_conflict
from eventbridge.util import format_nz_date, format_nz_time

@app.route('/events', methods=['GET'])
def events_list():
    """Display list of upcoming events with search functionality"""
    # Get search parameters
    type_filter = (request.args.get('type') or '').strip()
    location_filter = (request.args.get('location') or '').strip()
    date_filter = (request.args.get('date') or '').strip()
    time_filter = (request.args.get('time') or '').strip()  # Filter by time of day
    
    try:
        with db.get_cursor() as cursor:
            
            event_types = AVAILABLE_EVENT_TYPES  
            locations = AVAILABLE_LOCATIONS      
            
            
            # Show ALL future events regardless of capacity (matching original query)
            sql = '''
                SELECT 
                    event_id,
                    event_title,
                    event_description,
                    event_type,
                    event_location,
                    event_date,
                    event_time,
                    max_participants,
                    status,
                    event_photo_path
                FROM events
                WHERE status = 'scheduled'   
                AND event_date >= CURDATE()
            '''
            params = []
            
            # Apply filters
            if type_filter:
                sql += " AND event_type = %s"
                params.append(type_filter)
                
            if location_filter:
                sql += " AND event_location LIKE %s"
                params.append(f"%, {location_filter}")
                
            if date_filter:
                sql += " AND event_date = %s"
                params.append(date_filter)
                
            if time_filter:
                if time_filter == 'morning':
                    sql += " AND HOUR(event_time) >= 6 AND HOUR(event_time) < 12"
                elif time_filter == 'afternoon':
                    sql += " AND HOUR(event_time) >= 12 AND HOUR(event_time) < 18"
                elif time_filter == 'evening':
                    sql += " AND HOUR(event_time) >= 18 AND HOUR(event_time) < 22"
            
            sql += " ORDER BY event_date ASC, event_time ASC"
            
            cursor.execute(sql, params)
            events = cursor.fetchall()
            
            # Calculate registration data for each event
            for event in events:
                # Format using util functions
                event['nz_date'] = format_nz_date(event.get('event_date'))
                event['nz_time'] = format_nz_time(event.get('event_time'))

                # Get actual registration count
                cursor.execute('''
                    SELECT COUNT(*) as count 
                    FROM event_participants 
                    WHERE event_id = %s AND status IN ('registered','attended')
                ''', (event['event_id'],))
                result = cursor.fetchone()
                event['registered_count'] = result['count'] if result else 0

                # Check current user's registration status
                user_registered = False
                if 'user_id' in session:
                    cursor.execute('''
                        SELECT participation_id 
                        FROM event_participants 
                        WHERE event_id = %s AND user_id = %s AND status = 'registered'
                    ''', (event['event_id'], session['user_id']))
                    user_registered = cursor.fetchone() is not None
                
                event['user_registered'] = user_registered
            
            # Check if any filters were applied and show message if no results
            filters_applied = any([type_filter, location_filter, date_filter, time_filter])
            if filters_applied and not events:
                flash('No events found matching your search criteria. Try adjusting your filters.', 'info')

            return render_template('events_list.html', 
                                 events=events,
                                 event_types=event_types,
                                 locations=locations,
                                 current_filters={
                                     'type': type_filter,
                                     'location': location_filter,
                                     'date': date_filter,
                                     'time': time_filter
                                 })
            
    except Exception as e:
        print(f"DB connection failed: {e}")
        flash('Database error occurred. Please try again.', 'error')
        return render_template('events_list.html', 
                             events=[],
                             event_types=[],
                             locations=[],
                             current_filters={
                                 'type': type_filter,
                                 'location': location_filter,
                                 'date': date_filter,
                                 'time': time_filter
                             })


@app.route('/events/<int:event_id>')
def event_detail(event_id):
    """Event detail + volunteer roles for this event"""
    try:
        with db.get_cursor() as cursor:
            # 1) Get event basic information
            cursor.execute("""
                SELECT 
                    event_id, event_title, event_description, event_type,
                    event_location, event_date, event_time, max_participants,
                    status, event_photo_path
                FROM events
                WHERE event_id = %s
            """, (event_id,))
            event = cursor.fetchone()
            if not event:
                flash('Event not found.', 'error')
                return redirect(url_for('events_list'))
            
            # If someone opens a cancelled event by direct link, send them back
            if event.get('status') == 'cancelled':
                flash('This event has been cancelled.', 'warning')
                return redirect(url_for('events_list'))

            # 2) Format date for New Zealand format
            event['nz_date'] = format_nz_date(event.get('event_date'))
            event['nz_time'] = format_nz_time(event.get('event_time'))

            # 4) Get participant count
            cursor.execute("""
                SELECT COUNT(*) AS count
                FROM event_participants
                WHERE event_id = %s AND status IN ('registered','attended')
            """, (event_id,))
            result = cursor.fetchone()
            event['registered_count'] = result['count'] if result else 0

            # 5) Check current user registration status
            user_registered = False
            uid = session.get('user_id')
            if uid:
                cursor.execute("""
                    SELECT participation_id
                    FROM event_participants
                    WHERE event_id = %s AND user_id = %s AND status = 'registered'
                """, (event_id, uid))
                user_registered = cursor.fetchone() is not None
            event['user_registered'] = user_registered

            # 6) Get volunteer roles list and user application status
            current_user_id = uid or 0
            cursor.execute("""
                SELECT 
                    evr.event_role_id,
                    evr.role_name,
                    evr.role_description,
                    evr.required_count AS required_volunteers,
                    evr.current_count AS current_count,
                    ev.volunteer_assignment_id AS assignment_id,
                    CASE WHEN ev.volunteer_assignment_id IS NULL THEN 0 ELSE 1 END AS user_applied
                FROM event_volunteer_roles evr
                LEFT JOIN event_volunteers ev
                  ON evr.event_role_id = ev.event_role_id
                 AND ev.user_id = %s
                 AND ev.status = 'confirmed'
                WHERE evr.event_id = %s
                ORDER BY evr.role_name ASC
            """, (current_user_id, event_id))
            volunteer_roles = cursor.fetchall() or []

            # 7) Check user permissions
            user_role = session.get('role', '')
            can_volunteer = user_role in ['volunteer', 'admin']

            return render_template(
                'events_detail.html',
                event=event,
                volunteer_roles=volunteer_roles,
                can_volunteer=can_volunteer
            )

    except Exception as e:
        print("EVENT DETAIL ERROR:", repr(e))
        flash('Database error occurred. Please try again.', 'error')
        return redirect(url_for('events_list'))



@app.route('/events/<int:event_id>/register', methods=['POST'])
@role_required('admin', 'volunteer', 'participant')
def register_for_event(event_id):
    """Register user for an event - always redirects to participant dashboard after registration"""
    user_id = session.get('user_id')
    if not user_id:
        flash('Please log in first', 'error')
        return redirect(url_for('login'))    
    try:
        with db.get_cursor() as cursor:
            # Verify event exists and get current registration count
            cursor.execute('''
                SELECT event_title, max_participants, status, event_date,
                       (SELECT COUNT(*) FROM event_participants 
                        WHERE event_id = %s AND status IN ('registered','attended')) AS registered_count
                FROM events 
                WHERE event_id = %s AND status = 'scheduled'  AND event_date >= CURDATE()
            ''', (event_id, event_id))
            
            event = cursor.fetchone()
            
            if not event:
                flash('Event not found or event has passed.', 'warning')
                return redirect(url_for('events_list'))
            
                       
            # Check if event capacity is exceeded
            if event['registered_count'] >= event['max_participants']:
                flash('This event is already full.', 'error')
                return redirect(url_for('event_detail', event_id=event_id))
            
            # Prevent duplicate registration
            cursor.execute('''
                SELECT participation_id, status 
                FROM event_participants 
                WHERE event_id = %s AND user_id = %s
            ''', (event_id, user_id))

            existing_registration = cursor.fetchone()
            
            cursor.execute('''
                SELECT ev.volunteer_assignment_id, evr.role_name
                FROM event_volunteers ev
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                WHERE ev.user_id = %s AND ev.event_id = %s AND ev.status != 'cancelled'
            ''', (user_id, event_id))
            
            existing_volunteer = cursor.fetchone()
            
            if existing_volunteer:
                flash(f"You are already volunteering as '{existing_volunteer['role_name']}' for this event. Cannot register as participant.", 'warning')
                return redirect(url_for('event_detail', event_id=event_id))

            if existing_registration:
                if existing_registration['status'] == 'registered':
                    flash('You are already registered for this event.', 'error')
                    return redirect(url_for('event_detail', event_id=event_id))
                elif existing_registration['status'] == 'cancelled':
                    # Reactivate cancelled registration
                    cursor.execute('''
                        UPDATE event_participants 
                        SET status = 'registered', registration_date = NOW()
                        WHERE participation_id = %s
                    ''', (existing_registration['participation_id'],))
                    flash(f'Successfully registered for {event["event_title"]}!', 'success')
                    # after register, always redirect to the participant home
                    return redirect(url_for('participant_home'))
                else:
                    flash('You have an existing registration for this event.', 'warning')
                    return redirect(url_for('event_detail', event_id=event_id))
            
            # Checking conflict with other register in same date
            is_valid, error_msg = check_event_conflict(user_id, event_id, 'participant')
            if not is_valid:
                flash(error_msg, 'warning')
                return redirect(url_for('event_detail', event_id=event_id))
            
            # Register user for the event
            cursor.execute('''
                INSERT INTO event_participants (event_id, user_id, registration_date, status)
                VALUES (%s, %s, NOW(), 'registered')
            ''', (event_id, user_id))
            
            flash(f'Successfully registered for {event["event_title"]}!', 'success')
            
    except Exception as e:
        print(f"Registration failed: {e}")
        flash('Registration failed. Please try again.', 'error')
        return redirect(url_for('event_detail', event_id=event_id))
    
    
    return redirect(url_for('participant_home'))


@app.route("/events/<int:event_id>/volunteer/apply", methods=["POST"], endpoint="volunteer_apply")
@role_required('admin', 'volunteer')
def vol_apply(event_id):
    """Apply for a volunteer role from the event detail page (short endpoint)"""
    event_role_id = request.form.get('event_role_id')
    if not event_role_id:
        flash('Please select a role.', 'error')
        return redirect(url_for('event_detail', event_id=event_id))

    user_id = session['user_id']
    try:
        with db.get_cursor() as cursor:
            # Check role and event validity
            cursor.execute('''
                SELECT evr.event_role_id, evr.event_id, evr.role_name,
                       evr.required_count, evr.current_count,
                       e.event_title, e.event_date, e.status
                FROM event_volunteer_roles evr
                JOIN events e ON evr.event_id = e.event_id
                WHERE evr.event_role_id = %s
                  AND evr.event_id = %s
                  AND e.event_date >= CURDATE()
                  AND e.status = 'scheduled'
            ''', (event_role_id, event_id))
            
            role_info = cursor.fetchone()
            if not role_info:
                flash('Role not available for this event.', 'error')
                return redirect(url_for('event_detail', event_id=event_id))

            # Prevent multiple applications for the same event (one role per event)
            cursor.execute('''
                SELECT ev.volunteer_assignment_id, evr.role_name
                FROM event_volunteers ev
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                WHERE ev.user_id = %s AND ev.event_id = %s
            ''', (user_id, event_id))
            existing_application = cursor.fetchone()
            if existing_application:
                flash(f'You have already applied for "{existing_application["role_name"]}" in this event. You can only volunteer for one role per event.', 'warning')
                return redirect(url_for('event_detail', event_id=event_id))

            # Check if role is full
            if role_info['current_count'] >= role_info['required_count']:
                flash(f'{role_info["role_name"]} is already full.', 'error')
                return redirect(url_for('event_detail', event_id=event_id))
            
            # Checking conflict with other register in same date
            is_valid, error_msg = check_event_conflict(user_id, event_id, 'volunteer')
            if not is_valid:
                flash(error_msg, 'warning')
                return redirect(url_for('event_detail', event_id=event_id))

            # Submit application and increment count
            cursor.execute('''
                INSERT INTO event_volunteers
                    (user_id, event_id, event_role_id, status, application_date)
                VALUES (%s, %s, %s, 'confirmed', NOW())
            ''', (user_id, event_id, event_role_id))

            cursor.execute('''
                UPDATE event_volunteer_roles
                SET current_count = current_count + 1
                WHERE event_role_id = %s
            ''', (event_role_id,))

            flash(f'Successfully applied for {role_info["role_name"]} in {role_info["event_title"]}!', 'success')

    except Exception as e:
        print(f"Volunteer apply failed: {e}")
        flash('Error submitting application. Please try again.', 'error')

    return redirect(url_for('event_detail', event_id=event_id))


# Cancel volunteer application
@app.route("/events/<int:event_id>/volunteer/cancel/<int:assignment_id>", methods=["POST"], endpoint="volunteer_cancel")
@role_required('admin', 'volunteer')
def vol_cancel(event_id, assignment_id):
    """Cancel my volunteer application from the event detail page (short endpoint)"""
    user_id = session['user_id']
    try:
        with db.get_cursor() as cursor:
            # Verify the user owns this application
            cursor.execute('''
                SELECT ev.event_role_id, ev.event_id, e.event_title, evr.role_name
                FROM event_volunteers ev
                JOIN events e ON ev.event_id = e.event_id
                JOIN event_volunteer_roles evr ON ev.event_role_id = evr.event_role_id
                WHERE ev.volunteer_assignment_id = %s
                  AND ev.user_id = %s
                  AND ev.status ='confirmed'
            ''', (assignment_id, user_id))
            application = cursor.fetchone()
            if not application or application['event_id'] != event_id:
                flash('Cannot cancel this application.', 'error')
                return redirect(url_for('event_detail', event_id=event_id))

            # Delete application and decrease count (minimum 0)
            cursor.execute('DELETE FROM event_volunteers WHERE volunteer_assignment_id = %s AND user_id = %s',
                           (assignment_id, user_id))
            cursor.execute('''
                UPDATE event_volunteer_roles
                SET current_count = GREATEST(current_count - 1, 0)
                WHERE event_role_id = %s
            ''', (application['event_role_id'],))

            flash(f'Cancelled {application["role_name"]} application.', 'success')

    except Exception as e:
        print(f"Volunteer cancel failed: {e}")
        flash('Error cancelling application. Please try again.', 'error')

    return redirect(url_for('event_detail', event_id=event_id))



@app.route('/events/<int:event_id>/unregister', methods=['POST'])
@role_required('admin', 'volunteer', 'participant')
def unregister_from_event(event_id):
    """Cancel user registration for an event - always redirects to participant dashboard after cancellation"""
    user_id = session.get('user_id')
    
    try:
        with db.get_cursor() as cursor:
            # Verify user's registration status
            cursor.execute('''
                SELECT ep.participation_id, e.event_title
                FROM event_participants ep
                JOIN events e ON ep.event_id = e.event_id
                WHERE ep.event_id = %s AND ep.user_id = %s AND ep.status = 'registered'
            ''', (event_id, user_id))
            
            registration = cursor.fetchone()
            
            if not registration:
                flash('You are not registered for this event.', 'warning')
                return redirect(url_for('event_detail', event_id=event_id))
            
            # Cancel registration by updating status
            cursor.execute('''
                UPDATE event_participants 
                SET status = 'cancelled', updated_at = CURRENT_TIMESTAMP
                WHERE participation_id = %s
            ''', (registration['participation_id'],))
            
            flash(f'Registration cancelled for {registration["event_title"]}.', 'success')
            
    except Exception as e:
        print(f"Cancellation failed: {e}")
        flash('Cancellation failed. Please try again.', 'error')
        return redirect(url_for('event_detail', event_id=event_id))
    
    # after cancel the registration, redirect to the participant home
    return redirect(url_for('participant_home'))
    
@app.route('/events/<int:event_id>/results')
@role_required('admin', 'volunteer', 'participant')
def event_results(event_id):
    """Show all results for a specific event - only accessible to users who participated in that event"""
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    
    try:
        with db.get_cursor() as cursor:
            # First, check if the current user participated in this event
            cursor.execute('''
                SELECT participation_id 
                FROM event_participants 
                WHERE event_id = %s AND user_id = %s AND status != 'cancelled'
            ''', (event_id, user_id))
            
            user_participation = cursor.fetchone()
            
            # If user didn't participate, deny access (unless admin)
            if not user_participation and session.get('role') != 'admin':
                flash('You can only view results for events you participated in.', 'error')
                return redirect(url_for('events_list'))
            
            # Get event details
            cursor.execute('''
                SELECT 
                    event_id,
                    event_title,
                    event_description,
                    event_type,
                    event_location,
                    event_date,
                    event_time,
                    event_photo_path
                FROM events
                WHERE event_id = %s
            ''', (event_id,))
            
            event = cursor.fetchone()
            
            if not event:
                flash('Event not found.', 'error')
                return redirect(url_for('events_list'))
            
            # Format date and time using Python
            event['nz_date'] = format_nz_date(event.get('event_date'))
            event['nz_time'] = format_nz_time(event.get('event_time'))
            
            # Get all participants and their results for this event
            cursor.execute('''
                SELECT 
                    u.user_id,
                    u.username,
                    u.first_name,
                    u.last_name,
                    ep.status as participation_status,
                    rr.start_time,
                    rr.end_time,
                    rr.finish_time,
                    rr.race_rank
                FROM event_participants ep
                JOIN users u ON ep.user_id = u.user_id
                LEFT JOIN race_results rr ON rr.participation_id = ep.participation_id
                WHERE ep.event_id = %s AND ep.status != 'cancelled'
                ORDER BY 
                    CASE 
                        WHEN rr.race_rank IS NULL THEN 999999 
                        ELSE rr.race_rank 
                    END ASC,
                    rr.finish_time ASC,
                    u.first_name ASC
            ''', (event_id,))
            
            results = cursor.fetchall()
            
            # Mark current user's result for highlighting
            for result in results:
                result['is_current_user'] = (result['user_id'] == user_id)
            
            return render_template('event_results.html', 
                                 event=event, 
                                 results=results)
            
    except Exception as e:
        print(f"DB connection failed: {e}")
        flash('Database error occurred. Please try again.', 'error')
        return redirect(url_for('events_list'))