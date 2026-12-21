import pandas as pd
import numpy as np
import sqlite3
# Read cleaned datasets
clients = pd.read_csv("clean_clients.csv")

invoices = pd.read_csv("clean_invoices.csv")

dosm = pd.read_csv("clean_dosm.csv")

# Display DOSM data
print(dosm.head())
# Select four industry groups
selected_groups = [451, 452, 471, 472]

# Filter DOSM data
dosm = dosm[
    (dosm["series"] == "growth_yoy") &
    (dosm["group"].isin(selected_groups))
]

# Display selected data
print(dosm.head())

print("Total DOSM records:", len(dosm))
# Remove series column
dosm = dosm.drop(columns=["series"])

# Display columns
print(dosm.columns)
# Convert date into datetime format
dosm["date"] = pd.to_datetime(dosm["date"])

# Create year_month column
dosm["year_month"] = dosm["date"].dt.to_period("M").astype(str)

# Display result
print(dosm.head())
# Check missing values
print(dosm.isnull().sum())

# Remove rows with missing values
dosm = dosm.dropna()

# Check duplicate data
dosm = dosm.drop_duplicates()

print("DOSM data cleaning completed!")
# Save processed data
dosm.to_csv("processed_dosm.csv", index=False)

print("DOSM data saved successfully!")
# Create database connection
conn = sqlite3.connect("sme_credit.db")

# Save client data
clients.to_sql(
    "clients",
    conn,
    if_exists="replace",
    index=False
)

# Save invoice data
invoices.to_sql(
    "invoices",
    conn,
    if_exists="replace",
    index=False
)

# Save DOSM data
dosm.to_sql(
    "industry_trend",
    conn,
    if_exists="replace",
    index=False
)

# Close database
conn.close()

print("Database created successfully!")
# Connect to database
conn = sqlite3.connect("sme_credit.db")

# Check client table
print("CLIENT TABLE")
print(pd.read_sql("SELECT * FROM clients LIMIT 5", conn))

# Check invoice table
print("\nINVOICE TABLE")
print(pd.read_sql("SELECT * FROM invoices LIMIT 5", conn))

# Check DOSM table
print("\nINDUSTRY TREND TABLE")
print(pd.read_sql("SELECT * FROM industry_trend LIMIT 5", conn))

# Close connection
conn.close()