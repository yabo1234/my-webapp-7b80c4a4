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
from azure.ai.projects import AIProjectClient
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

app = Flask(__name__)
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://"
)
# Limit incoming request bodies to 16 KB
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
# Microsoft Foundry AI Agent Configuration

AZURE_AI_PROJECT_ENDPOINT = os.environ.get(
    "AZURE_AI_PROJECT_ENDPOINT"
)

AZURE_AI_AGENT_NAME = "newcoffeeb2b"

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
table_name=TABLE_NAME,

def get_table_client():
    credential = DefaultAzureCredential()

    return TableClient(
        endpoint=STORAGE_ENDPOINT,
        table_name=TABLE_NAME,
        cr# Supplier Registration Storage
SUPPLIERS_TABLE_NAME = os.environ.get(
    "AZURE_SUPPLIERS_TABLE_NAME",
    "CoffeeSuppliers"
)

def get_suppliers_table_client():
    credential = DefaultAzureCredential()

    return TableClient(
        endpoint=STORAGE_ENDPOINT,
        table_name=SUPPLIERS_TABLE_NAME,
        credential=credential
    )edential=credential
        
    )
# Azure Table Storage connection for suppliers
SUPPLIERS_TABLE_NAME = "CoffeeSuppliers"

def get_suppliers_table_client():
    credential = DefaultAzureCredential()

    return TableClient(
        endpoint=STORAGE_ENDPOINT,
        table_name=SUPPLIERS_TABLE_NAME,
        credential=credential
    )

@app.route("/")
def index():
    return render_template("index.html")
# Supplier Registration Page
@app.route("/suppliers/register", methods=["GET"])
def supplier_registration():
    return render_template("suppliers.html")


@app.route("/hello", methods=["POST"])
def hello():
    name = request.form.get("name", "").strip()

    if name:
        return render_template("hello.html", name=name)

    return redirect(url_for("index"))
@app.route("/api/chat", methods=["POST"])
def chat_with_agent():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400

    user_message = data.get("message")

    if not isinstance(user_message, str) or not user_message.strip():
        return jsonify({
            "success": False,
            "message": "Please enter a message."
        }), 400

    user_message = user_message.strip()

    if len(user_message) > 2000:
        return jsonify({
            "success": False,
            "message": "Message is too long."
        }), 400

    if not AZURE_AI_PROJECT_ENDPOINT:
        return jsonify({
            "success": False,
            "message": "AI assistant is not configured."
        }), 503

    try:
        with (
            DefaultAzureCredential() as credential,
            AIProjectClient(
                endpoint=AZURE_AI_PROJECT_ENDPOINT,
                credential=credential,
                allow_preview=True
            ) as project_client
        ):
            with project_client.get_openai_client(
                agent_name=AZURE_AI_AGENT_NAME
            ) as openai_client:
                response = openai_client.responses.create(
                    input=user_message
                )

                answer = response.output_text

        return jsonify({
            "success": True,
            "reply": answer
        }), 200

    except Exception:
        logging.exception("AI chat request failed")

        return jsonify({
            "success": False,
            "message": "The AI assistant is temporarily unavailable."
        }), 503
 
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
# Supplier Registration API
@app.route("/api/suppliers/register", methods=["POST"])
def register_supplier():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid registration request."
        }), 400

    required_fields = [
        "company",
        "contact",
        "email",
        "phone",
        "location",
        "origin",
        "process"
    ]

    for field in required_fields:
        value = data.get(field)

        if not isinstance(value, str) or not value.strip():
            return jsonify({
                "success": False,
                "message": f"Please complete {field}."
            }), 400

    if data.get("consent") is not True:
        return jsonify({
            "success": False,
            "message": "Consent is required."
        }), 400

    limits = {
        "company": 150,
        "contact": 120,
        "email": 254,
        "phone": 40,
        "location": 150,
        "licence": 100,
        "origin": 80,
        "process": 80,
        "grade": 100,
        "certifications": 1000,
        "destinations": 1000,
        "details": 2000
    }

    cleaned = {}

    for field, maximum in limits.items():
        value = data.get(field, "")

        if not isinstance(value, str):
            return jsonify({
                "success": False,
                "message": f"Invalid {field}."
            }), 400

        value = value.strip()

        if len(value) > maximum:
            return jsonify({
                "success": False,
                "message": f"{field} is too long."
            }), 400

        cleaned[field] = value

    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        cleaned["email"]
    ):
        return jsonify({
            "success": False,
            "message": "Invalid email address."
        }), 400

    if cleaned["origin"] not in {
        "Sidama", "Yirgacheffe", "Guji",
        "Jimma", "Harar", "Limu", "Other"
    }:
        return jsonify({
            "success": False,
            "message": "Invalid coffee origin."
        }), 400

    if cleaned["process"] not in {
        "Washed", "Natural", "Honey",
        "Multiple methods"
    }:
        return jsonify({
            "success": False,
            "message": "Invalid processing method."
        }), 400

    quantities = {}

    for field in ("quantity", "minimum"):
        raw = data.get(field)

        if raw is None or raw == "":
            quantities[field] = ""
            continue

        try:
            amount = Decimal(str(raw))
        except (InvalidOperation, TypeError, ValueError):
            return jsonify({
                "success": False,
                "message": f"Invalid {field}."
            }), 400

        if (
            not amount.is_finite()
            or amount < 0
            or amount > 100000000
        ):
            return jsonify({
                "success": False,
                "message": f"Invalid {field} quantity."
            }), 400

        quantities[field] = str(amount)

    supplier_id = str(uuid.uuid4())

    entity = {
        "PartitionKey": "Supplier",
        "RowKey": supplier_id,
        "CompanyName": cleaned["company"],
        "ContactPerson": cleaned["contact"],
        "Email": cleaned["email"],
        "Phone": cleaned["phone"],
        "Location": cleaned["location"],
        "ExportLicence": cleaned["licence"],
        "CoffeeOrigin": cleaned["origin"],
        "ProcessingMethod": cleaned["process"],
        "CoffeeGrade": cleaned["grade"],
        "AvailableQuantityKg": quantities["quantity"],
        "MinimumOrderKg": quantities["minimum"],
        "Certifications": cleaned["certifications"],
        "ExportDestinations": cleaned["destinations"],
        "AdditionalDetails": cleaned["details"],
        "Status": "Pending Review",
        "CreatedAt": datetime.now(
            timezone.utc
        ).isoformat()
    }

    try:
        client = get_suppliers_table_client()

        with client:
            client.create_entity(entity=entity)

    except Exception:
        logging.exception("Failed to save supplier registration")

        return jsonify({
            "success": False,
            "message": "Registration could not be saved. Please try later."
        }), 503

    return jsonify({
        "success": True,
        "supplier_id": supplier_id,
        "message": "Registration received. Pending administrator review."
    }), 201

if __name__ == "__main__":
    app.run()
 
