# Ethiopian Coffee B2B Marketplace
# Flask application with Azure Table Storage

import os
import re
import uuid
import logging

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    url_for
)

from azure.identity import DefaultAzureCredential
from azure.data.tables import TableClient

app = Flask(__name__)

STORAGE_ACCOUNT_NAME = os.environ.get(
    "AZURE_STORAGE_ACCOUNT_NAME",
    "coffeeb2brfqstore2026"
)

STORAGE_ENDPOINT = (
    f"https://{STORAGE_ACCOUNT_NAME}.table.core.windows.net"
)

TABLE_NAME = os.environ.get(
    "AZURE_STORAGE_TABLE_NAME",
    "CoffeeRFQs"
)


def get_table_client():
    credential = DefaultAzureCredential()

    return TableClient(
        endpoint=STORAGE_ENDPOINT,
        table_name=TABLE_NAME,
        credential=credential
    )


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/hello", methods=["POST"])
def hello():
    name = request.form.get("name", "").strip()

        if name:
        return render_template("hello.html", name=name)

    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run()


@app.route("/api/rfq", methods=["POST"])
def submit_rfq():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400

    buyer_name = str(data.get("buyer_name") or "").strip()
    email = str(data.get("email") or "").strip()
    origin = str(data.get("coffee_origin") or "").strip()
    quantity = data.get("quantity")

    if not buyer_name or not email or not origin:
        return jsonify({
            "success": False,
            "message": "Complete all required fields."
        }), 400

    if len(buyer_name) > 150 or len(email) > 254:
        return jsonify({
            "success": False,
            "message": "One or more fields are too long."
        }), 400

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify({
            "success": False,
            "message": "Invalid email address."
        }), 400

    if origin not in {
        "Sidama",
        "Yirgacheffe",
        "Jimma",
        "Other"
    }:
        return jsonify({
            "success": False,
            "message": "Invalid coffee origin."
        }), 400

    try:
        quantity_kg = Decimal(str(quantity))
    except (InvalidOperation, TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "Invalid quantity."
        }), 400

    if (
        not quantity_kg.is_finite()
        or quantity_kg <= 0
        or quantity_kg > 1000000
    ):
        return jsonify({
            "success": False,
            "message": "Quantity must be greater than zero and at most 1,000,000 kg."
        }), 400

    rfq_id = str(uuid.uuid4())

    entity = {
        "PartitionKey": "RFQ",
        "RowKey": rfq_id,
        "BuyerName": buyer_name,
        "Email": email,
        "CoffeeOrigin": origin,
        "QuantityKg": str(quantity_kg),
        "Status": "New",
        "CreatedAt": datetime.now(
            timezone.utc
        ).isoformat()
    }

    try:
        client = get_table_client()

        with client:
            client.create_entity(entity=entity)

    except Exception:
        logging.exception("Failed to save RFQ")

        return jsonify({
            "success": False,
            "message": "Unable to save your enquiry. Please try again later."
        }), 503

    return jsonify({
        "success": True,
        "rfq_id": rfq_id,
        "message": "Your coffee quotation request has been received."
    }), 201


if __name__ == "__main__":
    app.run()

    print("Request for hello page received with no name or blank name; redirecting")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run()
