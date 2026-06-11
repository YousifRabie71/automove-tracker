import sqlite3


connection = sqlite3.connect("project.db")
db = connection.cursor()

db.execute(
    """
    CREATE TABLE IF NOT EXISTS profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL UNIQUE,
        full_name TEXT,
        company_name TEXT,
        email TEXT,
        phone TEXT,
        city TEXT,
        country TEXT,
        photo TEXT,
        monthly_goal REAL DEFAULT 3000,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """
)

users = db.execute("SELECT id, username FROM users").fetchall()

for user in users:
    user_id = user[0]
    username = user[1]

    existing_profile = db.execute(
        "SELECT id FROM profiles WHERE user_id = ?",
        (user_id,)
    ).fetchone()

    if existing_profile is None:
        db.execute(
            """
            INSERT INTO profiles
            (user_id, full_name, monthly_goal)
            VALUES (?, ?, ?)
            """,
            (user_id, username, 3000)
        )

connection.commit()
connection.close()

print("Profiles table created successfully.")