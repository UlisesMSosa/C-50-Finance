import os

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import apology, login_required, lookup, usd

# Configure application
app = Flask(__name__)

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")

def valid_num(value):
    try:
        num = int(value)
        if num > 0:
            return True
    except (ValueError, TypeError):
        pass
    return False

def create_portfolio():
    portfolio_data = db.execute("""
            SELECT s.name, s.symbol, p.total_shares, p.id_stock, AVG(pur.price) AS purchase_price
            FROM portfolio p
            JOIN stocks s ON p.id_stock = s.id_stock
            JOIN purchases pur ON p.id_stock = pur.id_stock AND p.id_user = pur.id_user
            WHERE p.id_user = ? AND p.total_shares > 0
            GROUP BY p.id_stock
        """, session["user_id"])
    for purchase in portfolio_data:
        stock = lookup(purchase["symbol"])
        if stock:
            purchase["current_price"] = stock["price"]
        else:
            purchase["current_price"] = 0
    return portfolio_data    

def check_portfolio(portfolio, symbol):
    for stock in portfolio:
        if stock["symbol"] == symbol:
            if stock["total_shares"] > 0:
                return True
            else:
                return False
    return False

@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/")
@login_required
def index():
    """Show portfolio of stocks"""
    portfolio = create_portfolio()
    return render_template("index.html", portfolio=portfolio)


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    """Buy shares of stock"""
    if request.method == "GET":
        return render_template("buy.html")
    else:
        symbol = request.form.get("symbol")
        shares = int(request.form.get("shares"))

        if valid_num(shares) is False:
            return apology("Invalid number")
        
        if symbol:
            stock = lookup(symbol)            
            if stock is None:
                return apology("Stock not found")            
            else:
                final_price = stock["price"] * shares
                savings = db.execute("SELECT cash FROM users WHERE id = ?", session["user_id"])
                user_savings = savings[0]["cash"]

                if user_savings > final_price:
                    db.execute("INSERT OR IGNORE INTO stocks (symbol, name) VALUES (?, ?)", symbol, stock["name"])
                    stock_id = db.execute("SELECT id_stock FROM stocks WHERE symbol = ?", symbol)[0]["id_stock"]
                    db.execute("INSERT INTO purchases (id_user, id_stock, price, amount) VALUES (?, ?, ?, ?)", 
                        session["user_id"], stock_id, stock["price"], shares)
                    db.execute("""INSERT INTO portfolio (id_user, id_stock, total_shares) 
                                    VALUES (?, ?, ?)
                                    ON CONFLICT(id_user, id_stock) 
                                    DO UPDATE SET total_shares = total_shares + EXCLUDED.total_shares
                                """, session["user_id"], stock_id, shares)
                    db.execute("UPDATE users SET cash = ? WHERE id = ?", user_savings - final_price, session["user_id"])
                    return redirect("/")
                else:
                    return apology("Insufficient Founds")
        return apology("Invalid stock name") 



@app.route("/history")
@login_required
def history():
    """Show history of transactions"""
    history = db.execute("""
            SELECT s.symbol, 'BUY' AS type, p.amount, p.price, p.date
            FROM purchases p
            JOIN stocks s ON p.id_stock = s.id_stock
            WHERE p.id_user = ?

            UNION ALL

            SELECT s.symbol, 'SELL' AS type, sal.shares_sold AS amount, sal.price_sold AS price, sal.date
            FROM sales sal
            JOIN stocks s ON sal.id_stock = s.id_stock
            WHERE sal.id_user = ?

            ORDER BY date DESC
        """, session["user_id"], session["user_id"])
    return render_template("history.html", history=history)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    # Forget any user_id
    session.clear()

    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":
        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username", 403)

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password", 403)

        # Query database for username
        rows = db.execute(
            "SELECT * FROM users WHERE username = ?", request.form.get("username")
        )

        # Ensure username exists and password is correct
        if len(rows) != 1 or not check_password_hash(
            rows[0]["hash"], request.form.get("password")
        ):
            return apology("invalid username and/or password", 403)

        # Remember which user has logged in
        session["user_id"] = rows[0]["id"]

        # Redirect user to home page
        return redirect("/")

    # User reached route via GET (as by clicking a link or via redirect)
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")


@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    """Get stock quote."""
    if request.method == "GET":
        return render_template("quote.html")

    else:
        symbol = request.form.get("symbol")
        if symbol:
            stock = lookup(symbol)            
            if stock is None:
                return apology("Stock not found")
            else:
                return render_template("quoted.html", stock=stock)
        return apology("Invalid stock name")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""
    if request.method == "GET":
        return render_template("register.html")
    else:
        username = request.form.get("username")
        password = request.form.get("password")
        confirmation = request.form.get("confirmation")

        if not username:
            return apology("No username")
        if not password:
            return apology("No password")
        if password != confirmation:
            return apology("Passwords don't mach")
        
        hash = generate_password_hash(password)
        print(hash)

        try:
            db.execute("INSERT INTO users (username, hash) VALUES (?, ?);", username, hash)
            return redirect("/")
        except ValueError:
            return apology("Username already in use")

@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    """Sell shares of stock"""
    portfolio = create_portfolio()

    if request.method == "GET":
        return render_template("sell.html", portfolio=portfolio)
    else:
        symbol = request.form.get("symbol")
        shares = int(request.form.get("shares"))        
        user_cash = float(db.execute("SELECT cash FROM users WHERE id = ?", session["user_id"])[0]["cash"])
        current_price = 0
        row = db.execute("SELECT id_stock FROM stocks WHERE symbol = ?", symbol)
        stock_id = row[0]["id_stock"]
        current_share_amount = int(db.execute("SELECT total_shares FROM portfolio WHERE id_user = ? AND id_stock = ?", session["user_id"], stock_id)[0]["total_shares"])
        is_there_stock = check_portfolio(portfolio, symbol)

        ##Check si los request son validos
        if symbol is None:
            return apology("Missing share symbol")
        elif valid_num(shares) is False or shares <= 0:
            return apology("Invalid number")
        elif is_there_stock is False:
            return apology("Stock not avaliable for sell")
        
        ##Asigna las ganancias
        for stock in portfolio:
            if stock["symbol"] == symbol:
                current_price = stock["current_price"]
        user_cash = user_cash + (current_price * shares)
        db.execute("UPDATE users SET cash = ? WHERE id = ?", user_cash, session["user_id"])

        ##Actualiza la cantidad de acciones
        current_share_amount -= shares
        if current_share_amount == 0:
            db.execute("DELETE FROM portfolio WHERE id_user = ? AND id_stock = ?", session["user_id"], stock_id)
        else:
            db.execute("UPDATE portfolio SET total_shares = ? WHERE id_user = ? AND id_stock = ?", 
                    current_share_amount, session["user_id"], stock_id)

        ##Ingresa la venta a la DB
        db.execute("""
                INSERT INTO sales (id_user, id_stock, price_sold, shares_sold) 
                VALUES (?, ?, ?, ?)
            """, session["user_id"], stock_id, current_price, shares)  
            
    return redirect("/")
