
import os
import pandas as pd


# ============================================================
# 1. FILE SETTINGS
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CLIENT_FILE = os.path.join(BASE_DIR, "clients.csv")
INVOICE_FILE = os.path.join(BASE_DIR, "invoices.csv")
DOSM_FILE = os.path.join(BASE_DIR, "dosm.csv")

CLEAN_CLIENT_FILE = os.path.join(BASE_DIR, "clean_clients.csv")
CLEAN_INVOICE_FILE = os.path.join(BASE_DIR, "clean_invoices.csv")
CLEAN_DOSM_FILE = os.path.join(BASE_DIR, "clean_dosm.csv")


# ============================================================
# 2. GENERAL CLEANING FUNCTIONS
# ============================================================

def standardise_columns(df):
    """Standardise column names."""
    df.columns = [
        str(column).strip().lower().replace(" ", "_")
        for column in df.columns
    ]

    return df


def rename_columns(df, aliases):
    """Rename alternative column names to standard names."""

    for standard_name, alternatives in aliases.items():

        if standard_name not in df.columns:

            for alternative in alternatives:

                if alternative in df.columns:
                    df.rename(
                        columns={alternative: standard_name},
                        inplace=True
                    )
                    break

    return df


def remove_duplicate_records(df, column):
    """Remove duplicate records using a unique ID."""

    if column not in df.columns:
        return df

    before = len(df)

    # Only remove duplicates where the ID is available.
    has_id = (
        df[column].notna()
        & df[column].astype(str).str.strip().ne("")
    )

    identified = df[has_id].drop_duplicates(
        subset=[column],
        keep="first"
    )

    unidentified = df[~has_id]

    df = pd.concat(
        [identified, unidentified],
        ignore_index=True
    )

    print(
        f"Removed {before - len(df)} duplicate {column} records."
    )

    return df


def clean_id_column(df, column):
    """Keep IDs as text and remove surrounding spaces."""

    if column in df.columns:
        df[column] = (
            df[column]
            .fillna("")
            .astype(str)
            .str.strip()
        )

        # Avoid treating text representations of missing values as IDs.
        df[column] = df[column].replace(
            {"nan": "", "None": "", "NaN": ""}
        )

    return df


# ============================================================
# 3. CLEAN CLIENT DATA
# ============================================================

def clean_clients():

    print("\n========== CLEANING CLIENT DATA ==========")

    if not os.path.exists(CLIENT_FILE):
        raise FileNotFoundError(
            f"Cannot find {CLIENT_FILE}"
        )

    df = pd.read_csv(CLIENT_FILE, dtype=str)

    original_count = len(df)

    df = standardise_columns(df)

    aliases = {
        "client_id": ["customer_id", "id"],
        "company_name": [
            "client_name",
            "customer_name",
            "company"
        ],
        "industry": [
            "industry_group",
            "industry_code",
            "group"
        ],
        "credit_limit": [
            "credit_limit_rm",
            "limit"
        ],
        "payment_type": [
            "payment_frequency",
            "payment_method"
        ]
    }

    df = rename_columns(df, aliases)

    required_columns = [
        "client_id",
        "company_name",
        "industry",
        "credit_limit"
    ]

    for column in required_columns:
        if column not in df.columns:
            raise ValueError(
                f"Missing required client column: {column}. "
                f"Available columns: {list(df.columns)}"
            )

    # Keep IDs as text.
    df = clean_id_column(df, "client_id")

    # Remove clients without essential information.
    df = df[
        (df["client_id"] != "")
        & (df["company_name"].notna())
        & (df["company_name"].str.strip() != "")
    ].copy()

    # Convert credit limits to numeric values.
    df["credit_limit"] = pd.to_numeric(
        df["credit_limit"],
        errors="coerce"
    )

    # Remove missing or negative credit limits.
    df = df[
        df["credit_limit"].notna()
        & (df["credit_limit"] >= 0)
    ].copy()

    # Remove duplicate client IDs.
    df = remove_duplicate_records(
        df,
        "client_id"
    )

    # Optional columns required by the app.
    optional_defaults = {
        "payment_type": "Monthly",
        "contact_person": "",
        "phone": "",
        "email": ""
    }

    for column, default in optional_defaults.items():

        if column not in df.columns:
            df[column] = default

        df[column] = df[column].fillna(default)

    # Keep industry codes as text.
    df["industry"] = (
        df["industry"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    df.to_csv(CLEAN_CLIENT_FILE, index=False)

    print("Original client records:", original_count)
    print("Cleaned client records:", len(df))
    print("Saved:", CLEAN_CLIENT_FILE)

    return df


# ============================================================
# 4. CLEAN INVOICE DATA
# ============================================================

def clean_invoices(clean_clients):

    print("\n========== CLEANING INVOICE DATA ==========")

    if not os.path.exists(INVOICE_FILE):
        raise FileNotFoundError(
            f"Cannot find {INVOICE_FILE}"
        )

    # Read IDs as text to avoid changing their formats.
    df = pd.read_csv(INVOICE_FILE, dtype=str)

    original_count = len(df)

    df = standardise_columns(df)

    aliases = {
        "invoice_id": [
            "id",
            "bill_id"
        ],
        "client_id": [
            "customer_id"
        ],
        "invoice_date": [
            "date_issued",
            "issue_date"
        ],
        "due_date": [
            "payment_due_date"
        ],
        "paid_date": [
            "payment_date",
            "date_paid"
        ],
        "amount": [
            "invoice_amount",
            "total_amount",
            "amount_rm"
        ]
    }

    df = rename_columns(df, aliases)

    required_columns = [
        "invoice_id",
        "client_id",
        "invoice_date",
        "due_date",
        "amount"
    ]

    for column in required_columns:

        if column not in df.columns:
            raise ValueError(
                f"Missing required invoice column: {column}. "
                f"Available columns: {list(df.columns)}"
            )

    # Standardise invoice and client IDs.
    df = clean_id_column(df, "invoice_id")
    df = clean_id_column(df, "client_id")

    # Convert dates.
    df["invoice_date"] = pd.to_datetime(
        df["invoice_date"],
        errors="coerce"
    )

    df["due_date"] = pd.to_datetime(
        df["due_date"],
        errors="coerce"
    )

    # Blank paid dates are valid: they mean unpaid invoices.
    if "paid_date" not in df.columns:
        df["paid_date"] = pd.NaT
    else:
        df["paid_date"] = pd.to_datetime(
            df["paid_date"],
            errors="coerce"
        )

    # Convert invoice amount.
    df["amount"] = pd.to_numeric(
        df["amount"],
        errors="coerce"
    )

    # Remove only records without essential invoice information.
    df = df[
        (df["invoice_id"] != "")
        & (df["client_id"] != "")
        & (df["invoice_date"].notna())
        & (df["due_date"].notna())
        & (df["amount"].notna())
        & (df["amount"] > 0)
    ].copy()

    # Due date cannot be earlier than invoice date.
    df = df[
        df["due_date"] >= df["invoice_date"]
    ].copy()

    # Remove duplicate invoice IDs.
    df = remove_duplicate_records(
        df,
        "invoice_id"
    )

    # Keep invoices linked to an existing client.
    valid_client_ids = set(
        clean_clients["client_id"].astype(str)
    )

    before_matching = len(df)

    df = df[
        df["client_id"].isin(valid_client_ids)
    ].copy()

    unmatched_count = before_matching - len(df)

    print(
        "Invoices with no matching client:",
        unmatched_count
    )

    # Important:
    # Do NOT remove unpaid invoices.
    # Do NOT remove older valid invoices.
    # Do NOT remove overdue invoices.

    unpaid_count = df["paid_date"].isna().sum()
    paid_count = df["paid_date"].notna().sum()

    df = df.sort_values(
        by=["client_id", "invoice_date"]
    ).reset_index(drop=True)

    df.to_csv(
        CLEAN_INVOICE_FILE,
        index=False,
        date_format="%Y-%m-%d"
    )

    print("Original invoice records:", original_count)
    print("Cleaned invoice records:", len(df))
    print("Paid invoices retained:", paid_count)
    print("Unpaid invoices retained:", unpaid_count)
    print("Saved:", CLEAN_INVOICE_FILE)

    return df


# ============================================================
# 5. CLEAN DOSM DATA
# ============================================================

def clean_dosm():

    print("\n========== CLEANING DOSM DATA ==========")

    if not os.path.exists(DOSM_FILE):
        raise FileNotFoundError(
            f"Cannot find {DOSM_FILE}"
        )

    df = pd.read_csv(DOSM_FILE)

    original_count = len(df)

    df = standardise_columns(df)

    # Preserve the actual DOSM columns.
    if "group" not in df.columns:
        raise ValueError(
            "DOSM file must contain a group column."
        )

    if "date" not in df.columns:
        raise ValueError(
            "DOSM file must contain a date column."
        )

    if "series" not in df.columns:
        df["series"] = ""

    # Retain the sales, volume and value columns if available.
    for column in ["sales", "volume", "value"]:
        if column not in df.columns:
            df[column] = pd.NA

    # Convert date.
    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce"
    )

    # Keep group codes as text.
    df["group"] = (
        df["group"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    # Convert numeric columns when available.
    for column in ["sales", "volume", "value", "growth_yoy"]:
        if column in df.columns:
            df[column] = pd.to_numeric(
                df[column],
                errors="coerce"
            )

    # Remove rows without basic identification.
    df = df[
        df["date"].notna()
        & (df["group"] != "")
    ].copy()

    # Remove exact duplicate rows only.
    before = len(df)

    df = df.drop_duplicates()

    print(
        "Removed exact duplicate DOSM rows:",
        before - len(df)
    )

    df = df.sort_values(
        by=["group", "date"]
    ).reset_index(drop=True)

    df.to_csv(
        CLEAN_DOSM_FILE,
        index=False,
        date_format="%Y-%m-%d"
    )

    print("Original DOSM records:", original_count)
    print("Cleaned DOSM records:", len(df))
    print("Saved:", CLEAN_DOSM_FILE)

    return df


# ============================================================
# 6. RUN ALL CLEANING PROCESSES
# ============================================================

if __name__ == "__main__":

    print("========================================")
    print(" SME PROJECT DATA CLEANING")
    print("========================================")

    try:

        cleaned_clients = clean_clients()

        cleaned_invoices = clean_invoices(
            cleaned_clients
        )

        cleaned_dosm = clean_dosm()

        print("\n========================================")
        print(" DATA CLEANING COMPLETED")
        print("========================================")

        print("\nFINAL DATA SUMMARY")
        print("------------------------------")

        print(
            "Clean clients:",
            len(cleaned_clients)
        )

        print(
            "Clean invoices:",
            len(cleaned_invoices)
        )

        print(
            "Clean DOSM records:",
            len(cleaned_dosm)
        )

        print(
            "Paid invoices:",
            cleaned_invoices["paid_date"].notna().sum()
        )

        print(
            "Unpaid invoices:",
            cleaned_invoices["paid_date"].isna().sum()
        )

        print("\nAll cleaned files have been saved.")

    except Exception as error:

        print("\nDATA CLEANING FAILED")
        print("Error:", error)
