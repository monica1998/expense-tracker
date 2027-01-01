import csv
import io
import sqlite3
from datetime import date
from flask import Flask, g, redirect, render_template, request, url_for

app = Flask(__name__)
app.config["DATABASE"] = "expenses.db"
CATEGORIES = ["Food", "Travel", "Books", "Fees", "Fun", "Other"]


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("""CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, amount REAL NOT NULL,
            category TEXT NOT NULL, spent_on TEXT NOT NULL)""")
    return g.db


@app.teardown_appcontext
def close_db(_):
    if "db" in g:
        g.pop("db").close()


def read_form():
    title = request.form.get("title", "").strip()
    category = request.form.get("category")
    try:
        amount = float(request.form.get("amount", ""))
        spent_on = date.fromisoformat(request.form.get("spent_on", "")).isoformat()
    except ValueError:
        return None
    if not title or not 0 < amount < 1e9 or category not in CATEGORIES:
        return None
    return title, amount, category, spent_on


@app.route("/", methods=["GET", "POST"])
def index():
    error = None
    if request.method == "POST":
        values = read_form()
        if values:
            with db() as con:
                con.execute("INSERT INTO expenses (title, amount, category, spent_on) VALUES (?,?,?,?)", values)
            return redirect(url_for("index", month=values[3][:7]))
        error = "Enter a name, an amount above zero and a date."
    month = request.args.get("month") or date.today().isoformat()[:7]
    rows = db().execute("SELECT * FROM expenses WHERE substr(spent_on,1,7)=? ORDER BY spent_on DESC, id DESC", (month,)).fetchall()
    totals = db().execute("SELECT category, SUM(amount) AS total FROM expenses WHERE substr(spent_on,1,7)=? GROUP BY category ORDER BY total DESC", (month,)).fetchall()
    return render_template("index.html", rows=rows, totals=totals, month=month, error=error,
                           total=sum(r["amount"] for r in rows), categories=CATEGORIES,
                           today=date.today().isoformat())


@app.route("/edit/<int:expense_id>", methods=["GET", "POST"])
def edit(expense_id):
    row = db().execute("SELECT * FROM expenses WHERE id=?", (expense_id,)).fetchone()
    if row is None:
        return "Expense not found", 404
    error = None
    if request.method == "POST":
        values = read_form()
        if values:
            with db() as con:
                con.execute("UPDATE expenses SET title=?, amount=?, category=?, spent_on=? WHERE id=?", (*values, expense_id))
            return redirect(url_for("index", month=values[3][:7]))
        error = "Enter a name, an amount above zero and a date."
    return render_template("edit.html", row=row, categories=CATEGORIES, error=error)


@app.post("/delete/<int:expense_id>")
def delete(expense_id):
    with db() as con:
        con.execute("DELETE FROM expenses WHERE id=?", (expense_id,))
    return redirect(url_for("index", month=request.form.get("month")))

@app.route("/export")
def export():
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Date", "Name", "Category", "Amount"])
    for e in db().execute("SELECT * FROM expenses ORDER BY spent_on"):
        title = e["title"]
        if title.startswith(("=", "+", "-", "@")):
            title = "'" + title  # stop Excel running it as a formula
        writer.writerow([e["spent_on"], title, e["category"], e["amount"]])
    return out.getvalue(), {"Content-Type": "text/csv; charset=utf-8",
                            "Content-Disposition": "attachment; filename=expenses.csv"}



if __name__ == "__main__":
    app.run(debug=True)
