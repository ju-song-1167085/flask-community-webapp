
# This script runs automatically when our `eventbridge` module is first loaded,
# and handles all the setup for our Flask app.
from flask import Flask

app = Flask(__name__)


app.secret_key = 'Te1am5g0ld&'

# Set up database connection.
from eventbridge import connect
from eventbridge import db
db.init_db(app, connect.dbuser, connect.dbpass, connect.dbhost, connect.dbname,
           connect.dbport)


from eventbridge import user      # 🔄 Contains: auth, utilities, basic routes
from eventbridge import profile   # 🆕 Contains: profile management, password change
from eventbridge import participant
from eventbridge import volunteer
from eventbridge import admin
from eventbridge import events
from eventbridge import util
