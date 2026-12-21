import pandas as pd
import sqlite3

# 1. Read cleaned invoice data
invoices = pd.read_csv("clean_invoices.csv")

# 2. Convert date columns into datetime format
invoices["invoice_date"] = pd.to_datetime(invoices["invoice_date"])
invoices["due_date"] = pd.to_datetime(invoices["due_date"])
invoices["paid_date"] = pd.to_datetime(invoices["paid_date"])

# 3. Set the forecast date
forecast_date = pd.Timestamp("2025-12-31")

# 4. Calculate payment delay for each invoice
invoices["days_late"] = 0

# Find invoices that were paid late
paid_late = (
    invoices["paid_date"].notna() &
    (invoices["paid_date"] > invoices["due_date"])
)

# Calculate the number of days late
invoices.loc[paid_late, "days_late"] = (
    invoices.loc[paid_late, "paid_date"] -
    invoices.loc[paid_late, "due_date"]
).dt.days

# 5. Calculate average payment delay for each client
client_delay = (
    invoices.groupby("client_id")["days_late"]
    .mean()
    .reset_index()
)

# Rename the column without using inplace=True
client_delay = client_delay.rename(
    columns={"days_late": "average_delay"}
)

# 6. Add average delay to invoice data
invoices = invoices.merge(
    client_delay,
    on="client_id",
    how="left"
)

# 7. Select unpaid invoices only
unpaid = invoices[
    invoices["paid_date"].isna()
].copy()

# 8. Select invoices due on or before forecast date
unpaid = unpaid[
    unpaid["due_date"] <= forecast_date
].copy()

# 9. Calculate expected payment date
unpaid["expected_payment_date"] = (
    unpaid["due_date"] +
    pd.to_timedelta(unpaid["average_delay"], unit="D")
)

# Round expected delay up to the nearest whole day
unpaid["expected_payment_date"] = (
    unpaid["expected_payment_date"].dt.ceil("D")
)

# 10. Prepare final forecast table
forecast = unpaid[
    [
        "invoice_id",
        "client_id",
        "amount",
        "due_date",
        "average_delay",
        "expected_payment_date"
    ]
].copy()

# Round average delay to 2 decimal places
forecast["average_delay"] = forecast["average_delay"].round(2)

# 11. Display forecast results
print("\n========== CASHFLOW FORECAST ==========")
print(forecast)

print("\nTotal unpaid invoices:", len(forecast))

print(
    "Total expected cash collection: RM",
    round(forecast["amount"].sum(), 2)
)

# 12. Save forecast as CSV
forecast.to_csv("cashflow_forecast.csv", index=False)

# 13. Save forecast into SQLite database
conn = sqlite3.connect("sme_credit.db")

forecast.to_sql(
    "cashflow_forecast",
    conn,
    if_exists="replace",
    index=False
)

conn.close()

print("\nCashflow forecasting completed successfully!")
print("File saved: cashflow_forecast.csv")
print("Database table saved: cashflow_forecast")