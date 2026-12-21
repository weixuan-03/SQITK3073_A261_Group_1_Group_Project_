import pandas as pd
import numpy as np
import sqlite3

# 1. Read the required datasets
clients = pd.read_csv("clean_clients.csv")
dosm = pd.read_csv("clean_dosm.csv")
forecast = pd.read_csv("cashflow_forecast.csv")

# 2. Convert date columns
dosm["date"] = pd.to_datetime(dosm["date"])
forecast["due_date"] = pd.to_datetime(forecast["due_date"])
forecast["expected_payment_date"] = pd.to_datetime(
    forecast["expected_payment_date"]
)

# 3. Prepare industry group codes
# Convert group codes into text so they can be compared
clients["industry"] = (
    clients["industry"].astype(str)
    .str.replace(r"\.0$", "", regex=True)
)

dosm["group"] = (
    dosm["group"].astype(str)
    .str.replace(r"\.0$", "", regex=True)
)

# 4. Select DOSM growth_yoy data
dosm_trend = dosm[
    dosm["series"] == "growth_yoy"
].copy()

# Display the latest DOSM industry trends
latest_trend = (
    dosm_trend.sort_values("date")
    .groupby("group")
    .tail(1)
)

print("\n========== LATEST DOSM INDUSTRY TRENDS ==========")

trend_columns = ["group", "date"]

if "sales" in latest_trend.columns:
    trend_columns.append("sales")

if "volume" in latest_trend.columns:
    trend_columns.append("volume")

print(latest_trend[trend_columns])

# 5. Add industry group to cashflow forecast
forecast = forecast.merge(
    clients[["client_id", "industry"]].rename(columns={"industry": "industry_group"}),
    on="client_id",
    how="left"
)

# 6. Ask the user to select an industry group
print("\nAvailable industry groups:")
print(sorted(clients["industry"].unique()))

selected_group = input(
    "\nEnter the industry group to stress test (e.g. 451): "
).strip()

if selected_group == "":
    selected_group = "451"

# Check whether the selected group exists
if selected_group not in clients["industry"].values:
    print("Invalid industry group. Please check the available groups.")

else:

    # 7. Ask for additional payment delay
    extra_delay = int(input(
        "Enter additional payment delay in days (e.g. 15): "
    ))

    if extra_delay < 0:
        print("Please enter zero or a positive number.")

    else:

        # 8. Calculate stressed expected payment dates
        forecast["stress_expected_payment_date"] = (
            forecast["expected_payment_date"]
        )

        selected_clients = (
            forecast["industry_group"] == selected_group
        )

        forecast.loc[
            selected_clients,
            "stress_expected_payment_date"
        ] = (
            forecast.loc[
                selected_clients,
                "expected_payment_date"
            ] + pd.to_timedelta(extra_delay, unit="D")
        )

        # 9. Display stress testing results
        print("\n========== ECONOMIC STRESS TEST ==========")

        print("Selected industry group:", selected_group)
        print("Additional payment delay:", extra_delay, "days")

        print(
            "Number of affected invoices:",
            selected_clients.sum()
        )

        print(
            "Normal expected collection: RM",
            round(forecast["amount"].sum(), 2)
        )

        print(
            "Expected collection from selected group: RM",
            round(
                forecast.loc[
                    selected_clients, "amount"
                ].sum(), 2
            )
        )

        # 10. Prepare final stress forecast
        stress_forecast = forecast[
            [
                "invoice_id",
                "client_id",
                "industry_group",
                "amount",
                "due_date",
                "expected_payment_date",
                "stress_expected_payment_date"
            ]
        ].copy()

        print("\nSTRESS TESTING FORECAST")
        print(stress_forecast)

        # 11. Compare normal and stressed monthly cash collection
        forecast["normal_month"] = (
            forecast["expected_payment_date"]
            .dt.to_period("M").astype(str)
        )

        forecast["stress_month"] = (
            forecast["stress_expected_payment_date"]
            .dt.to_period("M").astype(str)
        )

        normal_summary = (
            forecast.groupby("normal_month")["amount"]
            .sum()
            .reset_index()
        )

        normal_summary = normal_summary.rename(
            columns={
                "normal_month": "month",
                "amount": "normal_collection"
            }
        )

        stress_summary = (
            forecast.groupby("stress_month")["amount"]
            .sum()
            .reset_index()
        )

        stress_summary = stress_summary.rename(
            columns={
                "stress_month": "month",
                "amount": "stressed_collection"
            }
        )

        comparison = normal_summary.merge(
            stress_summary,
            on="month",
            how="outer"
        )

        comparison = comparison.fillna(0)
        comparison = comparison.sort_values("month")

        print("\nMONTHLY CASHFLOW COMPARISON")
        print(comparison)

        # 12. Save stress forecast and comparison
        stress_forecast.to_csv(
            "stress_forecast.csv",
            index=False
        )

        comparison.to_csv(
            "stress_cashflow_comparison.csv",
            index=False
        )

        # 13. Save results into SQLite database
        conn = sqlite3.connect("sme_credit.db")

        stress_forecast.to_sql(
            "stress_forecast",
            conn,
            if_exists="replace",
            index=False
        )

        comparison.to_sql(
            "stress_cashflow_comparison",
            conn,
            if_exists="replace",
            index=False
        )

        conn.close()

        print("\nStress testing completed successfully!")
        print("Saved: stress_forecast.csv")
        print("Saved: stress_cashflow_comparison.csv")