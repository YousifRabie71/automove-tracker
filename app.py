import os

from cs50 import SQL
from flask import Flask, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from helpers import login_required

app = Flask(__name__)

app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "uploads")
Session(app)

db = SQL("sqlite:///project.db")

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)


@app.after_request
def after_request(response):
    """Prevent browser from caching pages."""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


def allowed_file(filename):
    """Check if uploaded file extension is allowed."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def get_user_profile(user_id):
    """Return current user's profile, and create one if missing."""
    profile = db.execute(
        "SELECT * FROM profiles WHERE user_id = ?",
        user_id
    )

    if len(profile) == 0:
        username_row = db.execute(
            "SELECT username FROM users WHERE id = ?",
            user_id
        )

        default_name = "User"

        if len(username_row) == 1:
            default_name = username_row[0]["username"]

        db.execute(
            """
            INSERT INTO profiles
            (user_id, full_name, monthly_goal)
            VALUES (?, ?, ?)
            """,
            user_id,
            default_name,
            3000
        )

        profile = db.execute(
            "SELECT * FROM profiles WHERE user_id = ?",
            user_id
        )

    return profile[0]


@app.context_processor
def inject_profile():
    """Make profile available inside all templates."""
    if session.get("user_id") is None:
        return {}

    profile = get_user_profile(session["user_id"])
    return {"current_profile": profile}


def get_expenses_page_data(user_id):
    """Get jobs and expenses for the expenses page."""
    jobs = db.execute(
        """
        SELECT id, customer_name, pickup_city, delivery_city, vehicle
        FROM jobs
        WHERE user_id = ?
        ORDER BY job_date DESC, id DESC
        """,
        user_id
    )

    expenses = db.execute(
        """
        SELECT expenses.*, jobs.customer_name, jobs.pickup_city, jobs.delivery_city, jobs.vehicle
        FROM expenses
        JOIN jobs ON expenses.job_id = jobs.id
        WHERE expenses.user_id = ?
        ORDER BY expenses.expense_date DESC, expenses.id DESC
        """,
        user_id
    )

    total_expenses = db.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE user_id = ?",
        user_id
    )[0]["total"]

    return jobs, expenses, total_expenses


@app.route("/")
@login_required
def index():
    """Show dashboard."""
    user_id = session["user_id"]
    profile = get_user_profile(user_id)

    total_jobs = db.execute(
        "SELECT COUNT(*) AS count FROM jobs WHERE user_id = ?",
        user_id
    )[0]["count"]

    pending_jobs = db.execute(
        "SELECT COUNT(*) AS count FROM jobs WHERE user_id = ? AND status = ?",
        user_id,
        "pending"
    )[0]["count"]

    in_progress_jobs = db.execute(
        "SELECT COUNT(*) AS count FROM jobs WHERE user_id = ? AND status = ?",
        user_id,
        "in progress"
    )[0]["count"]

    completed_jobs = db.execute(
        "SELECT COUNT(*) AS count FROM jobs WHERE user_id = ? AND status = ?",
        user_id,
        "completed"
    )[0]["count"]

    total_income = db.execute(
        "SELECT COALESCE(SUM(price), 0) AS total FROM jobs WHERE user_id = ?",
        user_id
    )[0]["total"]

    total_expenses = db.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE user_id = ?",
        user_id
    )[0]["total"]

    profit = total_income - total_expenses

    average_job_price = 0

    if total_jobs > 0:
        average_job_price = total_income / total_jobs

    monthly_income = db.execute(
        """
        SELECT COALESCE(SUM(price), 0) AS total
        FROM jobs
        WHERE user_id = ?
        AND job_date >= date('now', 'start of month')
        AND job_date < date('now', 'start of month', '+1 month')
        """,
        user_id
    )[0]["total"]

    monthly_goal = profile["monthly_goal"] or 3000
    monthly_percent = 0

    if monthly_goal > 0:
        monthly_percent = min((monthly_income / monthly_goal) * 100, 100)

    recent_jobs = db.execute(
        """
        SELECT
            jobs.*,
            COALESCE(SUM(expenses.amount), 0) AS total_expenses
        FROM jobs
        LEFT JOIN expenses ON jobs.id = expenses.job_id
        WHERE jobs.user_id = ?
        GROUP BY jobs.id
        ORDER BY jobs.job_date DESC, jobs.id DESC
        LIMIT 5
        """,
        user_id
    )

    for job in recent_jobs:
        job["profit"] = job["price"] - job["total_expenses"]

    expense_categories = db.execute(
        """
        SELECT category, COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ?
        GROUP BY category
        ORDER BY total DESC
        LIMIT 5
        """,
        user_id
    )

    display_name = profile["full_name"] or session.get("username")

    return render_template(
        "index.html",
        username=display_name,
        total_jobs=total_jobs,
        pending_jobs=pending_jobs,
        in_progress_jobs=in_progress_jobs,
        completed_jobs=completed_jobs,
        total_income=total_income,
        total_expenses=total_expenses,
        profit=profit,
        average_job_price=average_job_price,
        monthly_income=monthly_income,
        monthly_goal=monthly_goal,
        monthly_percent=monthly_percent,
        recent_jobs=recent_jobs,
        expense_categories=expense_categories
    )


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """Show and update profile settings."""
    user_id = session["user_id"]
    profile = get_user_profile(user_id)

    if request.method == "POST":
        full_name = request.form.get("full_name")
        company_name = request.form.get("company_name")
        email = request.form.get("email")
        phone = request.form.get("phone")
        city = request.form.get("city")
        country = request.form.get("country")
        monthly_goal = request.form.get("monthly_goal")

        if not full_name:
            return render_template("profile.html", profile=profile, error="Full name is required.")

        if not monthly_goal:
            return render_template("profile.html", profile=profile, error="Monthly goal is required.")

        try:
            monthly_goal = float(monthly_goal)
        except ValueError:
            return render_template("profile.html", profile=profile, error="Monthly goal must be a number.")

        if monthly_goal < 0:
            return render_template("profile.html", profile=profile, error="Monthly goal cannot be negative.")

        photo_path = profile["photo"]

        photo = request.files.get("photo")

        if photo and photo.filename:
            if not allowed_file(photo.filename):
                return render_template(
                    "profile.html",
                    profile=profile,
                    error="Profile photo must be PNG, JPG, JPEG, GIF, or WEBP."
                )

            filename = secure_filename(photo.filename)
            extension = filename.rsplit(".", 1)[1].lower()
            new_filename = f"profile_{user_id}.{extension}"

            save_path = os.path.join(app.config["UPLOAD_FOLDER"], new_filename)
            photo.save(save_path)

            photo_path = f"uploads/{new_filename}"

        db.execute(
            """
            UPDATE profiles
            SET full_name = ?, company_name = ?, email = ?, phone = ?,
                city = ?, country = ?, monthly_goal = ?, photo = ?
            WHERE user_id = ?
            """,
            full_name,
            company_name,
            email,
            phone,
            city,
            country,
            monthly_goal,
            photo_path,
            user_id
        )

        return redirect("/profile")

    return render_template("profile.html", profile=profile)


@app.route("/jobs")
@login_required
def jobs():
    """Show all jobs with search and status filter."""
    user_id = session["user_id"]

    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "").strip()

    allowed_statuses = ["pending", "in progress", "completed"]

    query = """
        SELECT *
        FROM jobs
        WHERE user_id = ?
    """
    values = [user_id]

    if q:
        query += """
            AND (
                customer_name LIKE ?
                OR pickup_city LIKE ?
                OR delivery_city LIKE ?
                OR vehicle LIKE ?
            )
        """
        search_value = f"%{q}%"
        values.extend([search_value, search_value, search_value, search_value])

    if status_filter in allowed_statuses:
        query += " AND status = ?"
        values.append(status_filter)
    else:
        status_filter = ""

    query += " ORDER BY job_date DESC, id DESC"

    jobs = db.execute(query, *values)

    return render_template(
        "jobs.html",
        jobs=jobs,
        q=q,
        status_filter=status_filter
    )


@app.route("/add-job", methods=["GET", "POST"])
@login_required
def add_job():
    """Add a new transport job."""
    user_id = session["user_id"]

    if request.method == "POST":
        customer_name = request.form.get("customer_name")
        pickup_city = request.form.get("pickup_city")
        delivery_city = request.form.get("delivery_city")
        vehicle = request.form.get("vehicle")
        price = request.form.get("price")
        status = request.form.get("status")
        job_date = request.form.get("job_date")
        notes = request.form.get("notes")

        if not customer_name:
            return render_template("add_job.html", error="Customer name is required.")

        if not pickup_city:
            return render_template("add_job.html", error="Pickup city is required.")

        if not delivery_city:
            return render_template("add_job.html", error="Delivery city is required.")

        if not vehicle:
            return render_template("add_job.html", error="Vehicle is required.")

        if not price:
            return render_template("add_job.html", error="Price is required.")

        try:
            price = float(price)
        except ValueError:
            return render_template("add_job.html", error="Price must be a number.")

        if price < 0:
            return render_template("add_job.html", error="Price cannot be negative.")

        if not status:
            status = "pending"

        if not job_date:
            return render_template("add_job.html", error="Job date is required.")

        db.execute(
            """
            INSERT INTO jobs
            (user_id, customer_name, pickup_city, delivery_city, vehicle, price, status, job_date, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            user_id,
            customer_name,
            pickup_city,
            delivery_city,
            vehicle,
            price,
            status,
            job_date,
            notes
        )

        return redirect("/jobs")

    return render_template("add_job.html")


@app.route("/edit-job/<int:job_id>", methods=["GET", "POST"])
@login_required
def edit_job(job_id):
    """Edit an existing transport job."""
    job = db.execute(
        "SELECT * FROM jobs WHERE id = ? AND user_id = ?",
        job_id,
        session["user_id"]
    )

    if len(job) != 1:
        return redirect("/jobs")

    job = job[0]

    if request.method == "POST":
        customer_name = request.form.get("customer_name")
        pickup_city = request.form.get("pickup_city")
        delivery_city = request.form.get("delivery_city")
        vehicle = request.form.get("vehicle")
        price = request.form.get("price")
        status = request.form.get("status")
        job_date = request.form.get("job_date")
        notes = request.form.get("notes")

        if not customer_name:
            return render_template("edit_job.html", job=job, error="Customer name is required.")

        if not pickup_city:
            return render_template("edit_job.html", job=job, error="Pickup city is required.")

        if not delivery_city:
            return render_template("edit_job.html", job=job, error="Delivery city is required.")

        if not vehicle:
            return render_template("edit_job.html", job=job, error="Vehicle is required.")

        if not price:
            return render_template("edit_job.html", job=job, error="Price is required.")

        try:
            price = float(price)
        except ValueError:
            return render_template("edit_job.html", job=job, error="Price must be a number.")

        if price < 0:
            return render_template("edit_job.html", job=job, error="Price cannot be negative.")

        if not status:
            status = "pending"

        if not job_date:
            return render_template("edit_job.html", job=job, error="Job date is required.")

        db.execute(
            """
            UPDATE jobs
            SET customer_name = ?, pickup_city = ?, delivery_city = ?, vehicle = ?,
                price = ?, status = ?, job_date = ?, notes = ?
            WHERE id = ? AND user_id = ?
            """,
            customer_name,
            pickup_city,
            delivery_city,
            vehicle,
            price,
            status,
            job_date,
            notes,
            job_id,
            session["user_id"]
        )

        return redirect("/jobs")

    return render_template("edit_job.html", job=job)


@app.route("/delete-job/<int:job_id>", methods=["POST"])
@login_required
def delete_job(job_id):
    """Delete a job and its related expenses."""
    db.execute(
        "DELETE FROM expenses WHERE job_id = ? AND user_id = ?",
        job_id,
        session["user_id"]
    )

    db.execute(
        "DELETE FROM jobs WHERE id = ? AND user_id = ?",
        job_id,
        session["user_id"]
    )

    return redirect("/jobs")


@app.route("/expenses", methods=["GET", "POST"])
@login_required
def expenses():
    """Show and add expenses."""
    user_id = session["user_id"]
    jobs, expenses, total_expenses = get_expenses_page_data(user_id)

    if request.method == "POST":
        job_id = request.form.get("job_id")
        category = request.form.get("category")
        amount = request.form.get("amount")
        expense_date = request.form.get("expense_date")
        description = request.form.get("description")

        if not job_id:
            return render_template(
                "expenses.html",
                jobs=jobs,
                expenses=expenses,
                total_expenses=total_expenses,
                error="Please choose a job."
            )

        job_check = db.execute(
            "SELECT id FROM jobs WHERE id = ? AND user_id = ?",
            job_id,
            user_id
        )

        if len(job_check) != 1:
            return render_template(
                "expenses.html",
                jobs=jobs,
                expenses=expenses,
                total_expenses=total_expenses,
                error="Invalid job selected."
            )

        if not category:
            return render_template(
                "expenses.html",
                jobs=jobs,
                expenses=expenses,
                total_expenses=total_expenses,
                error="Category is required."
            )

        if not amount:
            return render_template(
                "expenses.html",
                jobs=jobs,
                expenses=expenses,
                total_expenses=total_expenses,
                error="Amount is required."
            )

        try:
            amount = float(amount)
        except ValueError:
            return render_template(
                "expenses.html",
                jobs=jobs,
                expenses=expenses,
                total_expenses=total_expenses,
                error="Amount must be a number."
            )

        if amount < 0:
            return render_template(
                "expenses.html",
                jobs=jobs,
                expenses=expenses,
                total_expenses=total_expenses,
                error="Amount cannot be negative."
            )

        if not expense_date:
            return render_template(
                "expenses.html",
                jobs=jobs,
                expenses=expenses,
                total_expenses=total_expenses,
                error="Expense date is required."
            )

        db.execute(
            """
            INSERT INTO expenses
            (user_id, job_id, category, amount, description, expense_date)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            user_id,
            job_id,
            category,
            amount,
            description,
            expense_date
        )

        return redirect("/expenses")

    return render_template(
        "expenses.html",
        jobs=jobs,
        expenses=expenses,
        total_expenses=total_expenses
    )


@app.route("/delete-expense/<int:expense_id>", methods=["POST"])
@login_required
def delete_expense(expense_id):
    """Delete an expense."""
    db.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        expense_id,
        session["user_id"]
    )

    return redirect("/expenses")


@app.route("/invoices")
@login_required
def invoices():
    """Show invoice list with search and status filter."""
    user_id = session["user_id"]

    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "").strip()

    allowed_statuses = ["pending", "in progress", "completed"]

    query = """
        SELECT
            jobs.*,
            COALESCE(SUM(expenses.amount), 0) AS total_expenses
        FROM jobs
        LEFT JOIN expenses ON jobs.id = expenses.job_id
        WHERE jobs.user_id = ?
    """
    values = [user_id]

    if q:
        query += """
            AND (
                jobs.customer_name LIKE ?
                OR jobs.pickup_city LIKE ?
                OR jobs.delivery_city LIKE ?
                OR jobs.vehicle LIKE ?
            )
        """
        search_value = f"%{q}%"
        values.extend([search_value, search_value, search_value, search_value])

    if status_filter in allowed_statuses:
        query += " AND jobs.status = ?"
        values.append(status_filter)
    else:
        status_filter = ""

    query += """
        GROUP BY jobs.id
        ORDER BY jobs.job_date DESC, jobs.id DESC
    """

    invoice_jobs = db.execute(query, *values)

    return render_template(
        "invoices.html",
        jobs=invoice_jobs,
        q=q,
        status_filter=status_filter
    )


@app.route("/invoice/<int:job_id>")
@login_required
def invoice(job_id):
    """Show printable invoice for one job."""
    job = db.execute(
        """
        SELECT *
        FROM jobs
        WHERE id = ? AND user_id = ?
        """,
        job_id,
        session["user_id"]
    )

    if len(job) != 1:
        return redirect("/invoices")

    job = job[0]

    expenses = db.execute(
        """
        SELECT *
        FROM expenses
        WHERE job_id = ? AND user_id = ?
        ORDER BY expense_date ASC, id ASC
        """,
        job_id,
        session["user_id"]
    )

    total_expenses = db.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE job_id = ? AND user_id = ?
        """,
        job_id,
        session["user_id"]
    )[0]["total"]

    profit = job["price"] - total_expenses

    invoice_number = f"AM-{job['id']:05d}"

    return render_template(
        "invoice.html",
        job=job,
        expenses=expenses,
        total_expenses=total_expenses,
        profit=profit,
        invoice_number=invoice_number
    )


@app.route("/reports")
@login_required
def reports():
    """Show reports page."""
    user_id = session["user_id"]

    total_jobs = db.execute(
        "SELECT COUNT(*) AS count FROM jobs WHERE user_id = ?",
        user_id
    )[0]["count"]

    pending_jobs = db.execute(
        "SELECT COUNT(*) AS count FROM jobs WHERE user_id = ? AND status = ?",
        user_id,
        "pending"
    )[0]["count"]

    in_progress_jobs = db.execute(
        "SELECT COUNT(*) AS count FROM jobs WHERE user_id = ? AND status = ?",
        user_id,
        "in progress"
    )[0]["count"]

    completed_jobs = db.execute(
        "SELECT COUNT(*) AS count FROM jobs WHERE user_id = ? AND status = ?",
        user_id,
        "completed"
    )[0]["count"]

    total_income = db.execute(
        "SELECT COALESCE(SUM(price), 0) AS total FROM jobs WHERE user_id = ?",
        user_id
    )[0]["total"]

    total_expenses = db.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE user_id = ?",
        user_id
    )[0]["total"]

    profit = total_income - total_expenses

    expense_categories = db.execute(
        """
        SELECT category, COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ?
        GROUP BY category
        ORDER BY total DESC
        """,
        user_id
    )

    recent_jobs = db.execute(
        """
        SELECT
            jobs.*,
            COALESCE(SUM(expenses.amount), 0) AS total_expenses
        FROM jobs
        LEFT JOIN expenses ON jobs.id = expenses.job_id
        WHERE jobs.user_id = ?
        GROUP BY jobs.id
        ORDER BY jobs.job_date DESC, jobs.id DESC
        LIMIT 5
        """,
        user_id
    )

    for job in recent_jobs:
        job["profit"] = job["price"] - job["total_expenses"]

    return render_template(
        "reports.html",
        total_jobs=total_jobs,
        pending_jobs=pending_jobs,
        in_progress_jobs=in_progress_jobs,
        completed_jobs=completed_jobs,
        total_income=total_income,
        total_expenses=total_expenses,
        profit=profit,
        expense_categories=expense_categories,
        recent_jobs=recent_jobs
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user."""
    session.clear()

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        confirmation = request.form.get("confirmation")

        if not username:
            return render_template("register.html", error="Username is required.")

        if not password:
            return render_template("register.html", error="Password is required.")

        if password != confirmation:
            return render_template("register.html", error="Passwords do not match.")

        rows = db.execute("SELECT * FROM users WHERE username = ?", username)

        if len(rows) > 0:
            return render_template("register.html", error="Username already exists.")

        password_hash = generate_password_hash(password)

        user_id = db.execute(
            "INSERT INTO users (username, hash) VALUES (?, ?)",
            username,
            password_hash
        )

        db.execute(
            """
            INSERT INTO profiles
            (user_id, full_name, monthly_goal)
            VALUES (?, ?, ?)
            """,
            user_id,
            username,
            3000
        )

        session["user_id"] = user_id
        session["username"] = username

        return redirect("/")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in."""
    session.clear()

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if not username:
            return render_template("login.html", error="Username is required.")

        if not password:
            return render_template("login.html", error="Password is required.")

        rows = db.execute("SELECT * FROM users WHERE username = ?", username)

        if len(rows) != 1 or not check_password_hash(rows[0]["hash"], password):
            return render_template("login.html", error="Invalid username or password.")

        session["user_id"] = rows[0]["id"]
        session["username"] = rows[0]["username"]

        return redirect("/")

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out."""
    session.clear()
    return redirect("/login")


if __name__ == "__main__":
    app.run(debug=True)