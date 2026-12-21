import pandas as pd
import numpy as np

# Set random seed
np.random.seed(42)

# Number of clients
num_clients = 40

# Create client information
clients = pd.DataFrame({
    "client_id": ["C" + str(i).zfill(3)
                  for i in range(1, num_clients + 1)],

    "client_name": ["Client " + str(i)
                    for i in range(1, num_clients + 1)],

    "payment_type": np.random.choice(
        ["Weekly", "Monthly", "Per Bill"], num_clients),

    "credit_limit": np.random.randint(
        10000, 50001, num_clients),

    "industry_group": np.random.choice(
        [451, 452, 471, 472], num_clients)
})

# Display client data
print(clients.head())

# Save client data
clients.to_csv("clients.csv", index=False)

# Create an empty list for invoices
invoice_list = []

invoice_number = 1

# Generate invoices for each client
for index, client in clients.iterrows():

    # Set invoice dates based on payment type
    if client["payment_type"] == "Weekly":

        invoice_dates = pd.date_range(
            start="2025-01-01",
            end="2025-12-31",
            freq="7D"
        )
        payment_terms = 7

    elif client["payment_type"] == "Monthly":

        invoice_dates = pd.date_range(
            start="2025-01-01",
            end="2025-12-31",
            freq="MS"
        )
        payment_terms = 30

    else:

        invoice_dates = []

        for month in pd.date_range(
            start="2025-01-01",
            end="2025-12-31",
            freq="MS"
        ):
            days = month.days_in_month

            random_days = np.random.choice(
                range(1, days + 1), 2, replace=False
            )

            for day in random_days:
                invoice_dates.append(
                    pd.Timestamp(
                        year=month.year,
                        month=month.month,
                        day=int(day)
                    )
                )

        invoice_dates = sorted(invoice_dates)
        payment_terms = 14

    # Set probability of late payment for each client
    late_probability = np.random.uniform(0.05, 0.40)

    # Generate each invoice
    for invoice_date in invoice_dates:

        due_date = invoice_date + pd.Timedelta(
            days=payment_terms
        )

        invoice_amount = np.random.randint(500, 5001)

        # Check payment status
        if np.random.random() < 0.05:

            paid_date = pd.NaT

        else:

            if np.random.random() < late_probability:
                days_late = np.random.randint(1, 46)
            else:
                days_late = 0

            paid_date = due_date + pd.Timedelta(
                days=int(days_late)
            )

        # Add invoice information
        invoice_list.append({
            "invoice_id": "INV" + str(invoice_number).zfill(4),
            "client_id": client["client_id"],
            "invoice_date": invoice_date,
            "invoice_amount": invoice_amount,
            "due_date": due_date,
            "paid_date": paid_date
        })

        invoice_number += 1

# Convert list into DataFrame
invoices = pd.DataFrame(invoice_list)

# Save invoice data
invoices.to_csv("invoices.csv", index=False)

# Display invoice data
print(invoices.head())

print("Total invoices:", len(invoices))

# Check client data
print("\nCLIENT DATA")
print(clients.head())

# Check invoice data
print("\nINVOICE DATA")
print(invoices.head())

# Check missing values
print("\nMISSING VALUES")
print(invoices.isnull().sum())

# Check payment types
print("\nPAYMENT TYPES")
print(clients["payment_type"].value_counts())