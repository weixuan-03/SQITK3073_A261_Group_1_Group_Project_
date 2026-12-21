import pandas as pd
import numpy as np
import sqlite3

# 1. Read cleaned datasets
clients = pd.read_csv("clean_clients.csv")
invoices = pd.read_csv("clean_invoices.csv")

# 2. Convert date columns into datetime format
invoices["invoice_date"] = pd.to_datetime(invoices["invoice_date"])
invoices["due_date"] = pd.to_datetime(invoices["due_date"])
invoices["paid_date"] = pd.to_datetime(invoices["paid_date"])

# 3. Set the scoring date and six-month period
scoring_date = pd.Timestamp("2025-12-31")
start_date = pd.Timestamp("2025-07-01")

# Only use invoices from the latest six months
recent_invoices = invoices[
    (invoices["invoice_date"] >= start_date) &
    (invoices["invoice_date"] <= scoring_date)
].copy()

# 4. Create an empty list to store credit scores
score_results = []

# 5. Calculate credit score for each client
for index, client in clients.iterrows():

    client_id = client["client_id"]

    # Get invoices belonging to this client
    client_invoices = recent_invoices[
        recent_invoices["client_id"] == client_id
    ].copy()

    total_invoices = len(client_invoices)

    # Calculate credit score only if client has at least 5 invoices
    if total_invoices < 5:

        score_results.append({
            "client_id": client_id,
            "S1": np.nan,
            "S2": np.nan,
            "S3": np.nan,
            "credit_score": np.nan,
            "status": "Not enough data"
        })

        continue

    # --------------------------------
    # S1: On-time payment rate
    # --------------------------------

    on_time = (
        client_invoices["paid_date"].notna() &
        (client_invoices["paid_date"] <= client_invoices["due_date"])
    )

    on_time_count = on_time.sum()

    S1 = (on_time_count / total_invoices) * 100

    # --------------------------------
    # S2: Payment lateness score
    # --------------------------------

    penalties = []

    for _, invoice in client_invoices.iterrows():

        due_date = invoice["due_date"]
        paid_date = invoice["paid_date"]

        # Invoice was paid on time
        if pd.notna(paid_date) and paid_date <= due_date:
            penalty = 0
            penalties.append(penalty)

        # Invoice was paid late
        elif pd.notna(paid_date) and paid_date > due_date:

            days_late = (paid_date - due_date).days

            penalty = min(days_late, 90) / 90 * 100

            penalties.append(penalty)

        # Invoice is unpaid and overdue
        elif pd.isna(paid_date) and due_date < scoring_date:

            days_late = (scoring_date - due_date).days

            penalty = min(days_late, 90) / 90 * 100

            penalties.append(penalty)

        # Unpaid invoice is not yet overdue
        # Do not include it in the lateness calculation

    if len(penalties) > 0:
        S2 = 100 - np.mean(penalties)
    else:
        S2 = 100

    # --------------------------------
    # S3: Credit utilisation score
    # --------------------------------

    # Calculate total unpaid invoice amount
    unpaid_invoices = client_invoices[
        client_invoices["paid_date"].isna()
    ]

    outstanding_amount = unpaid_invoices["amount"].sum()

    credit_limit = client["credit_limit"]

    utilisation = (outstanding_amount / credit_limit) * 100

    S3 = 100 - utilisation

    # Keep score within 0 to 100
    S1 = max(0, min(S1, 100))
    S2 = max(0, min(S2, 100))
    S3 = max(0, min(S3, 100))

    # --------------------------------
    # Final credit score
    # --------------------------------

    credit_score = (
        (0.5 * S1) +
        (0.3 * S2) +
        (0.2 * S3)
    )

    # Store the result
    score_results.append({
        "client_id": client_id,
        "S1": round(S1, 2),
        "S2": round(S2, 2),
        "S3": round(S3, 2),
        "credit_score": round(credit_score, 2),
        "status": "Calculated"
    })

# 6. Convert results into a DataFrame
scores = pd.DataFrame(score_results)

# 7. Display the credit scores
print("\nSME CREDIT SCORES")
print(scores)

# 8. Save results as a CSV file
scores.to_csv("client_scores.csv", index=False)

# 9. Save credit scores into SQLite database
conn = sqlite3.connect("sme_credit.db")

scores.to_sql(
    "client_scores",
    conn,
    if_exists="replace",
    index=False
)

conn.close()

print("\nCredit scoring completed successfully!")
print("Credit scores saved to client_scores.csv")
print("Credit scores saved to sme_credit.db")