from flask import Flask, render_template, request, redirect, url_for
import os
import json
import datetime
import itertools

# Explicitly set folders to avoid path issues when running from different working dirs
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")
app = Flask(__name__, template_folder=TEMPLATES_DIR, static_folder=STATIC_DIR)
ADMIN_PIN = os.environ.get("ADMIN_PIN", "1234")

MENU_JSON_PATH = os.path.join(BASE_DIR, "menu.json")


def load_menu_from_disk(default_menu: dict) -> dict:
    if os.path.isfile(MENU_JSON_PATH):
        try:
            with open(MENU_JSON_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default_menu
    return default_menu


def save_menu_to_disk(menu_obj: dict) -> None:
    try:
        with open(MENU_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(menu_obj, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ====== MENU DATABASE ======
_default_menu = {
    "Breakfast": {
        "Idly": 30,
        "Medu Vada": 35,
        "Ambule": 30,
        "Single Idly": 10,
        "Single Medu Vada": 15,
        "Single Ambule": 10
    },
    "Beverages": {
        "Tea Full": 10,
        "Tea Half": 5,
        "Coffee": 20,
        "Black Tea": 10,
        "Water 1L": 20,
        "Water 500ml": 10,
        "Sprite 1L": 40,
        "Sprite 250ml": 20,
        "Cola 1L": 40,
        "Cola 250ml": 20
    }
}

menu = load_menu_from_disk(_default_menu)

order_counter = itertools.count(1001)   # auto-order IDs
order_history = []  # simple in-memory order history
last_history_date = datetime.date.today()


def reset_history_if_new_day():
    global order_history, last_history_date
    today = datetime.date.today()
    if today != last_history_date:
        order_history = []
        last_history_date = today

# ====== ROUTES ======

@app.route("/", methods=["GET", "POST"])
def index():
    reset_history_if_new_day()
    if request.method == "POST":
        # Order processing
        order_id = next(order_counter)
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cart = []

        for category, items in menu.items():
            for item, price in items.items():
                qty = request.form.get(item)
                if qty and qty.isdigit() and int(qty) > 0:
                    qty = int(qty)
                    line_total = qty * price
                    cart.append((item, qty, price, line_total))

        grand_total = sum([c[3] for c in cart])

        # Save order to history (most recent last; we'll reverse on display)
        order_record = {
            "order_id": order_id,
            "timestamp": timestamp,
            "cart": cart,
            "grand_total": grand_total,
        }
        order_history.append(order_record)

        return render_template("bill.html", order_id=order_id,
                               timestamp=timestamp, cart=cart,
                               grand_total=grand_total)

    return render_template("index.html", menu=menu)


@app.route("/history", methods=["GET"])
def history():
    # Show newest first
    reset_history_if_new_day()
    return render_template("history.html", orders=list(reversed(order_history)))


@app.route("/_debug")
def debug_info():
    info = {
        "base_dir": BASE_DIR,
        "templates_dir": TEMPLATES_DIR,
        "static_dir": STATIC_DIR,
        "templates_exists": os.path.isdir(TEMPLATES_DIR),
        "index_exists": os.path.isfile(os.path.join(TEMPLATES_DIR, "index.html")),
        "bill_exists": os.path.isfile(os.path.join(TEMPLATES_DIR, "bill.html")),
        "history_exists": os.path.isfile(os.path.join(TEMPLATES_DIR, "history.html")),
        "templates_list": sorted(os.listdir(TEMPLATES_DIR)) if os.path.isdir(TEMPLATES_DIR) else [],
    }
    return info


@app.route("/admin", methods=["GET", "POST"])
def admin_portal():
    # Simple PIN check via form field 'pin'
    error = None
    if request.method == "POST":
        pin = request.form.get("pin", "")
        if pin != ADMIN_PIN:
            error = "Invalid PIN"
        else:
            # Update existing prices
            for category, items in list(menu.items()):
                for item_name in list(items.keys()):
                    form_key = f"price__{category}__{item_name}"
                    new_price = request.form.get(form_key)
                    if new_price and new_price.isdigit():
                        items[item_name] = int(new_price)

            # Add new item if provided
            new_cat = request.form.get("new_category")
            new_name = request.form.get("new_name")
            new_price = request.form.get("new_price")
            if new_cat and new_name and new_price and new_price.isdigit():
                if new_cat not in menu:
                    menu[new_cat] = {}
                menu[new_cat][new_name] = int(new_price)

            # Persist to disk
            save_menu_to_disk(menu)

            return redirect(url_for("admin_portal"))

    return render_template("admin.html", menu=menu, error=error)

# ====== MAIN RUN ======
if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)
