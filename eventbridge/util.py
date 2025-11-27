from eventbridge import app
import os
# Time and date formatting helpers
def format_nz_date(d):
    """datetime.date or datetime.datetime → 'Sat, 23 Aug 2025' format"""
    if not d:
        return 'Date TBA'
    return d.strftime('%a, %d %b %Y')


def format_nz_time(t):
    """
    time/timedelta from MySQL → '7:30 PM' 12hr format
    t is None, 'Time TBA'
    """
    if not t:
        return 'Time TBA'

    if hasattr(t, 'strftime'):
        return t.strftime('%I:%M %p').lstrip('0')

    # if timedelta
    total_seconds = int(t.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    h12 = 12 if hours % 12 == 0 else hours % 12
    ampm = 'AM' if hours < 12 else 'PM'
    return f'{h12}:{minutes:02d} {ampm}'

def get_upload_dirs():
    """
    Returns (abs_dir, rel_dir) where:
    - abs_dir: absolute path to save files (…/static/<UPLOAD_FOLDER>)
    - rel_dir: DB value (path relative to /static), e.g. 'uploads/profile_pics'
    """
    upload_subdir = app.config.get('UPLOAD_FOLDER', 'uploads')
    if upload_subdir.startswith('static/'):
        upload_subdir = upload_subdir.split('static/', 1)[1]
    abs_dir = os.path.join(app.root_path, 'static', upload_subdir)
    return abs_dir, upload_subdir