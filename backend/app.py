from flask import Flask, request, jsonify, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from pymongo import MongoClient
from bson import ObjectId
from datetime import datetime
from dotenv import load_dotenv
from pypdf import PdfReader
import os
import re


# =========================================================
# CONFIGURATION
# =========================================================

load_dotenv()

MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://localhost:27017"
)

client = MongoClient(MONGO_URI)

db = client["smart_expense_tracker"]

print("MongoDB connected successfully!")


# =========================================================
# FLASK APP
# =========================================================

app = Flask(__name__)

FRONTEND_FOLDER = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__),
        "..",
        "frontend"
    )
)


# =========================================================
# FRONTEND ROUTES
# =========================================================

@app.route("/")
def home():
    return send_from_directory(
        FRONTEND_FOLDER,
        "login.html"
    )


@app.route("/<path:filename>")
def frontend(filename):
    return send_from_directory(
        FRONTEND_FOLDER,
        filename
    )


# =========================================================
# REGISTER
# =========================================================

@app.route("/api/register", methods=["POST"])
def register():

    data = request.get_json() or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({
            "success": False,
            "message": "All fields are required"
        }), 400

    if len(password) < 6:
        return jsonify({
            "success": False,
            "message": "Password must be at least 6 characters"
        }), 400

    if db.users.find_one({"email": email}):
        return jsonify({
            "success": False,
            "message": "Email already registered"
        }), 409

    db.users.insert_one({
        "name": name,
        "email": email,
        "password": generate_password_hash(password),
        "created_at": datetime.now()
    })

    return jsonify({
        "success": True,
        "message": "Registration successful"
    }), 201


# =========================================================
# LOGIN
# =========================================================

@app.route("/api/login", methods=["POST"])
def login():

    data = request.get_json() or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "success": False,
            "message": "Email and password are required"
        }), 400

    user = db.users.find_one({
        "email": email
    })

    if not user:
        return jsonify({
            "success": False,
            "message": "Invalid email or password"
        }), 401

    if not check_password_hash(
        user["password"],
        password
    ):
        return jsonify({
            "success": False,
            "message": "Invalid email or password"
        }), 401

    return jsonify({
        "success": True,
        "message": "Login successful",
        "user": {
            "name": user["name"],
            "email": user["email"]
        }
    }), 200


# =========================================================
# ADD TRANSACTION
# =========================================================

@app.route("/api/transactions", methods=["POST"])
def add_transaction():

    data = request.get_json() or {}

    user_email = data.get(
        "user_email",
        ""
    ).strip().lower()

    transaction_type = data.get(
        "type",
        ""
    ).strip().lower()

    category = data.get(
        "category",
        ""
    ).strip()

    description = data.get(
        "description",
        ""
    ).strip()

    date = data.get(
        "date",
        ""
    )

    payment_method = data.get(
        "payment_method",
        ""
    ).strip()

    amount = data.get("amount")

    if (
        not user_email
        or not transaction_type
        or not category
        or not date
        or amount in [None, ""]
    ):
        return jsonify({
            "success": False,
            "message": "Required fields are missing"
        }), 400

    if transaction_type not in [
        "income",
        "expense"
    ]:
        return jsonify({
            "success": False,
            "message": "Type must be income or expense"
        }), 400

    income_categories = [
        "Salary",
        "Freelance",
        "Business",
        "Other Income"
    ]

    expense_categories = [
        "Food",
        "Transport",
        "Shopping",
        "Entertainment",
        "Bills",
        "Education",
        "Health",
        "Other Expense"
    ]

    allowed_categories = (
        income_categories
        if transaction_type == "income"
        else expense_categories
    )

    if category not in allowed_categories:
        return jsonify({
            "success": False,
            "message": "Invalid category for selected transaction type"
        }), 400

    try:
        amount = float(amount)

        if amount <= 0:
            raise ValueError

    except (ValueError, TypeError):
        return jsonify({
            "success": False,
            "message": "Invalid amount"
        }), 400

    transaction = {
        "user_email": user_email,
        "type": transaction_type,
        "amount": amount,
        "category": category,
        "description": description,
        "payment_method": payment_method,
        "date": date,
        "source": "manual",
        "created_at": datetime.now()
    }

    result = db.transactions.insert_one(
        transaction
    )

    return jsonify({
        "success": True,
        "message": "Transaction added successfully",
        "id": str(result.inserted_id)
    }), 201


# =========================================================
# GET TRANSACTIONS
# =========================================================

@app.route("/api/transactions/<email>", methods=["GET"])
def get_transactions(email):

    email = email.strip().lower()

    transactions = list(
        db.transactions.find({
            "user_email": email
        }).sort(
            "created_at",
            -1
        )
    )

    for transaction in transactions:

        transaction["id"] = str(
            transaction["_id"]
        )

        del transaction["_id"]

    return jsonify({
        "success": True,
        "transactions": transactions
    }), 200


# =========================================================
# UPDATE TRANSACTION
# =========================================================

@app.route(
    "/api/transactions/<transaction_id>",
    methods=["PUT"]
)
def update_transaction(transaction_id):

    data = request.get_json() or {}

    user_email = data.get(
        "user_email",
        ""
    ).strip().lower()

    transaction_type = data.get(
        "type",
        ""
    ).strip().lower()

    category = data.get(
        "category",
        ""
    ).strip()

    description = data.get(
        "description",
        ""
    ).strip()

    date = data.get(
        "date",
        ""
    )

    payment_method = data.get(
        "payment_method",
        ""
    ).strip()

    amount = data.get("amount")

    if (
        not user_email
        or not transaction_type
        or not category
        or not date
        or amount in [None, ""]
    ):
        return jsonify({
            "success": False,
            "message": "Required fields are missing"
        }), 400

    if transaction_type not in [
        "income",
        "expense"
    ]:
        return jsonify({
            "success": False,
            "message": "Type must be income or expense"
        }), 400

    income_categories = [
        "Salary",
        "Freelance",
        "Business",
        "Other Income"
    ]

    expense_categories = [
        "Food",
        "Transport",
        "Shopping",
        "Entertainment",
        "Bills",
        "Education",
        "Health",
        "Other Expense"
    ]

    allowed_categories = (
        income_categories
        if transaction_type == "income"
        else expense_categories
    )

    if category not in allowed_categories:
        return jsonify({
            "success": False,
            "message": "Invalid category for selected transaction type"
        }), 400

    try:
        amount = float(amount)

        if amount <= 0:
            raise ValueError

        object_id = ObjectId(transaction_id)

    except (ValueError, TypeError):
        return jsonify({
            "success": False,
            "message": "Invalid amount or transaction ID"
        }), 400

    result = db.transactions.update_one(
        {
            "_id": object_id,
            "user_email": user_email
        },
        {
            "$set": {
                "type": transaction_type,
                "amount": amount,
                "category": category,
                "description": description,
                "payment_method": payment_method,
                "date": date,
                "updated_at": datetime.now()
            }
        }
    )

    if result.matched_count == 0:
        return jsonify({
            "success": False,
            "message": "Transaction not found"
        }), 404

    return jsonify({
        "success": True,
        "message": "Transaction updated successfully"
    }), 200


# =========================================================
# DELETE TRANSACTION
# =========================================================

@app.route(
    "/api/transactions/<transaction_id>",
    methods=["DELETE"]
)
def delete_transaction(transaction_id):

    data = request.get_json() or {}

    user_email = data.get(
        "user_email",
        ""
    ).strip().lower()

    if not user_email:
        return jsonify({
            "success": False,
            "message": "User email is required"
        }), 400

    try:

        object_id = ObjectId(
            transaction_id
        )

    except Exception:

        return jsonify({
            "success": False,
            "message": "Invalid transaction ID"
        }), 400

    result = db.transactions.delete_one({
        "_id": object_id,
        "user_email": user_email
    })

    if result.deleted_count == 0:

        return jsonify({
            "success": False,
            "message": "Transaction not found"
        }), 404

    return jsonify({
        "success": True,
        "message": "Transaction deleted successfully"
    }), 200


# =========================================================
# SMART STATEMENT CATEGORY
# =========================================================

def suggest_category(text, transaction_type):

    text = text.lower()

    # -------------------------
    # INCOME
    # -------------------------

    if transaction_type == "income":

        if any(word in text for word in [
            "salary",
            "payroll",
            "salary credit"
        ]):
            return "Salary"

        if any(word in text for word in [
            "freelance",
            "freelancer"
        ]):
            return "Freelance"

        if any(word in text for word in [
            "business",
            "sales",
            "payment received"
        ]):
            return "Business"

        return "Other Income"

    # -------------------------
    # EXPENSE
    # -------------------------

    if any(word in text for word in [
        "swiggy",
        "zomato",
        "restaurant",
        "food",
        "canteen",
        "cafe",
        "dominos",
        "pizza",
        "hotel",
        "tiffin",
        "kabab",
        "paratha"
    ]):
        return "Food"

    if any(word in text for word in [
        "uber",
        "ola",
        "rapido",
        "bus",
        "metro",
        "fuel",
        "petrol",
        "diesel"
    ]):
        return "Transport"

    if any(word in text for word in [
        "amazon",
        "flipkart",
        "myntra",
        "shopping",
        "mall",
        "mart",
        "general store",
        "kirana",
        "store"
    ]):
        return "Shopping"

    if any(word in text for word in [
        "netflix",
        "spotify",
        "movie",
        "cinema",
        "entertainment"
    ]):
        return "Entertainment"

    if any(word in text for word in [
        "electricity",
        "water bill",
        "mobile bill",
        "mobile recharge",
        "recharge",
        "bill",
        "jio",
        "airtel",
        "vi"
    ]):
        return "Bills"

    if any(word in text for word in [
        "college",
        "school",
        "course",
        "book",
        "education",
        "fees",
        "stationery",
        "book depot"
    ]):
        return "Education"

    if any(word in text for word in [
        "hospital",
        "medical",
        "medicine",
        "pharmacy",
        "doctor",
        "health"
    ]):
        return "Health"

    return "Other Expense"


# =========================================================
# SMART PHONEPE PDF PARSER
# =========================================================
def parse_statement_text(text):

    import unicodedata

    # =====================================================
    # NORMALIZE PDF TEXT
    # =====================================================

    text = unicodedata.normalize(
        "NFKC",
        text
    )

    text = text.replace(
        "\xa0",
        " "
    )

    text = text.replace(
        "\u200b",
        ""
    )

    # Normalize spaces
    lines = []

    for raw_line in text.splitlines():

        line = re.sub(
            r"\s+",
            " ",
            raw_line
        ).strip()

        if line:
            lines.append(line)

    transactions = []

    # =====================================================
    # STATE VARIABLES
    # =====================================================

    current_date = None
    current_time = ""

    pending_type = None
    pending_amount = None

    # =====================================================
    # REGEX
    # =====================================================

    date_regex = re.compile(
        r'^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)'
        r'\s+\d{1,2},\s*\d{4}$',
        re.IGNORECASE
    )

    time_regex = re.compile(
        r'^\d{1,2}:\d{2}\s*(AM|PM)$',
        re.IGNORECASE
    )

    amount_regex = re.compile(
        r'^₹?\s*([\d,]+(?:\.\d+)?)$'
    )

    # Supports:
    # Paid to ABC DEBIT ₹100
    # Received from ABC CREDIT ₹500
    # Mobile recharged 9999999999 DEBIT ₹200

    combined_transaction_regex = re.compile(
        r'^(Paid\s+to|Received\s+from|Mobile\s+recharged)'
        r'\s+(.+?)'
        r'\s+(DEBIT|CREDIT)'
        r'\s+₹?\s*([\d,]+(?:\.\d+)?)$',
        re.IGNORECASE
    )

    # =====================================================
    # HELPER FUNCTION
    # =====================================================

    def add_transaction(
        description,
        transaction_type,
        amount,
        date,
        time
    ):

        if not description:
            return

        if not date:
            return

        if not amount:
            return

        try:
            amount = float(amount)
        except:
            return

        if amount <= 0:
            return

        # Remove phone numbers
        description = re.sub(
            r'\b\d{10}\b',
            '',
            description
        )

        description = re.sub(
            r'\s+',
            ' ',
            description
        ).strip()

        if not description:
            description = "PhonePe Transaction"

        # =================================================
        # TYPE
        # =================================================

        if transaction_type == "CREDIT":

            txn_type = "income"

        else:

            txn_type = "expense"

        # =================================================
        # CATEGORY
        # =================================================

        category = suggest_category(
            description,
            txn_type
        )

        # =================================================
        # APPEND
        # =================================================

        transactions.append({

            "date": date,

            "time": time,

            "description": description,

            "type": txn_type,

            "amount": amount,

            "category": category,

            "payment_method": "PhonePe"

        })

    # =====================================================
    # PROCESS PDF LINES
    # =====================================================

    for line in lines:

        # -------------------------------------------------
        # DATE
        # -------------------------------------------------

        if date_regex.match(line):

            try:

                current_date = datetime.strptime(
                    line,
                    "%b %d, %Y"
                ).strftime(
                    "%Y-%m-%d"
                )

            except:

                current_date = None

            current_time = ""

            pending_type = None
            pending_amount = None

            continue

        # -------------------------------------------------
        # TIME
        # -------------------------------------------------

        if time_regex.match(line):

            current_time = line

            continue

        # -------------------------------------------------
        # COMBINED FORMAT
        #
        # Paid to ABC DEBIT ₹100
        # -------------------------------------------------

        combined = (
            combined_transaction_regex
            .match(line)
        )

        if combined:

            description = combined.group(2)

            txn_type = (
                combined
                .group(3)
                .upper()
            )

            amount = (
                combined
                .group(4)
            )

            add_transaction(
                description,
                txn_type,
                amount,
                current_date,
                current_time
            )

            pending_type = None
            pending_amount = None

            continue

        # -------------------------------------------------
        # DEBIT / CREDIT
        # -------------------------------------------------

        if line.upper() in [
            "DEBIT",
            "CREDIT"
        ]:

            pending_type = line.upper()

            continue

        # -------------------------------------------------
        # AMOUNT
        # -------------------------------------------------

        amount_match = amount_regex.match(
            line
        )

        if amount_match:

            pending_amount = (
                amount_match
                .group(1)
                .replace(",", "")
            )

            continue

        # -------------------------------------------------
        # DESCRIPTION
        #
        # Paid to ABC
        # Received from ABC
        # Mobile recharged ...
        # -------------------------------------------------

        if (
            line.startswith("Paid to ")
            or line.startswith("Received from ")
            or line.startswith("Mobile recharged ")
        ):

            description = line

            # Remove prefix only
            if line.startswith("Paid to "):

                description = line[
                    len("Paid to "):
                ]

            elif line.startswith("Received from "):

                description = line[
                    len("Received from "):
                ]

            elif line.startswith(
                "Mobile recharged "
            ):

                description = line[
                    len("Mobile recharged "):
                ]

            # ------------------------------------------------
            # We need pending type + amount
            # ------------------------------------------------

            if (
                pending_type
                and pending_amount
            ):

                add_transaction(
                    description,
                    pending_type,
                    pending_amount,
                    current_date,
                    current_time
                )

                # Reset transaction state
                pending_type = None
                pending_amount = None

            continue

    # =====================================================
    # DEBUG OUTPUT
    # =====================================================

    print()
    print(
        "=========================================="
    )
    print(
        "PHONEPE STATEMENT PARSER"
    )
    print(
        "Transactions detected:",
        len(transactions)
    )

    if transactions:

        print(
            "First transaction:",
            transactions[0]
        )

        print(
            "Last transaction:",
            transactions[-1]
        )

    print(
        "=========================================="
    )
    print()

    return transactions

# =========================================================
# UPLOAD PDF AND PREVIEW
# =========================================================

@app.route(
    "/api/import-statement",
    methods=["POST"]
)
def import_statement():

    if "file" not in request.files:

        return jsonify({
            "success": False,
            "message": "Please upload a PDF file."
        }), 400

    file = request.files["file"]

    if not file.filename:

        return jsonify({
            "success": False,
            "message": "No file selected."
        }), 400

    if not file.filename.lower().endswith(".pdf"):

        return jsonify({
            "success": False,
            "message": "Only PDF files are supported."
        }), 400

    try:

        # Read PDF
        reader = PdfReader(file)

        extracted_text = ""

        for page in reader.pages:

            page_text = page.extract_text()

            if page_text:
                extracted_text += "\n" + page_text

        # Check text
        if not extracted_text.strip():

            return jsonify({
                "success": False,
                "message": (
                    "Could not read text from this PDF. "
                    "It may be a scanned/image PDF."
                )
            }), 400

        # Parse
        transactions = parse_statement_text(
            extracted_text
        )

        # No transactions
        if not transactions:

            return jsonify({
                "success": False,
                "message": (
                    "No transactions were detected. "
                    "Please check the statement format."
                )
            }), 400

        return jsonify({

            "success": True,

            "message": (
                f"{len(transactions)} "
                "transactions detected."
            ),

            "transactions": transactions,

            "total_transactions": len(
                transactions
            )

        }), 200

    except Exception as error:

        print(
            "Statement import error:",
            error
        )

        return jsonify({
            "success": False,
            "message": (
                "Unable to process the PDF."
            )
        }), 500


# =========================================================
# CONFIRM IMPORTED TRANSACTIONS
# =========================================================

@app.route(
    "/api/import-statement/confirm",
    methods=["POST"]
)
def confirm_statement_import():

    data = request.get_json() or {}

    user_email = data.get(
        "user_email",
        ""
    ).strip().lower()

    transactions = data.get(
        "transactions",
        []
    )

    if not user_email:

        return jsonify({
            "success": False,
            "message": "User email is required."
        }), 400

    if (
        not isinstance(transactions, list)
        or not transactions
    ):

        return jsonify({
            "success": False,
            "message": "No transactions to import."
        }), 400

    income_categories = [
        "Salary",
        "Freelance",
        "Business",
        "Other Income"
    ]

    expense_categories = [
        "Food",
        "Transport",
        "Shopping",
        "Entertainment",
        "Bills",
        "Education",
        "Health",
        "Other Expense"
    ]

    imported_count = 0
    skipped_count = 0

    for item in transactions:

        transaction_type = str(
            item.get(
                "type",
                "expense"
            )
        ).strip().lower()

        category = str(
            item.get(
                "category",
                ""
            )
        ).strip()

        description = str(
            item.get(
                "description",
                "Imported transaction"
            )
        ).strip()

        date = str(
            item.get(
                "date",
                ""
            )
        ).strip()

        payment_method = str(
            item.get(
                "payment_method",
                "PhonePe"
            )
        ).strip()

        amount = item.get("amount")

        # Validate type
        if transaction_type not in [
            "income",
            "expense"
        ]:

            skipped_count += 1
            continue

        # Validate amount
        try:

            amount = float(amount)

            if amount <= 0:
                skipped_count += 1
                continue

        except (
            ValueError,
            TypeError
        ):

            skipped_count += 1
            continue

        # Validate category
        allowed_categories = (
            income_categories
            if transaction_type == "income"
            else expense_categories
        )

        if category not in allowed_categories:

            category = suggest_category(
                description,
                transaction_type
            )

        # =================================================
        # DUPLICATE CHECK
        # =================================================

        duplicate = db.transactions.find_one({

            "user_email": user_email,

            "date": date,

            "amount": amount,

            "description": description,

            "source": "statement_import"

        })

        if duplicate:

            skipped_count += 1
            continue

        # =================================================
        # SAVE
        # =================================================

        transaction = {

            "user_email": user_email,

            "type": transaction_type,

            "amount": amount,

            "category": category,

            "description": description,

            "payment_method": payment_method,

            "date": date,

            "time": item.get(
                "time",
                ""
            ),

            "source": "statement_import",

            "created_at": datetime.now()

        }

        db.transactions.insert_one(
            transaction
        )

        imported_count += 1

    return jsonify({

        "success": True,

        "message": (
            f"{imported_count} "
            "transactions imported successfully."
        ),

        "imported": imported_count,

        "skipped": skipped_count

    }), 201


# =========================================================
# ADD / UPDATE BUDGET
# =========================================================

@app.route(
    "/api/budgets",
    methods=["POST"]
)
def add_budget():

    data = request.get_json() or {}

    user_email = data.get(
        "user_email",
        ""
    ).strip().lower()

    category = data.get(
        "category",
        ""
    ).strip()

    amount = data.get("amount")

    month = data.get(
        "month",
        ""
    ).strip()

    if (
        not user_email
        or not category
        or amount in [None, ""]
        or not month
    ):

        return jsonify({
            "success": False,
            "message": "Required fields are missing"
        }), 400

    try:

        amount = float(amount)

        if amount <= 0:
            raise ValueError

    except (
        ValueError,
        TypeError
    ):

        return jsonify({
            "success": False,
            "message": "Invalid budget amount"
        }), 400

    budget = {

        "user_email": user_email,

        "category": category,

        "amount": amount,

        "month": month,

        "updated_at": datetime.now()

    }

    db.budgets.update_one(

        {
            "user_email": user_email,
            "category": category,
            "month": month
        },

        {
            "$set": budget
        },

        upsert=True
    )

    return jsonify({

        "success": True,

        "message":
            "Budget saved successfully"

    }), 201


# =========================================================
# GET BUDGETS
# =========================================================

@app.route(
    "/api/budgets/<email>",
    methods=["GET"]
)
def get_budgets(email):

    email = email.strip().lower()

    budgets = list(

        db.budgets.find(

            {
                "user_email": email
            },

            {
                "_id": 0
            }

        ).sort(

            "updated_at",
            -1

        )

    )

    return jsonify({

        "success": True,

        "budgets": budgets

    }), 200


# =========================================================
# DASHBOARD
# =========================================================

@app.route(
    "/api/dashboard/<email>",
    methods=["GET"]
)
def dashboard(email):

    email = email.strip().lower()

    transactions = list(

        db.transactions.find({

            "user_email": email

        })

    )

    total_income = 0
    total_expenses = 0

    for transaction in transactions:

        amount = float(
            transaction["amount"]
        )

        if transaction["type"] == "income":

            total_income += amount

        else:

            total_expenses += amount

    balance = (
        total_income
        - total_expenses
    )

    return jsonify({

        "success": True,

        "summary": {

            "balance":
                balance,

            "income":
                total_income,

            "expenses":
                total_expenses,

            "savings":
                balance

        }

    }), 200


# =========================================================
# RUN SERVER
# =========================================================

if __name__ == "__main__":

    app.run(
        debug=True
    )