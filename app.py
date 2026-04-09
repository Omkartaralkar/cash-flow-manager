from flask import Flask, render_template, request, redirect, session
import json
from datetime import datetime
import os
from num2words import num2words

app = Flask(__name__)
app.secret_key = "secret123"

DATA_FILE = "data.json"
USERS_FILE = "users.json"

# ---------------- USER FUNCTIONS ----------------
def load_users():
    if not os.path.exists(USERS_FILE):
        with open(USERS_FILE, "w") as f:
            json.dump({"users": []}, f)
    with open(USERS_FILE, "r") as f:
        return json.load(f)

def save_users(data):
    with open(USERS_FILE, "w") as f:
        json.dump(data, f, indent=4)

# ---------------- DATA FUNCTIONS ----------------
def load_data():
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, "w") as f:
            json.dump({}, f)

    with open(DATA_FILE, "r") as f:
        data = json.load(f)

    user = session.get("user")

    if user not in data:
        data[user] = {"transactions": []}

    return data

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

# ---------------- HELPERS ----------------
def to_words(amount):
    try:
        amount = float(amount)

        if amount == 0:
            return "Zero Rupees"

        words = num2words(int(amount), lang='en_IN').capitalize()
        decimal_part = int(round((amount - int(amount)) * 100))

        if decimal_part > 0:
            words += " Rupees and " + num2words(decimal_part, lang='en_IN') + " Paise"
        else:
            words += " Rupees"

        return words + " Only"

    except:
        return str(amount)

def format_inr(amount):
    try:
        amount = float(amount)
        x = str(amount).split(".")
        num = int(x[0])
        decimal = "." + x[1] if len(x) > 1 else ""

        s = str(num)
        if len(s) <= 3:
            return s + decimal

        last3 = s[-3:]
        rest = s[:-3]
        rest = ",".join([rest[max(i-2,0):i] for i in range(len(rest), 0, -2)][::-1])

        return rest + "," + last3 + decimal
    except:
        return str(amount)

def check_login():
    if "user" not in session:
        return False
    return True

# ---------------- AUTH ----------------
@app.route("/signup", methods=["GET","POST"])
def signup():
    if request.method == "POST":
        users = load_users()
        username = request.form["username"]
        password = request.form["password"]

        for u in users["users"]:
            if u["username"] == username:
                return "User already exists"

        users["users"].append({
            "username": username,
            "password": password
        })

        save_users(users)
        return redirect("/login")

    return render_template("signup.html")

@app.route("/login", methods=["GET","POST"])
def login():

    if "user" in session:
        return redirect("/")

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        users = load_users()

        for u in users["users"]:
            if u["username"] == username and u["password"] == password:
                session["user"] = username
                return redirect("/")

        # ❌ INVALID LOGIN
        return render_template("login.html", error="Invalid username or password")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect("/login")

# ---------------- HOME ----------------
@app.route("/")
def index():
    if not check_login():
        return redirect("/login")

    data = load_data()
    user = session["user"]
    transactions = data[user]["transactions"]

    balance = 0
    total_given = 0
    person_data = {}
    formatted = []

    for i, t in enumerate(transactions):
        credit = 0
        debit = 0

        if t["type"] == "income":
            credit = t["amount"]
            balance += credit
            desc = f"Income ({t.get('category','')})"

        elif t["type"] == "expense":
            debit = t["amount"]
            balance -= debit
            desc = f"Expense ({t.get('category','')})"

        elif t["type"] == "given":
            debit = t["amount"]
            balance -= debit
            total_given += t["amount"]
            person_data[t["person"]] = person_data.get(t["person"], 0) + t["amount"]
            desc = f"Given to {t['person']}"

        elif t["type"] == "return":
            credit = t["amount"]
            balance += credit
            total_given -= t["amount"]
            person_data[t["person"]] = person_data.get(t["person"], 0) - t["amount"]
            desc = f"Returned from {t['person']}"

        formatted.append({
            "index": i,
            "date": t["date"],
            "description": desc,
            "credit": credit,
            "debit": debit,
            "balance": balance,
            "credit_fmt": format_inr(credit) if credit else "",
            "debit_fmt": format_inr(debit) if debit else "",
            "balance_fmt": format_inr(balance),
            "credit_words": to_words(credit) if credit else "",
            "debit_words": to_words(debit) if debit else "",
            "balance_words": to_words(balance)
        })

    return render_template("index.html",
        transactions=formatted,
        balance=format_inr(balance),
        balance_words=to_words(balance),
        total_given=format_inr(total_given),
        total_given_words=to_words(total_given),
        person_data=person_data
    )

# ---------------- ADD ----------------
@app.route("/add_income")
def add_income():
    if not check_login():
        return redirect("/login")
    return render_template("add_income.html", today=datetime.now().strftime("%Y-%m-%d"))

@app.route("/add_expense")
def add_expense():
    if not check_login():
        return redirect("/login")
    return render_template("add_expense.html", today=datetime.now().strftime("%Y-%m-%d"))

@app.route("/given")
def given():
    if not check_login():
        return redirect("/login")
    return render_template("given.html", today=datetime.now().strftime("%Y-%m-%d"))

@app.route("/return")
def return_page():
    if not check_login():
        return redirect("/login")
    return render_template("return.html", today=datetime.now().strftime("%Y-%m-%d"))

@app.route("/add", methods=["POST"])
def add():
    if not check_login():
        return redirect("/login")

    data = load_data()
    user = session["user"]

    t = {
        "type": request.form["type"],
        "amount": int(request.form["amount"]),
        "category": request.form.get("category") or request.form.get("reason",""),
        "date": request.form["date"],
        "person": request.form.get("person","")
    }

    data[user]["transactions"].append(t)
    save_data(data)

    return redirect("/")

# ---------------- EDIT ----------------
@app.route("/edit/<int:index>", methods=["GET","POST"])
def edit(index):
    if not check_login():
        return redirect("/login")

    data = load_data()
    user = session["user"]
    t = data[user]["transactions"][index]

    if request.method == "POST":
        t["amount"] = int(request.form["amount"])
        t["category"] = request.form.get("category","")
        t["date"] = request.form["date"]
        t["person"] = request.form.get("person","")
        save_data(data)
        return redirect("/")

    return render_template("edit.html", t=t)

@app.route("/delete/<int:index>")
def delete(index):
    if not check_login():
        return redirect("/login")

    data = load_data()
    user = session["user"]

    data[user]["transactions"].pop(index)
    save_data(data)

    return redirect("/")

# ---------------- PEOPLE ----------------
@app.route("/people")
def people():
    if not check_login():
        return redirect("/login")

    data = load_data()
    user = session["user"]
    transactions_data = data[user]["transactions"]

    transactions = []
    total = 0

    for t in transactions_data:
        if t["type"] not in ["given","return"]:
            continue

        given = returned = 0

        if t["type"] == "given":
            given = t["amount"]
            total += given
        else:
            returned = t["amount"]
            total -= returned

        transactions.append({
            "date": t["date"],
            "description": f"{t['type']} {t.get('person','')}",
            "given": given,
            "returned": returned,
            "total": total,
            "given_fmt": format_inr(given),
            "returned_fmt": format_inr(returned),
            "total_fmt": format_inr(total),
            "given_words": to_words(given),
            "returned_words": to_words(returned),
            "total_words": to_words(total)
        })

    return render_template("people_statement.html", transactions=transactions)

@app.route("/person/<name>")
def person(name):
    if not check_login():
        return redirect("/login")

    data = load_data()
    user = session["user"]
    transactions_data = data[user]["transactions"]

    transactions = []
    total = 0

    for t in transactions_data:
        if t.get("person") != name:
            continue

        given = returned = 0

        if t["type"] == "given":
            given = t["amount"]
            total += given
        elif t["type"] == "return":
            returned = t["amount"]
            total -= returned

        transactions.append({
            "date": t["date"],
            "description": t.get("category",""),
            "given": given,
            "returned": returned,
            "total": total,
            "given_fmt": format_inr(given),
            "returned_fmt": format_inr(returned),
            "total_fmt": format_inr(total),
            "given_words": to_words(given),
            "returned_words": to_words(returned),
            "total_words": to_words(total)
        })

    return render_template("person_detail.html", name=name, transactions=transactions)

# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if not check_login():
        return redirect("/login")

    data = load_data()
    user = session["user"]
    transactions = data[user]["transactions"]

    income = sum(t["amount"] for t in transactions if t["type"]=="income")
    expense = sum(t["amount"] for t in transactions if t["type"]=="expense")

    return render_template("dashboard.html",
        income=income,
        expense=expense,
        balance=income-expense
    )

# ---------------- MONTHLY ----------------
@app.route("/monthly")
def monthly():
    if not check_login():
        return redirect("/login")

    data = load_data()
    user = session["user"]
    transactions = data[user]["transactions"]

    month = datetime.now().strftime("%Y-%m")

    income = sum(t["amount"] for t in transactions
                 if t["type"]=="income" and t["date"].startswith(month))

    expense = sum(t["amount"] for t in transactions
                 if t["type"]=="expense" and t["date"].startswith(month))

    return render_template("monthly.html",
        income=income,
        expense=expense,
        savings=income-expense
    )

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)