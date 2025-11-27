from eventbridge import app 
from eventbridge import db
from eventbridge.util import format_nz_date, format_nz_time, get_upload_dirs
from eventbridge.user import ( 
    role_required,
    allowed_file, 
    PROFILE_ALLOWED_EXTENSIONS,
    AVAILABLE_LOCATIONS,
    flask_bcrypt
)
from flask import render_template, request, session, redirect, url_for, flash
import re
import os
from werkzeug.utils import secure_filename

# =========================
# small helper for paths
# =========================

def _fetch_profile_row(user_id: int):
    with db.get_cursor() as cursor:
        cursor.execute(""" 
            SELECT username, email, first_name, last_name, location, role,
                   user_image, created_at, updated_at, status, biography
              FROM users
             WHERE user_id = %s
        """, (user_id,))
        return cursor.fetchone()


# =============================================================================
# PROFILE MANAGEMENT ROUTES
# =============================================================================

@app.route('/profile')
@role_required('admin', 'volunteer', 'participant')
def profile():
    """User Profile view page endpoint.
    """
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login'))

    profile_row = _fetch_profile_row(user_id)
    if not profile_row:
        flash('Profile not found. Please contact support.', 'error')
        return redirect(url_for('logout'))

    # MOD START: Calculate is_admin and pass to template to avoid frontend-backend inconsistency
    is_admin = (profile_row.get('role') == 'admin')
    return render_template(
        'profile.html',
        profile=profile_row,
        available_locations=AVAILABLE_LOCATIONS,
        is_admin=is_admin
    )
    # MOD END


@app.route('/profile/edit', methods=['GET', 'POST'])
@role_required('admin', 'volunteer', 'participant')  
def edit_profile():
    """
    Simple handler for:
      - action=update_info   : update profile fields
      - action=update_avatar : upload/remove avatar
    """
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login'))

    # GET: Form is on /profile, same-page operation, redirect back
    if request.method == 'GET':
        return redirect(url_for('profile'))

    action = (request.form.get('action') or '').strip()

    # -----------------------------------------------------------
    # 1) Update profile details                                      
    # -----------------------------------------------------------
    if action == 'update_info':
        # MOD START: Read current row and calculate is_admin (backend as single source of truth)
        current = _fetch_profile_row(user_id)
        if not current:
            flash('Profile not found.', 'error')
            return redirect(url_for('profile'))
        is_admin = (current.get('role') == 'admin')
        # MOD END

        # Read form data (non-admins won't submit email/role as frontend disables them)
        first_name = (request.form.get('first_name') or '').strip()
        last_name  = (request.form.get('last_name')  or '').strip()
        username   = (request.form.get('username')   or '').strip()
        location   = (request.form.get('location')   or '').strip()
        biography  = (request.form.get('bio')        or '').strip()
        

        # MOD START: Only read/validate email and role when form actually submits them and current user is admin
        email_submitted = ('email' in request.form)
        role_submitted  = ('role'  in request.form)
        username_submitted = ('username'  in request.form)
        email = (request.form.get('email') or '').strip() if (is_admin and email_submitted) else current['email']
        role  = (request.form.get('role')  or '').strip() if (is_admin and role_submitted)  else current['role']
        username = (request.form.get('username')  or '').strip() if (is_admin and username_submitted)  else current['username']
        # MOD END

        # ---------- Validation ----------
        first_name_error = last_name_error = username_error = email_error = location_error = None

        # MOD START: Relax name validation, only check for non-empty + length to avoid false positives
        if not first_name:
            first_name_error = 'First name is required.'
        elif len(first_name) > 50:
            first_name_error = 'First name cannot exceed 50 characters.'

        if not last_name:
            last_name_error = 'Last name is required.'
        elif len(last_name) > 50:
            last_name_error = 'Last name cannot exceed 50 characters.'
        # MOD END

        # Username uniqueness
        if is_admin and username_submitted:
            if not username:
                username_error = 'Username is required.'
            elif len(username) > 50 or not re.match(r'^[A-Za-z0-9_]+$', username):
                username_error = 'Username can only contain letters, numbers, and underscores.'
            else:
                with db.get_cursor() as cursor:
                    cursor.execute('''
                        SELECT user_id FROM users 
                        WHERE username = %s AND user_id != %s
                    ''', (username, user_id))
                    if cursor.fetchone():
                        username_error = 'This username is already taken. Please choose another one.'

        # Location validation
        if not location:
            location_error = 'Please select your location.'
        elif location not in AVAILABLE_LOCATIONS:
            location_error = 'Please select a valid location from the list.'

        # MOD START: Only validate email and check uniqueness (excluding self) if admin and email was actually submitted
        if is_admin and email_submitted:
            if not email:
                email_error = 'Email address is required.'
            elif len(email) > 100 or not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
                email_error = 'Please enter a valid email address (e.g., user@example.com).'
            else:
                with db.get_cursor() as cursor:
                    cursor.execute('SELECT user_id FROM users WHERE email=%s AND user_id<>%s', (email, user_id))
                    if cursor.fetchone():
                        email_error = 'An account already exists with this email address.'
        # MOD END

        # Return with errors if any (and pass available_locations to prevent dropdown disappearing)
        if any([first_name_error, last_name_error, username_error, email_error, location_error]):
            profile_row = _fetch_profile_row(user_id)
            return render_template(
                'profile.html',
                profile=profile_row,
                available_locations=AVAILABLE_LOCATIONS,  # MOD: Ensure dropdown exists
                is_admin=is_admin,                         # MOD: Synchronize template logic
                form=request.form,
                first_name_error=first_name_error,
                last_name_error=last_name_error,
                username_error=username_error,
                email_error=email_error,
                location_error=location_error,
            )

        # ---------- Only update changed fields ----------
        # MOD START: Dynamically build UPDATE statement to avoid column/parameter mismatch
        sets, params = [], []

        def add(col, val):
            sets.append(f"{col}=%s")
            params.append(val)

        if first_name != (current.get('first_name') or ''):
            add('first_name', first_name)
        if last_name  != (current.get('last_name')  or ''):
            add('last_name', last_name)
        if username   != (current.get('username')   or ''):
            add('username', username)
        if location   != (current.get('location')   or ''):
            add('location', location)
        if biography  != (current.get('biography')  or ''):
            add('biography', biography)

        # Only consider updating email/role if admin and form submitted them
        if is_admin and email_submitted and email != current.get('email'):
            add('email', email)
        if is_admin and role_submitted and role in ('participant','volunteer','admin') and role != current.get('role'):
            add('role', role)

        if not sets:
            flash('No changes detected.', 'info')
            return redirect(url_for('profile'))

        sets.append("updated_at=CURRENT_TIMESTAMP")
        sql = f"UPDATE users SET {', '.join(sets)} WHERE user_id=%s"
        params.append(user_id)
        # MOD END

        try:
            with db.get_cursor() as c:
                c.execute(sql, params)
                c.connection.commit()

            # MOD START: Sync session username/role if changed
            session['username'] = username
            if is_admin and role_submitted:
                session['role'] = role
            # MOD END

            flash('Profile updated successfully!', 'success')
        except Exception as e:
            print('update_info failed:', e)
            flash('An error occurred while updating your profile. Please try again.', 'error')

        return redirect(url_for('profile'))

    
    # Upload/remove headshots (fixed file name, relative path, retain file extension)
    elif action == 'update_avatar':
        remove_image = request.form.get('remove_image')  # optional: '1' means remove

        # First get the current DB path
        with db.get_cursor() as c:
            c.execute("SELECT user_image FROM users WHERE user_id=%s", (user_id,))
            row = c.fetchone()
            current_rel = row['user_image'] if row else None

        # Prepare the directory (static/<UPLOAD_FOLDER>)
        abs_dir, rel_dir = get_upload_dirs()
        os.makedirs(abs_dir, exist_ok=True)

        # Remove avatar process
        if remove_image and current_rel:
            abs_old = os.path.join(app.root_path, 'static', current_rel)
            if os.path.exists(abs_old):
                try:
                    os.remove(abs_old)
                except Exception:
                    pass
            with db.get_cursor() as c:
                c.execute(
                    "UPDATE users SET user_image=NULL, updated_at=CURRENT_TIMESTAMP WHERE user_id=%s",
                    (user_id,)
                )
                c.connection.commit()
            flash('Profile image removed.', 'success')
            return redirect(url_for('profile'))

        # Upload avatar process
        file = request.files.get('profile_picture')
        if not file or file.filename == '':
            flash('Please choose an image file.', 'error')
            return redirect(url_for('profile'))

        if not allowed_file(file.filename, PROFILE_ALLOWED_EXTENSIONS):
            flash('Invalid file type. Please upload PNG, JPG, or JPEG files only.', 'error')
            return redirect(url_for('profile'))

        # Final file extension is determined by uploaded file extension (jpeg → jpg)
        ext = os.path.splitext(file.filename)[1].lower()   # '.jpg' / '.jpeg' / '.png'
        if ext == '.jpeg':
            ext = '.jpg'
        if ext not in ('.jpg', '.png'):
            flash('Only JPG or PNG is allowed.', 'error')
            return redirect(url_for('profile'))

        # Clear previous .jpg/.png files to avoid residual files
        for old_ext in ('.jpg', '.png'):
            old_path = os.path.join(abs_dir, f"users_{user_id}{old_ext}")
            if os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except Exception:
                    pass

        # Save new file: users_<id>.<ext>
        target_name = f"users_{user_id}{ext}"             # CHANGED
        target_abs  = os.path.join(abs_dir, target_name)
        try:
            file.save(target_abs)
            rel_path = f"{rel_dir}/{target_name}"         # Relative path for DB (relative to /static)

            with db.get_cursor() as c:
                c.execute("""
                    UPDATE users
                       SET user_image=%s,
                           updated_at=CURRENT_TIMESTAMP
                     WHERE user_id=%s
                """, (rel_path, user_id))
                c.connection.commit()

            flash('Profile image updated.', 'success')
        except Exception as e:
            print('update_avatar failed:', e)
            flash('Failed to upload profile picture. Please try again.', 'error')

        return redirect(url_for('profile'))

    # -----------------------------------------------------------
    # 3) Update preferences (not yet stored)                                   
    # -----------------------------------------------------------
    elif action == 'update_prefs':
        flash('Preferences saved (not persisted yet — no DB columns).', 'info')
        return redirect(url_for('profile'))

    # Unknown action
    flash('Unsupported action.', 'error')
    return redirect(url_for('profile'))

@app.route('/change_pw', methods=['GET', 'POST'])
@role_required('admin', 'volunteer', 'participant')
def changePassword():
    """Change password endpoint."""
    if request.method == 'POST':
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Get current password hash from database
        with db.get_cursor() as cursor:
            cursor.execute('SELECT password_hash FROM users WHERE user_id = %s;', (session['user_id'],))
            user = cursor.fetchone()
        
        # Error message list
        errors = []
        
        # Validate current password
        if not current_password:
            errors.append('Current password is required.')
        elif not flask_bcrypt.check_password_hash(user['password_hash'], current_password):
            errors.append('Current password is incorrect.')
        
        # Validate new password with enhanced security requirements
        if not new_password:
            errors.append('New password is required.')
        elif len(new_password) < 8:  # ✅ Fixed: new_password instead of password
            errors.append('Password must be at least 8 characters long.')
        elif not re.search(r'[A-Za-z]', new_password):  # ✅ Fixed: new_password
            errors.append('Password must contain at least one letter.')
        elif not re.search(r'[0-9]', new_password):  # ✅ Fixed: new_password
            errors.append('Password must contain at least one number.')
        elif not re.search(r'[!@#$%^&*(),.?":{}|<>]', new_password):  # ✅ Fixed: new_password
            errors.append('Password must contain at least one special character.')
        elif current_password and flask_bcrypt.check_password_hash(user['password_hash'], new_password):
            errors.append('New password must be different from current password.')
        
        # Validate password confirmation
        if not confirm_password:
            errors.append('Please confirm your new password.')
        elif new_password != confirm_password:
            errors.append('New passwords do not match.')
        
        # If there are errors, redirect back to profile with error messages
        if errors:
            for error in errors:
                flash(error, 'error')
            return redirect(url_for('profile') + '?tab=security')
        
        # All validation passed - update password in database
        try:
            new_password_hash = flask_bcrypt.generate_password_hash(new_password)
            with db.get_cursor() as cursor:
                cursor.execute('''
                    UPDATE users 
                       SET password_hash = %s, updated_at = CURRENT_TIMESTAMP
                     WHERE user_id = %s;
                ''', (new_password_hash, session['user_id']))
                # Explicitly commit the transaction
                cursor.connection.commit()
            
            flash('Password changed successfully!', 'success')
            return redirect(url_for('profile'))
            
        except Exception as e:
            # Log the error for debugging (in production, use proper logging)
            print(f'Database error while changing password for user {session["user_id"]}: {e}')
            flash('An error occurred while changing your password. Please try again.', 'error')
            return redirect(url_for('profile') + '?tab=security')
    
    # GET request - redirect to profile with security tab active
    return redirect(url_for('profile') + '?tab=security')

# =============================================================================
# RACE RESULTS ROUTES
# =============================================================================

@app.route('/profile/results')
@role_required('admin', 'volunteer', 'participant')  # All roles can access
def my_results():
    """View my race results from participated events - Available to all roles"""
    with db.get_cursor() as cursor:
        # Get my participated events with results and total participants for ranking context
        cursor.execute('''
            SELECT 
                e.event_title,
                e.event_date,
                e.event_type,
                e.event_location,
                rr.start_time,
                rr.end_time,
                rr.finish_time,
                rr.race_rank,
                (SELECT COUNT(*) 
                   FROM race_results rr2 
                   JOIN event_participants ep2 ON rr2.participation_id = ep2.participation_id 
                  WHERE ep2.event_id = e.event_id) as total_participants
              FROM event_participants ep
              JOIN events e ON ep.event_id = e.event_id
         LEFT JOIN race_results rr ON ep.participation_id = rr.participation_id
             WHERE ep.user_id = %s
          ORDER BY e.event_date DESC;
        ''', (session['user_id'],))
        
        my_results = cursor.fetchall()
    
    return render_template('my_results.html', my_results=my_results)