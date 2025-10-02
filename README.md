# Purchase Order System

A Flask-based purchase order management application featuring LDAP authentication, vendor onboarding, address configuration, purchase order workflow, PDF generation, and administrative controls.

## Features

- LDAP user authentication with configurable server settings and automatic email retrieval.
- Vendor onboarding requests with administrator approval or rejection.
- Configurable ship-to and bill-to address book.
- Purchase order creation with itemized lines, payment terms, study project codes, and automatic PO numbering starting at 20000.
- PDF output for purchase orders matching corporate layout requirements.
- Purchase order deletion requests subject to administrator approval.
- Administrative dashboard to manage vendors, addresses, LDAP settings, and deletion requests.

## Getting Started

### Prerequisites

- Python 3.11+
- A database supported by SQLAlchemy (SQLite by default, MySQL via `DATABASE_URL`).
- Optional: Access to an LDAP server for authentication testing.

### Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Creating a Local Administrator

If LDAP is not yet configured you can create a local administrator to sign in:

```bash
flask --app app create-admin
```

Follow the prompts to set the username, email, and password. Local administrators can later configure LDAP access through the web console.

### Running the Application

```bash
flask --app app run
```

The application will be available at `http://127.0.0.1:5000`.
The database schema is created automatically on first launch.

### LDAP Configuration

1. Sign in as an administrator.
2. Open **Admin → LDAP Config**.
3. Provide the LDAP server URI, bind DN (if required), search base, search filter (`{username}` placeholder is replaced at runtime), and the attribute that stores email addresses.
4. Save the configuration. LDAP-authenticated users are created automatically on first login and their email address is synchronized.

### Database Schema Overview

- **User** – Application users with roles and LDAP metadata.
- **LdapConfig** – Stores configurable LDAP connection settings.
- **Vendor** – Vendor master data and approval workflow states.
- **Address** – Ship-to and bill-to addresses maintained by administrators.
- **PurchaseOrder** – Purchase order header data and metadata.
- **PurchaseOrderItem** – Line items for a purchase order.
- **PurchaseOrderDeletionRequest** – Tracks destruction requests pending administrator approval.

### PDF Generation

Purchase order PDFs are generated via ReportLab using a structured layout similar to the provided reference. Users can download the PDF from the purchase order detail page once the PO is created.

### Environment Variables

- `SECRET_KEY` – Flask secret key (default `dev-secret-key`).
- `DATABASE_URL` – SQLAlchemy database URI. Use a MySQL connection string for production.
- `LDAP_TIMEOUT` – Timeout in seconds for LDAP operations (default `5`).
- `PDF_STORAGE_DIR` – Directory used to cache generated PDFs (currently generated in-memory).

## Tests

Automated tests are not included in this initial implementation. Manual verification is recommended for LDAP connectivity and PDF output formatting.
