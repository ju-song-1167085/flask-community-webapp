from eventbridge import app, db
from flask import render_template, session, redirect, url_for, request, flash
from eventbridge.user import role_required  # role check decorator
from eventbridge.util import format_nz_date, format_nz_time
from datetime import timedelta


@app.route('/participant/home', methods=['GET'])
@role_required('admin', 'volunteer', 'participant')  # every role can access the home
def participant_home():
    """
    Participant homepage (dashboard).
    - Top: Event Search (type/location/date); submits to the same route via GET
    - Upcoming Events: shows DB results (scheduled & date >= today), filtered by the search form
    - My Registrations: shows current participant's registrations
    UI texts remain in English.
    """
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    
    type_filter = (request.args.get('type') or '').strip()
    location_filter = (request.args.get('location') or '').strip()
    date_filter = (request.args.get('date') or '').strip()  
    show_all_past = request.args.get('show_all_past') == 'true'  # Show More function

    try:
        with db.get_cursor() as c:
            # 1) dropdown options (future scheduled only)
            c.execute("""
                SELECT DISTINCT event_type
                FROM events
                WHERE status = 'scheduled' AND event_date >= CURDATE()
                ORDER BY event_type
            """)
            event_types = [row['event_type'] for row in c.fetchall()]

            c.execute("""
                SELECT DISTINCT event_location
                FROM events
                WHERE status = 'scheduled' AND event_date >= CURDATE()
                ORDER BY event_location
            """)
            locations = [row['event_location'] for row in c.fetchall()]

            # 2) upcoming events query with optional filters
            sql = """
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
            """
            params = []

            if type_filter:
                sql += " AND e.event_type = %s"
                params.append(type_filter)

            if location_filter:
                sql += " AND e.event_location = %s"
                params.append(location_filter)

            if date_filter:
                # exact match on date
                sql += " AND e.event_date = %s"
                params.append(date_filter)

            sql += " ORDER BY e.event_date ASC, e.event_time ASC LIMIT 3"

            c.execute(sql, params)
            upcoming_events = c.fetchall()

            # 3) My Upcoming Events - only display the participants information who logged in
            c.execute("""
                SELECT
                    e.event_id,
                    e.event_title,
                    e.event_date,
                    e.event_time,
                    e.event_location,
                    e.event_type,
                    ep.status as reg_status
                FROM event_participants ep
                JOIN events e ON e.event_id = ep.event_id
                WHERE ep.user_id = %s
                  AND ep.status != 'cancelled'
                  AND e.event_date >= CURDATE()
                ORDER BY e.event_date ASC, e.event_time ASC
                LIMIT 20
            """, (user_id,))
            my_regs = c.fetchall()

            # 4) My Event History - display past events (Show More function + checking result)
            past_limit = "" if show_all_past else "LIMIT 3"
            c.execute(f"""
                SELECT
                    e.event_id,
                    e.event_title,
                    e.event_date,
                    e.event_time,
                    e.event_location,
                    e.event_type,
                    ep.status as reg_status,
                    ep.participation_id,
                    CASE WHEN rr.race_result_id IS NOT NULL THEN 1 ELSE 0 END as has_results
                FROM event_participants ep
                JOIN events e ON e.event_id = ep.event_id
                LEFT JOIN race_results rr ON rr.participation_id = ep.participation_id
                WHERE ep.user_id = %s
                  AND ep.status != 'cancelled'
                  AND e.event_date < CURDATE()
                ORDER BY e.event_date DESC, e.event_time DESC
                {past_limit}
            """, (user_id,))
            past_events = c.fetchall()

            # check the total number of past events
            c.execute("""
                SELECT COUNT(*) as total_count
                FROM event_participants ep
                JOIN events e ON e.event_id = ep.event_id
                WHERE ep.user_id = %s
                  AND ep.status != 'cancelled'
                  AND e.event_date < CURDATE()
            """, (user_id,))
            past_events_total = c.fetchone()['total_count']

        return render_template(
            'participant_home.html',
            event_types=event_types,
            locations=locations,
            upcoming_events=upcoming_events,
            my_regs=my_regs,
            past_events=past_events,
            past_events_total=past_events_total,
            current_filters={
                'type': type_filter,
                'location': location_filter,
                'date': date_filter
            }
        )

    except Exception as e:
        # keep the page renderable even on errors
        flash('Unable to load dashboard data. Please refresh the page to try again.', 'error')
        return render_template(
            'participant_home.html',
            event_types=[],
            locations=[],
            upcoming_events=[],
            my_regs=[],
            past_events=[],
            past_events_total=0,
            current_filters={
                'type': type_filter,
                'location': location_filter,
                'date': date_filter
            }
        )


@app.route('/participant/results', endpoint='participant_results')
@role_required('admin', 'volunteer', 'participant') 
def participant_results():
    """
    My Results page for the logged-in participant.
    - Only events the current participant registered for
    - Uses event_participations <-> race_results via participation_id
    - Sorted by newest event first
    - Optional event_id filter for specific event results
    """
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    event_id_filter = request.args.get('event_id')  # Optional filter

    with db.get_cursor() as c:
        sql = """
            SELECT
                e.event_id,
                e.event_title      AS event_name,
                e.event_location   AS location,
                e.event_date       AS date,
                rr.start_time,
                rr.end_time,
                rr.finish_time     AS total_time,
                COALESCE(rr.race_rank, ep.event_rank) AS overall_rank,
                CASE WHEN rr.race_result_id IS NULL THEN 'Pending' ELSE 'Available' END AS status
            FROM event_participants ep
            JOIN events e
              ON e.event_id = ep.event_id
            LEFT JOIN race_results rr
              ON rr.participation_id = ep.participation_id
            WHERE ep.user_id = %s
            And e.event_date < CURDATE()
        """
        params = [user_id]
        
        if event_id_filter:
            sql += " AND e.event_id = %s"
            params.append(event_id_filter)
            
        sql += " ORDER BY e.event_date DESC, e.event_id DESC"
        
        c.execute(sql, params)
        rows = c.fetchall()

    results = []
    for row in rows:
        results.append({
            "event_id":    row["event_id"],
            "event_name":  row["event_name"],
            "location":    row["location"],
            "date":        row["date"],
            "start_time":  row.get("start_time"),
            "end_time":    row.get("end_time"),
            "total_time":  row.get("total_time"),
            "overall_rank":row.get("overall_rank"),
            "status":      row.get("status"),
            # Results will be released in 3 days
            "expected_results_date": (row["date"] + timedelta(days=3)).strftime('%d/%m/%Y') if row["date"] else None
        })

    return render_template("participant_results.html", 
                         results=results, 
                         event_filter=event_id_filter)