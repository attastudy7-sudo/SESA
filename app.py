from flask import Flask, render_template, request, redirect, url_for, session, flash, g, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from functools import wraps

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Needed for session management
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
db = SQLAlchemy(app)

class Accounts(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fname = db.Column(db.Text, nullable=False)
    lname = db.Column(db.Text, nullable=False)
    email = db.Column(db.String(80), unique=True, nullable=False)
    username = db.Column(db.Text, unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    birthdate = db.Column(db.Date, nullable=False)
    gender = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    test_results = db.relationship('TestResult', backref='user', lazy=True)

class TestResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=False)
    test_type = db.Column(db.String(100), nullable=False)
    score = db.Column(db.Float, nullable=False)
    max_score = db.Column(db.Float, nullable=False)
    taken_at = db.Column(db.DateTime, default=datetime.utcnow)
    details = db.Column(db.Text)  # JSON or text for extra info

    def __repr__(self) -> str:
        return f"TestResult(id={self.id}, user_id={self.user_id}, test_type={self.test_type})"

with app.app_context():
    db.create_all()

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

@app.before_request
def load_logged_in_user():
    user_id = session.get("user_id")
    g.user = Accounts.query.get(user_id) if user_id else None

@app.route("/")
def index():
    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        user = Accounts.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session["user_id"] = user.id
            user.last_login = datetime.utcnow()
            db.session.commit()
            return redirect(url_for("home", fname=user.fname, lname=user.lname))
        else:
            flash("Invalid username or password.")
    return render_template("login.html")

@app.route("/signup", methods=["POST", "GET"])
def signup():
    if request.method == "POST":
        birthdate_str = request.form.get('birthdate')
        birthdate = datetime.strptime(birthdate_str, '%Y-%m-%d').date()
        fname = request.form.get('fname')
        lname = request.form.get('lname')
        email = request.form.get('email')
        username = request.form.get('username')
        gender = request.form.get('gender')
        password = request.form.get('password')
        # Check if email or username already exists
        if Accounts.query.filter_by(email=email).first():
            return "Email already registered. Please use a different email."
        if Accounts.query.filter_by(username=username).first():
            return "Username already taken. Please use a different username."
        hashed_password = generate_password_hash(password)
        new_account = Accounts(fname=fname,
                              lname=lname, email=email, username=username,
                              birthdate=birthdate, gender=gender, password=hashed_password)
        try:
            db.session.add(new_account)
            db.session.commit()
            return redirect(url_for('home', fname=fname, lname=lname))
        except Exception as e:
            return f"Error {e}"
    return render_template("signup.html")

@app.route("/home")
@login_required
def home():
    fname = g.user.fname if g.user else None
    lname = g.user.lname if g.user else None
    total_users = Accounts.query.count()
    # Test statistics for the logged-in user
    test_results = g.user.test_results if g.user else []
    total_tests = len(test_results)
    avg_score = round(sum([tr.score for tr in test_results]) / total_tests, 2) if total_tests else 0
    most_recent = max(test_results, key=lambda tr: tr.taken_at) if total_tests else None
    best_score = max([tr.score for tr in test_results], default=None)
    worst_score = min([tr.score for tr in test_results], default=None)
    return render_template(
        "home.html",
        fname=fname,
        lname=lname,
        # last_login=g.user.last_login,
        created_at=g.user.created_at,
        total_users=total_users,
        total_tests=total_tests,
        avg_score=avg_score,
        most_recent=most_recent,
        best_score=best_score,
        worst_score=worst_score
    )

@app.route("/submit_test", methods=["POST"])
@login_required
def submit_test():
    test_type = request.form.get('test_type')
    score = float(request.form.get('score'))
    max_score = float(request.form.get('max_score'))
    details = request.form.get('details')
    new_result = TestResult(
        user_id=g.user.id,
        test_type=test_type,
        score=score,
        max_score=max_score,
        details=details
    )
    db.session.add(new_result)
    db.session.commit()
    flash('Test result saved!')
    return redirect(url_for('home'))

@app.route("/done")
def done():
    return render_template("done.html")

@app.route("/accounts")
# @login_required
def accounts():
    all_accounts = Accounts.query.all()
    return render_template("accounts.html", accounts=all_accounts)

@app.route("/edit/<int:account_id>", methods=["GET", "POST"])
@login_required
def edit_account(account_id):
    account = Accounts.query.get_or_404(account_id)
    if request.method == "POST":
        account.fname = request.form.get('fname')
        account.lname = request.form.get('lname')
        account.email = request.form.get('email')
        account.username = request.form.get('username')
        account.birthdate = datetime.strptime(request.form.get('birthdate'), '%Y-%m-%d').date()
        account.gender = request.form.get('gender')
        password = request.form.get('password')
        if password:
            account.password = generate_password_hash(password)
        db.session.commit()
        return redirect(url_for('accounts'))
    return render_template('edit_account.html', account=account)

@app.route("/delete/<int:account_id>", methods=["POST"])
@login_required
def delete_account(account_id):
    account = Accounts.query.get_or_404(account_id)
    db.session.delete(account)
    db.session.commit()
    return redirect(url_for('accounts'))

@app.route('/admin', endpoint='admin_dashboard')
# @login_required
def admin_dashboard():
    # Only allow admin users (for demo, user with id=1)
    if g.user.id != 1:
        return 'Access denied', 403
    results = TestResult.query.order_by(TestResult.taken_at.desc()).all()
    return render_template('admin_dashboard.html', results=results)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)

