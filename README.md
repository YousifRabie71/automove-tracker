# Automove Tracker

#### Video Demo: <https://youtu.be/lKAbImjxOaA>

#### Description:

Automove Tracker is my final project for CS50x. It is a Flask web application built with Python, SQLite, HTML, CSS, and Bootstrap. The project is designed for a small vehicle movement or car transport business. Its main purpose is to keep jobs, expenses, invoices, and reports organized in one place instead of using separate notes or spreadsheets.

The idea came from a real business problem. Vehicle transport work can include many details, such as customer information, vehicle information, pickup and delivery details, job prices, expenses, and payment records. If these details are not stored clearly, it becomes difficult to know which jobs were completed, how much money was earned, and how much was spent. Automove Tracker solves this by saving the information in a database and presenting it through a simple web interface.

The application includes user registration and login. After logging in, the user can access the dashboard, manage jobs, record expenses, view invoices, and check reports. I used Flask sessions to protect the main pages, because business records should not be available to users who are not logged in.

The main file is `app.py`. It contains the Flask setup, route definitions, session configuration, database connection, and most backend logic. The routes include the dashboard, profile page, jobs page, add-job page, edit-job page, delete-job route, expenses page, invoices page, individual invoice page, reports page, register page, login page, and logout route. I kept the routes in one file because the project is still small enough to follow, while grouping them by feature keeps the structure readable.

The file `helpers.py` contains helper functions used by the application. I separated this logic from `app.py` to avoid repeated code and to keep the main application file cleaner. The file `schema.sql` defines the database tables used by the project. I included it so the database structure is visible and the project can be recreated from scratch. The file `init_db.py` initializes the database from the schema. I also wrote `add_profile_table.py` during development to update the database structure when profile features were added.

The file `requirements.txt` lists the Python packages needed to run the project. This allows another user to install the dependencies with one command. The file `make_icons.py` was used to help prepare icons for the interface. It is not part of the main backend logic, but it helped with the visual development of the application.

The `templates` folder contains the HTML files rendered by Flask. `layout.html` is the shared base layout. `index.html` is the dashboard. `register.html` and `login.html` handle account access. `profile.html` handles profile information. `jobs.html` lists jobs, while `add_job.html` and `edit_job.html` create and update job records. `expenses.html` manages expenses. `invoices.html` lists invoices, `invoice.html` shows one invoice, and `reports.html` displays report information.

The `static` folder contains frontend assets. The main file is `styles.css`, which controls the appearance of the pages. I kept styling in a separate CSS file because it makes the templates cleaner and makes design changes easier.

One important design choice was using SQLite. SQLite is simple, lightweight, and works well for a local Flask project without needing a separate database server. Another design choice was keeping the interface practical rather than complicated. Since the goal is tracking business records, the pages should be clear, fast to use, and easy to understand.

I also chose not to publish temporary files such as `venv`, `__pycache__`, `flask_session`, and `project.db`. The virtual environment can be recreated from `requirements.txt`, cached files are unnecessary, sessions are temporary, and the database can be rebuilt using `schema.sql` and `init_db.py`. This keeps the GitHub repository cleaner.

During development, I tested the main workflow by registering a user, adding jobs, editing records, recording expenses, and opening invoices. This helped me check that the database, routes, forms, and templates worked together as one complete application before publishing it.

In the future, I would like to add stronger search and filtering, better reports, export options for invoices, improved form validation, and more mobile-friendly design. This project helped me combine many CS50 topics, including Python, SQL, Flask, templates, sessions, forms, and web design, into one useful application.

## How to Run

Clone the repository:

```bash
git clone https://github.com/YousifRabie71/automove-tracker.git
```

Enter the folder:

```bash
cd automove-tracker
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Initialize the database:

```bash
python init_db.py
```

Run the application:

```bash
flask run
```

Then open the local Flask URL in the browser.

## Author

Youssef Rabie Elkhouly
