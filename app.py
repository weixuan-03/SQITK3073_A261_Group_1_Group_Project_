import os
import sqlite3
import warnings
from datetime import datetime, date

import pandas as pd
import customtkinter as ctk
import tkinter as tk
from tkinter import ttk, messagebox

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


# ============================================================
# 1. PROJECT SETTINGS
# ============================================================

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CLIENT_FILE = os.path.join(BASE_DIR, "clean_clients.csv")
INVOICE_FILE = os.path.join(BASE_DIR, "clean_invoices.csv")
DOSM_FILE = os.path.join(BASE_DIR, "clean_dosm.csv")
DATABASE_FILE = os.path.join(BASE_DIR, "sme_credit_dashboard.db")

STRESS_FORECAST_FILE = os.path.join(BASE_DIR, "stress_forecast.csv")
STRESS_COMPARISON_FILE = os.path.join(BASE_DIR, "stress_cashflow_comparison.csv")

INDUSTRY_GROUPS = ["451", "452", "471", "472"]


# ============================================================
# 2. GENERAL DATA FUNCTIONS
# ============================================================

def clean_column_names(df):
    """Make column names consistent."""
    df.columns = [
        str(col).strip().lower().replace(" ", "_")
        for col in df.columns
    ]
    return df


def find_column(df, possible_names):
    """Find a column using a list of possible names."""
    for name in possible_names:
        if name in df.columns:
            return name
    return None


def ensure_column(df, column, default_value=""):
    if column not in df.columns:
        df[column] = default_value
    return df


def safe_date(value):
    """Convert a value into a date, or return NaT."""
    return pd.to_datetime(value, errors="coerce")


def money(value):
    try:
        return "RM {:,.2f}".format(float(value))
    except (ValueError, TypeError):
        return "RM 0.00"


def make_id(prefix, df, column):
    """Create a new ID based on the largest existing numeric ID."""
    if column not in df.columns or df.empty:
        return f"{prefix}001"

    numbers = (
        df[column]
        .astype(str)
        .str.extract(r"(\d+)$")[0]
        .dropna()
    )

    if numbers.empty:
        next_number = len(df) + 1
    else:
        next_number = int(numbers.astype(int).max()) + 1

    return f"{prefix}{next_number:03d}"


# ============================================================
# 3. LOAD AND STANDARDISE DATA
# ============================================================

def load_clients():
    if os.path.exists(CLIENT_FILE):
        df = pd.read_csv(CLIENT_FILE)
    else:
        df = pd.DataFrame()

    df = clean_column_names(df)

    aliases = {
        "client_id": ["customer_id", "id"],
        "company_name": ["client_name", "customer_name", "company"],
        "industry": ["industry_group", "industry_code", "group"],
        "credit_limit": ["credit_limit_rm", "limit"],
        "payment_type": ["payment_frequency", "payment_method"],
    }

    for standard, alternatives in aliases.items():
        if standard not in df.columns:
            found = find_column(df, alternatives)
            if found:
                df.rename(columns={found: standard}, inplace=True)

    defaults = {
        "client_id": "",
        "company_name": "",
        "industry": "",
        "credit_limit": 0,
        "payment_type": "Monthly",
        "contact_person": "",
        "phone": "",
        "email": "",
    }

    for column, default in defaults.items():
        ensure_column(df, column, default)

    df["client_id"] = df["client_id"].astype(str)
    df["industry"] = df["industry"].astype(str)
    df["credit_limit"] = pd.to_numeric(
        df["credit_limit"], errors="coerce"
    ).fillna(0)

    return df


def load_invoices():
    if os.path.exists(INVOICE_FILE):
        df = pd.read_csv(INVOICE_FILE)
    else:
        df = pd.DataFrame()

    df = clean_column_names(df)

    aliases = {
        "invoice_id": ["id", "bill_id"],
        "client_id": ["customer_id"],
        "invoice_date": ["date_issued", "issue_date"],
        "due_date": ["payment_due_date"],
        "paid_date": ["payment_date", "date_paid"],
        "amount": ["invoice_amount", "total_amount", "amount_rm"],
    }

    for standard, alternatives in aliases.items():
        if standard not in df.columns:
            found = find_column(df, alternatives)
            if found:
                df.rename(columns={found: standard}, inplace=True)

    defaults = {
        "invoice_id": "",
        "client_id": "",
        "invoice_date": "",
        "due_date": "",
        "paid_date": "",
        "amount": 0,
    }

    for column, default in defaults.items():
        ensure_column(df, column, default)

    df["invoice_id"] = df["invoice_id"].astype(str)
    df["client_id"] = df["client_id"].astype(str)

    for column in ["invoice_date", "due_date", "paid_date"]:
        df[column] = pd.to_datetime(df[column], errors="coerce")

    df["amount"] = pd.to_numeric(
        df["amount"], errors="coerce"
    ).fillna(0)

    return df


def load_dosm():
    if os.path.exists(DOSM_FILE):
        df = pd.read_csv(DOSM_FILE)
    else:
        df = pd.DataFrame()

    df = clean_column_names(df)

    # The project's DOSM file may contain sales, volume and value.
    # The value column is retained for consistency.
    if "value" not in df.columns:
        if "sales" in df.columns:
            df["value"] = df["sales"]
        elif "volume" in df.columns:
            df["value"] = df["volume"]
        else:
            df["value"] = 0

    ensure_column(df, "series", "")
    ensure_column(df, "date", "")
    ensure_column(df, "group", "")
    ensure_column(df, "growth_yoy", None)

    df["group"] = df["group"].astype(str)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    if "growth_yoy" in df.columns:
        df["growth_yoy"] = pd.to_numeric(
            df["growth_yoy"], errors="coerce"
        )

    return df


clients = load_clients()
invoices = load_invoices()
dosm = load_dosm()


# ============================================================
# 4. SAVE DATA AND CREATE SQLITE DATABASE
# ============================================================

def save_csv_data():
    clients.to_csv(CLIENT_FILE, index=False)
    invoices.to_csv(INVOICE_FILE, index=False)


def save_database():
    """Save the current project data and calculated results to SQLite."""
    try:
        conn = sqlite3.connect(DATABASE_FILE)

        clients.to_sql("clients", conn, if_exists="replace", index=False)
        invoices.to_sql("invoices", conn, if_exists="replace", index=False)
        dosm.to_sql("industry_trend", conn, if_exists="replace", index=False)

        scores = calculate_credit_scores()
        scores.to_sql(
            "client_scores", conn, if_exists="replace", index=False
        )

        forecast = calculate_cashflow_forecast()
        forecast.to_sql(
            "cashflow_forecast", conn, if_exists="replace", index=False
        )

        if os.path.exists(STRESS_FORECAST_FILE):
            stress_df = pd.read_csv(STRESS_FORECAST_FILE)
        else:
            stress_df = pd.DataFrame()

        if os.path.exists(STRESS_COMPARISON_FILE):
            comparison_df = pd.read_csv(STRESS_COMPARISON_FILE)
        else:
            comparison_df = pd.DataFrame()

        stress_df.to_sql(
            "stress_forecast", conn, if_exists="replace", index=False
        )
        comparison_df.to_sql(
            "stress_cashflow_comparison",
            conn,
            if_exists="replace",
            index=False
        )

        conn.close()

    except Exception as error:
        print("Database saving error:", error)


# ============================================================
# 5. CREDIT SCORING
# ============================================================

def calculate_credit_scores():
    """
    Credit score:
    S1 = On-time invoices / eligible invoices * 100
    S2 = 100 - average lateness penalty
    S3 = 100 - credit utilisation percentage

    Final score = 0.5*S1 + 0.3*S2 + 0.2*S3
    """

    results = []

    if clients.empty:
        return pd.DataFrame()

    # Score as of the latest invoice date in the data (not the computer's
    # clock), so the six-month window always overlaps the invoice records.
    latest_invoice = invoices["invoice_date"].max() if not invoices.empty else pd.NaT
    today = (
        latest_invoice.normalize()
        if pd.notna(latest_invoice)
        else pd.Timestamp.today().normalize()
    )

    for _, client in clients.iterrows():
        client_id = str(client["client_id"])

        client_invoices = invoices[
            invoices["client_id"].astype(str) == client_id
        ].copy()

        # Use the latest six months of invoice records.
        if not client_invoices.empty:
            six_month_start = today - pd.DateOffset(months=6)

            client_invoices = client_invoices[
                client_invoices["invoice_date"].notna()
                & (client_invoices["invoice_date"] >= six_month_start)
            ]

        if len(client_invoices) < 5:
            results.append({
                "client_id": client_id,
                "company_name": client["company_name"],
                "S1_on_time": None,
                "S2_lateness": None,
                "S3_utilisation": None,
                "credit_score": None,
                "risk_category": "Not enough data",
                "invoice_count": len(client_invoices),
            })
            continue

        # S1: percentage of invoices paid on or before due date.
        paid_invoices = client_invoices[
            client_invoices["paid_date"].notna()
        ]

        on_time_count = 0

        for _, invoice in paid_invoices.iterrows():
            if (
                pd.notna(invoice["due_date"])
                and invoice["paid_date"] <= invoice["due_date"]
            ):
                on_time_count += 1

        eligible_count = len(client_invoices)

        s1 = (on_time_count / eligible_count) * 100

        # S2: lateness penalty.
        penalties = []

        for _, invoice in client_invoices.iterrows():
            due_date = invoice["due_date"]
            paid_date = invoice["paid_date"]

            if pd.isna(due_date):
                continue

            if pd.notna(paid_date):
                reference_date = paid_date
            else:
                # Unpaid overdue invoices are assessed as of today.
                if due_date > today:
                    continue
                reference_date = today

            days_late = max(
                0, (reference_date - due_date).days
            )

            penalty = min(days_late, 90) / 90 * 100
            penalties.append(penalty)

        average_penalty = (
            sum(penalties) / len(penalties)
            if penalties else 0
        )

        s2 = 100 - average_penalty

        # S3: credit utilisation.
        credit_limit = float(client["credit_limit"])

        outstanding_amount = 0

        for _, invoice in client_invoices.iterrows():
            if pd.isna(invoice["paid_date"]):
                outstanding_amount += float(invoice["amount"])

        if credit_limit > 0:
            utilisation = min(
                100, (outstanding_amount / credit_limit) * 100
            )
        else:
            utilisation = 100 if outstanding_amount > 0 else 0

        s3 = 100 - utilisation

        final_score = (
            0.5 * s1
            + 0.3 * s2
            + 0.2 * s3
        )

        if final_score >= 80:
            risk = "Low Risk"
        elif final_score >= 60:
            risk = "Medium Risk"
        else:
            risk = "High Risk"

        results.append({
            "client_id": client_id,
            "company_name": client["company_name"],
            "S1_on_time": round(s1, 2),
            "S2_lateness": round(s2, 2),
            "S3_utilisation": round(s3, 2),
            "credit_score": round(final_score, 2),
            "risk_category": risk,
            "invoice_count": len(client_invoices),
        })

    return pd.DataFrame(results)


# ============================================================
# 6. CASHFLOW FORECASTING
# ============================================================

def calculate_cashflow_forecast():
    """
    Forecast unpaid invoices using each client's average payment delay.
    Expected payment date = invoice due date + usual payment delay.
    """

    if invoices.empty:
        return pd.DataFrame()

    forecast_rows = []

    for _, invoice in invoices.iterrows():

        if pd.notna(invoice["paid_date"]):
            continue

        due_date = invoice["due_date"]

        if pd.isna(due_date):
            continue

        client_id = str(invoice["client_id"])

        client_history = invoices[
            (invoices["client_id"].astype(str) == client_id)
            & (invoices["paid_date"].notna())
            & (invoices["due_date"].notna())
        ].copy()

        if not client_history.empty:
            delays = (
                client_history["paid_date"]
                - client_history["due_date"]
            ).dt.days.clip(lower=0)

            usual_delay = float(delays.mean())
        else:
            usual_delay = 0

        expected_date = (
            due_date + pd.Timedelta(days=usual_delay)
        )

        client_match = clients[
            clients["client_id"].astype(str) == client_id
        ]

        if not client_match.empty:
            company_name = client_match.iloc[0]["company_name"]
            industry = str(client_match.iloc[0]["industry"])
        else:
            company_name = "Unknown Client"
            industry = ""

        forecast_rows.append({
            "invoice_id": invoice["invoice_id"],
            "client_id": client_id,
            "company_name": company_name,
            "industry": industry,
            "due_date": due_date,
            "usual_delay_days": round(usual_delay, 1),
            "expected_payment_date": expected_date,
            "expected_payment_month": expected_date.strftime("%Y-%m"),
            "amount": float(invoice["amount"]),
        })

    return pd.DataFrame(forecast_rows)


# ============================================================
# 7. STRESS TESTING
# ============================================================

def get_dosm_delay(industry):
    """
    Simplified project assumption:
    If the latest DOSM growth_yoy value is negative,
    additional delay = absolute growth percentage * 0.5 days.

    This is a simulation assumption, not a validated prediction.
    """

    if dosm.empty:
        return 0

    selected = dosm[
        (dosm["group"].astype(str) == str(industry))
        & (dosm["series"].astype(str).str.lower() == "growth_yoy")
    ].copy()

    if selected.empty:
        return 0

    selected = selected.dropna(subset=["growth_yoy"])

    if selected.empty:
        return 0

    selected = selected.sort_values("date")
    latest_growth = float(selected.iloc[-1]["growth_yoy"])

    if latest_growth < 0:
        return abs(latest_growth) * 0.5

    return 0


def run_stress_test(industry, extra_delay):
    normal = calculate_cashflow_forecast()

    if normal.empty:
        return pd.DataFrame(), pd.DataFrame(), 0

    normal = normal.copy()

    dosm_delay = get_dosm_delay(industry)
    total_extra_delay = float(extra_delay) + dosm_delay

    normal["stressed_payment_date"] = normal[
        "expected_payment_date"
    ]

    # Apply stress only to the selected industry.
    selected_industry = (
        normal["industry"].astype(str) == str(industry)
    )

    normal.loc[
        selected_industry, "stressed_payment_date"
    ] = (
        normal.loc[selected_industry, "expected_payment_date"]
        + pd.to_timedelta(total_extra_delay, unit="D")
    )

    normal["stressed_payment_month"] = (
        normal["stressed_payment_date"].dt.strftime("%Y-%m")
    )

    normal["normal_payment_month"] = (
        normal["expected_payment_date"].dt.strftime("%Y-%m")
    )

    normal["stress_applied"] = selected_industry

    # Detailed stress results.
    stress_results = normal[[
        "invoice_id",
        "client_id",
        "company_name",
        "industry",
        "expected_payment_date",
        "stressed_payment_date",
        "amount",
        "stress_applied",
    ]].copy()

    stress_results.rename(columns={
        "expected_payment_date": "normal_date",
        "stressed_payment_date": "stressed_date",
    }, inplace=True)

    # Monthly cash collection comparison.
    normal_monthly = (
        normal.groupby("normal_payment_month")["amount"]
        .sum()
        .reset_index()
    )

    normal_monthly.rename(columns={
        "normal_payment_month": "month",
        "amount": "normal_collection",
    }, inplace=True)

    stressed_monthly = (
        normal.groupby("stressed_payment_month")["amount"]
        .sum()
        .reset_index()
    )

    stressed_monthly.rename(columns={
        "stressed_payment_month": "month",
        "amount": "stressed_collection",
    }, inplace=True)

    comparison = pd.merge(
        normal_monthly,
        stressed_monthly,
        on="month",
        how="outer"
    ).fillna(0)

    comparison = comparison.sort_values("month")

    comparison["difference"] = (
        comparison["stressed_collection"]
        - comparison["normal_collection"]
    )

    stress_results.to_csv(STRESS_FORECAST_FILE, index=False)
    comparison.to_csv(STRESS_COMPARISON_FILE, index=False)

    save_database()

    return stress_results, comparison, dosm_delay


# ============================================================
# 8. DATABASE INITIALISATION
# ============================================================

def initialise_database():
    try:
        save_database()
        print("Database created and updated successfully.")
    except Exception as error:
        print("Database initialisation error:", error)


# ============================================================
# 9. MAIN APPLICATION
# ============================================================

class SMEDashboard(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("SME Credit Risk Scoring and Cashflow Forecasting Dashboard")
        self.geometry("1450x850")
        self.minsize(1100, 700)

        self.current_page = None
        self.page_frame = None
        self.chart_canvases = []

        self.create_layout()
        self.show_page("Company Dashboard")

    # --------------------------------------------------------
    # MAIN LAYOUT
    # --------------------------------------------------------

    def create_layout(self):

        self.sidebar = ctk.CTkFrame(
            self, width=240, corner_radius=0, fg_color="#1F2A44"
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.main_area = ctk.CTkFrame(
            self, corner_radius=0, fg_color="#F4F6FA"
        )
        self.main_area.pack(
            side="right", fill="both", expand=True
        )

        logo = ctk.CTkLabel(
            self.sidebar,
            text="SME CREDIT\nDASHBOARD",
            font=("Arial", 22, "bold"),
            text_color="#FFFFFF"
        )
        logo.pack(pady=(30, 35), padx=15)

        pages = [
            "Company Dashboard",
            "Register New Client",
            "Record Invoice",
            "Client Information",
            "Credit Scores",
            "Cashflow Forecast",
            "Stress Testing",
        ]

        for page in pages:
            button = ctk.CTkButton(
                self.sidebar,
                text=page,
                height=42,
                corner_radius=8,
                anchor="w",
                fg_color="transparent",
                hover_color="#34495E",
                text_color="white",
                command=lambda p=page: self.show_page(p)
            )
            button.pack(fill="x", padx=15, pady=5)

        ctk.CTkLabel(
            self.sidebar,
            text="SQITK 3073\nBusiness Analytic Programming",
            font=("Arial", 11),
            text_color="#BDC3C7"
        ).pack(side="bottom", pady=20)

    # --------------------------------------------------------
    # PAGE MANAGEMENT
    # --------------------------------------------------------

    def show_page(self, page_name):

        self.current_page = page_name

        if self.page_frame is not None:
            self.page_frame.destroy()

        self.page_frame = ctk.CTkFrame(
            self.main_area,
            fg_color="#F4F6FA"
        )
        self.page_frame.pack(
            fill="both", expand=True, padx=22, pady=20
        )

        self.clear_charts()

        if page_name == "Company Dashboard":
            self.create_dashboard_page()

        elif page_name == "Register New Client":
            self.create_register_page()

        elif page_name == "Record Invoice":
            self.create_invoice_page()

        elif page_name == "Client Information":
            self.create_client_information_page()

        elif page_name == "Credit Scores":
            self.create_credit_scores_page()

        elif page_name == "Cashflow Forecast":
            self.create_cashflow_page()

        elif page_name == "Stress Testing":
            self.create_stress_page()

    def page_title(self, title, description=""):

        ctk.CTkLabel(
            self.page_frame,
            text=title,
            font=("Arial", 27, "bold"),
            text_color="#1F2937"
        ).pack(anchor="w", pady=(0, 5))

        if description:
            ctk.CTkLabel(
                self.page_frame,
                text=description,
                font=("Arial", 13),
                text_color="#64748B"
            ).pack(anchor="w", pady=(0, 20))

    def clear_charts(self):
        self.chart_canvases = []

    # --------------------------------------------------------
    # TABLE FUNCTION
    # --------------------------------------------------------

    def create_table(self, parent, dataframe, height=12):

        table_frame = ctk.CTkFrame(parent)
        table_frame.pack(
            fill="both", expand=True, pady=10
        )

        if dataframe is None or dataframe.empty:
            ctk.CTkLabel(
                table_frame,
                text="No records available.",
                font=("Arial", 14)
            ).pack(pady=25)
            return None

        display_df = dataframe.copy()

        for column in display_df.columns:
            if pd.api.types.is_datetime64_any_dtype(
                display_df[column]
            ):
                display_df[column] = display_df[column].dt.strftime(
                    "%Y-%m-%d"
                )

        tree = ttk.Treeview(
            table_frame,
            columns=list(display_df.columns),
            show="headings",
            height=height
        )

        vertical_scroll = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=tree.yview
        )

        horizontal_scroll = ttk.Scrollbar(
            table_frame,
            orient="horizontal",
            command=tree.xview
        )

        tree.configure(
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set
        )

        for column in display_df.columns:
            tree.heading(column, text=column.replace("_", " ").title())
            tree.column(column, width=145, anchor="center")

        for _, row in display_df.iterrows():
            values = []

            for value in row:
                if pd.isna(value):
                    values.append("")
                elif isinstance(value, float):
                    values.append(round(value, 2))
                else:
                    values.append(str(value))

            tree.insert("", "end", values=values)

        tree.pack(
            side="top", fill="both", expand=True
        )
        vertical_scroll.pack(side="right", fill="y")
        horizontal_scroll.pack(side="bottom", fill="x")

        return tree

    # --------------------------------------------------------
    # CHART FUNCTION
    # --------------------------------------------------------

    def add_chart(self, parent, figure):

        canvas = FigureCanvasTkAgg(
            figure, master=parent
        )

        canvas.draw()
        canvas.get_tk_widget().pack(
            fill="both", expand=True, padx=5, pady=5
        )

        self.chart_canvases.append(canvas)

    # ========================================================
    # PAGE 1: COMPANY DASHBOARD
    # ========================================================

    def create_dashboard_page(self):

        self.page_title(
            "Company Dashboard",
            "Overview of SME clients, credit risk and expected cash collections."
        )

        total_clients = len(clients)
        total_invoices = len(invoices)

        outstanding = invoices[
            invoices["paid_date"].isna()
        ]["amount"].sum()

        total_revenue = invoices["amount"].sum()

        scores = calculate_credit_scores()

        low_risk = 0
        medium_risk = 0
        high_risk = 0

        if not scores.empty:
            low_risk = len(
                scores[scores["risk_category"] == "Low Risk"]
            )
            medium_risk = len(
                scores[scores["risk_category"] == "Medium Risk"]
            )
            high_risk = len(
                scores[scores["risk_category"] == "High Risk"]
            )

        card_frame = ctk.CTkFrame(
            self.page_frame,
            fg_color="transparent"
        )
        card_frame.pack(fill="x", pady=10)

        card_data = [
            ("Total Clients", total_clients),
            ("Total Invoices", total_invoices),
            ("Outstanding Amount", money(outstanding)),
            ("Total Invoice Value", money(total_revenue)),
        ]

        for title, value in card_data:
            card = ctk.CTkFrame(
                card_frame,
                corner_radius=12,
                fg_color="#FFFFFF"
            )
            card.pack(
                side="left", fill="both",
                expand=True, padx=7
            )

            ctk.CTkLabel(
                card,
                text=title,
                font=("Arial", 13),
                text_color="#64748B"
            ).pack(pady=(18, 5))

            ctk.CTkLabel(
                card,
                text=str(value),
                font=("Arial", 22, "bold"),
                text_color="#1E3A8A"
            ).pack(pady=(0, 18))

        risk_frame = ctk.CTkFrame(
            self.page_frame,
            fg_color="#FFFFFF",
            corner_radius=12
        )
        risk_frame.pack(fill="x", pady=10)

        ctk.CTkLabel(
            risk_frame,
            text="Credit Risk Overview",
            font=("Arial", 18, "bold")
        ).pack(anchor="w", padx=15, pady=12)

        ctk.CTkLabel(
            risk_frame,
            text=(
                f"Low Risk: {low_risk}       "
                f"Medium Risk: {medium_risk}       "
                f"High Risk: {high_risk}"
            ),
            font=("Arial", 15)
        ).pack(anchor="w", padx=15, pady=(0, 15))

        chart_frame = ctk.CTkFrame(
            self.page_frame,
            fg_color="#FFFFFF"
        )
        chart_frame.pack(
            fill="both", expand=True, pady=10
        )

        figure = Figure(figsize=(10, 3.2), dpi=100)

        # Chart 1: credit risk distribution.
        ax1 = figure.add_subplot(121)

        risk_labels = ["Low Risk", "Medium Risk", "High Risk"]
        risk_values = [low_risk, medium_risk, high_risk]

        if sum(risk_values) > 0:
            ax1.bar(risk_labels, risk_values)
            ax1.set_title("Credit Risk Distribution")
            ax1.set_ylabel("Number of Clients")
        else:
            ax1.text(
                0.5, 0.5,
                "No credit score data available",
                ha="center", va="center"
            )
            ax1.set_title("Credit Risk Distribution")

        # Chart 2: monthly forecast.
        ax2 = figure.add_subplot(122)

        forecast = calculate_cashflow_forecast()

        if not forecast.empty:
            monthly = (
                forecast.groupby("expected_payment_month")["amount"]
                .sum()
                .sort_index()
            )

            ax2.bar(
                monthly.index.astype(str),
                monthly.values
            )
            ax2.set_title("Expected Monthly Cash Collection")
            ax2.set_ylabel("Amount (RM)")
            ax2.tick_params(axis="x", rotation=35)
        else:
            ax2.text(
                0.5, 0.5,
                "No unpaid invoices to forecast",
                ha="center", va="center"
            )
            ax2.set_title("Expected Monthly Cash Collection")

        ax1.set_facecolor("#E0F2FE")
        ax2.set_facecolor("#E0F2FE")

        figure.tight_layout()
        self.add_chart(chart_frame, figure)

    # ========================================================
    # PAGE 2: REGISTER NEW CLIENT
    # ========================================================

    def create_register_page(self):

        self.page_title(
            "Register New Client",
            "Enter the company's information to add a new SME client."
        )

        form = ctk.CTkFrame(
            self.page_frame,
            fg_color="#FFFFFF",
            corner_radius=12
        )
        form.pack(
            anchor="nw", fill="x", padx=5, pady=5
        )

        entries = {}

        fields = [
            ("Company Name", "company_name"),
            ("Industry Group", "industry"),
            ("Credit Limit (RM)", "credit_limit"),
            ("Contact Person", "contact_person"),
            ("Phone Number", "phone"),
            ("Email Address", "email"),
        ]

        for label, key in fields:

            row = ctk.CTkFrame(
                form, fg_color="transparent"
            )
            row.pack(fill="x", padx=20, pady=8)

            ctk.CTkLabel(
                row,
                text=label,
                width=180,
                anchor="w",
                font=("Arial", 13)
            ).pack(side="left")

            if key == "industry":
                entry = ctk.CTkComboBox(
                    row,
                    values=INDUSTRY_GROUPS,
                    width=300
                )
                entry.set("451")
            else:
                entry = ctk.CTkEntry(
                    row,
                    width=300
                )

            entry.pack(side="left")
            entries[key] = entry

        payment_row = ctk.CTkFrame(
            form, fg_color="transparent"
        )
        payment_row.pack(fill="x", padx=20, pady=8)

        ctk.CTkLabel(
            payment_row,
            text="Payment Type",
            width=180,
            anchor="w"
        ).pack(side="left")

        payment_type = ctk.CTkComboBox(
            payment_row,
            values=["Weekly", "Monthly", "Per Bill"],
            width=300
        )
        payment_type.set("Monthly")
        payment_type.pack(side="left")

        def save_client():

            global clients

            company_name = entries["company_name"].get().strip()
            industry = entries["industry"].get().strip()
            credit_limit_text = entries["credit_limit"].get().strip()

            if not company_name:
                messagebox.showerror(
                    "Missing Information",
                    "Please enter the company name."
                )
                return

            if industry not in INDUSTRY_GROUPS:
                messagebox.showerror(
                    "Invalid Industry",
                    "Please select an industry group: 451, 452, 471 or 472."
                )
                return

            try:
                credit_limit = float(credit_limit_text)
                if credit_limit < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Invalid Credit Limit",
                    "Please enter a valid non-negative credit limit."
                )
                return

            new_client = {
                "client_id": make_id("C", clients, "client_id"),
                "company_name": company_name,
                "industry": industry,
                "credit_limit": credit_limit,
                "payment_type": payment_type.get(),
                "contact_person": entries["contact_person"].get().strip(),
                "phone": entries["phone"].get().strip(),
                "email": entries["email"].get().strip(),
            }

            clients = pd.concat(
                [clients, pd.DataFrame([new_client])],
                ignore_index=True
            )

            save_csv_data()
            save_database()

            messagebox.showinfo(
                "Success",
                f"Client '{company_name}' registered successfully."
            )

            self.show_page("Register New Client")

        ctk.CTkButton(
            form,
            text="Register Client",
            height=42,
            width=180,
            command=save_client
        ).pack(pady=22)

    # ========================================================
    # PAGE 3: RECORD INVOICE
    # ========================================================

    def create_invoice_page(self):

        self.page_title(
            "Record Invoice",
            "Record a new invoice for an existing SME client."
        )

        form = ctk.CTkFrame(
            self.page_frame,
            fg_color="#FFFFFF",
            corner_radius=12
        )
        form.pack(
            anchor="nw", fill="x", padx=5, pady=5
        )

        ctk.CTkLabel(
            form,
            text="Select Client",
            font=("Arial", 13)
        ).pack(anchor="w", padx=20, pady=(18, 5))

        client_options = []

        for _, client in clients.iterrows():
            client_options.append(
                f"{client['client_id']} - {client['company_name']}"
            )

        if not client_options:
            client_options = ["No clients registered"]

        client_dropdown = ctk.CTkComboBox(
            form,
            values=client_options,
            width=350
        )
        client_dropdown.pack(anchor="w", padx=20, pady=5)

        fields = {}

        invoice_fields = [
            ("Invoice Date (YYYY-MM-DD)", "invoice_date"),
            ("Due Date (YYYY-MM-DD)", "due_date"),
            ("Amount (RM)", "amount"),
            ("Paid Date (YYYY-MM-DD, optional)", "paid_date"),
        ]

        for label, key in invoice_fields:

            ctk.CTkLabel(
                form,
                text=label,
                font=("Arial", 13)
            ).pack(anchor="w", padx=20, pady=(12, 3))

            entry = ctk.CTkEntry(
                form,
                width=350,
                placeholder_text="YYYY-MM-DD" if "Date" in label else ""
            )
            entry.pack(anchor="w", padx=20, pady=3)
            fields[key] = entry

        def save_invoice():

            global invoices

            selected_client = client_dropdown.get()

            if not selected_client or selected_client == "No clients registered":
                messagebox.showerror(
                    "Missing Client",
                    "Please register a client first."
                )
                return

            client_id = selected_client.split(" - ")[0]

            invoice_date = safe_date(fields["invoice_date"].get())
            due_date = safe_date(fields["due_date"].get())
            paid_text = fields["paid_date"].get().strip()
            paid_date = safe_date(paid_text) if paid_text else pd.NaT

            try:
                amount = float(fields["amount"].get())
                if amount <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Invalid Amount",
                    "Please enter an amount greater than zero."
                )
                return

            if pd.isna(invoice_date) or pd.isna(due_date):
                messagebox.showerror(
                    "Invalid Date",
                    "Please enter valid invoice and due dates."
                )
                return

            if due_date < invoice_date:
                messagebox.showerror(
                    "Invalid Date",
                    "The due date cannot be earlier than the invoice date."
                )
                return

            if paid_text and pd.isna(paid_date):
                messagebox.showerror(
                    "Invalid Paid Date",
                    "Please enter a valid paid date or leave it blank."
                )
                return

            if pd.notna(paid_date) and paid_date < invoice_date:
                messagebox.showerror(
                    "Invalid Paid Date",
                    "The paid date cannot be earlier than the invoice date."
                )
                return

            new_invoice = {
                "invoice_id": make_id("INV", invoices, "invoice_id"),
                "client_id": client_id,
                "invoice_date": invoice_date,
                "due_date": due_date,
                "paid_date": paid_date,
                "amount": amount,
            }

            invoices = pd.concat(
                [invoices, pd.DataFrame([new_invoice])],
                ignore_index=True
            )

            save_csv_data()
            save_database()

            messagebox.showinfo(
                "Success",
                "Invoice recorded successfully."
            )

            # Rebuild the dashboard so totals, risk counts, credit scores
            # and the cash collection chart reflect the new invoice.
            self.show_page("Company Dashboard")

        ctk.CTkButton(
            form,
            text="Save Invoice",
            width=180,
            height=42,
            command=save_invoice
        ).pack(pady=22)

    # ========================================================
    # PAGE 4: CLIENT INFORMATION
    # ========================================================

    def create_client_information_page(self):

        self.page_title(
            "Client Information",
            "View all registered SME clients and their details."
        )

        if clients.empty:
            ctk.CTkLabel(
                self.page_frame,
                text="No clients registered yet.",
                font=("Arial", 15)
            ).pack(pady=30)
            return

        display_columns = [
            "client_id",
            "company_name",
            "industry",
            "credit_limit",
            "payment_type",
            "contact_person",
            "phone",
            "email",
        ]

        display_df = clients[
            [col for col in display_columns if col in clients.columns]
        ].copy()

        self.create_table(
            self.page_frame,
            display_df,
            height=18
        )

    # ========================================================
    # PAGE 5: CREDIT SCORES
    # ========================================================
    def create_credit_scores_page(self):

        self.page_title(
            "Credit Scores",
            "Client credit scores based on payment behaviour and credit utilisation."
        )

        scores = calculate_credit_scores()

        if scores.empty:
            ctk.CTkLabel(
                self.page_frame,
                text="No credit score information available.",
                font=("Arial", 15)
            ).pack(pady=30)
            return

        display_columns = [
            "client_id",
            "company_name",
            "S1_on_time",
            "S2_lateness",
            "S3_utilisation",
            "credit_score",
            "risk_category",
            "invoice_count",
        ]

        self.create_table(
            self.page_frame,
            scores[display_columns],
            height=18
        )

        ctk.CTkLabel(
            self.page_frame,
            text=(
                "Scoring formula: 50% S1 + 30% S2 + 20% S3. "
                "Clients with fewer than 5 eligible invoices are marked "
                "'Not enough data'."
            ),
            font=("Arial", 12),
            text_color="#64748B",
            wraplength=1000
        ).pack(anchor="w", pady=10)

    # ========================================================
    # PAGE 6: CASHFLOW FORECAST
    # ========================================================

    def create_cashflow_page(self):

        self.page_title(
            "Cashflow Forecast",
            "Estimated future cash collections from unpaid invoices."
        )

        forecast = calculate_cashflow_forecast()

        if forecast.empty:
            ctk.CTkLabel(
                self.page_frame,
                text="No unpaid invoices available for forecasting.",
                font=("Arial", 15)
            ).pack(pady=30)
            return

        display_columns = [
            "invoice_id",
            "client_id",
            "company_name",
            "industry",
            "due_date",
            "usual_delay_days",
            "expected_payment_date",
            "amount",
        ]

        self.create_table(
            self.page_frame,
            forecast[display_columns],
            height=12
        )

        chart_frame = ctk.CTkFrame(
            self.page_frame,
            fg_color="#FFFFFF"
        )
        chart_frame.pack(
            fill="both", expand=True, pady=10
        )

        monthly = (
            forecast.groupby("expected_payment_month")["amount"]
            .sum()
            .sort_index()
        )

        figure = Figure(figsize=(9, 3), dpi=100)
        ax = figure.add_subplot(111)

        ax.bar(
            monthly.index.astype(str),
            monthly.values
        )

        ax.set_title("Forecasted Monthly Cash Collections")
        ax.set_xlabel("Expected Payment Month")
        ax.set_ylabel("Expected Collection (RM)")
        ax.tick_params(axis="x", rotation=30)

        figure.tight_layout()
        self.add_chart(chart_frame, figure)

    # ========================================================
    # PAGE 7: STRESS TESTING
    # ========================================================

    def create_stress_page(self):

        self.page_title(
            "Stress Testing",
            "Simulate how slower customer payments may affect expected cash collections."
        )

        form = ctk.CTkFrame(
            self.page_frame,
            fg_color="#FFFFFF",
            corner_radius=12
        )
        form.pack(fill="x", pady=5)

        # Industry selection.
        ctk.CTkLabel(
            form,
            text="Select Industry Group",
            font=("Arial", 13)
        ).grid(
            row=0, column=0,
            padx=15, pady=15, sticky="w"
        )

        industry_dropdown = ctk.CTkComboBox(
            form,
            values=INDUSTRY_GROUPS,
            width=180
        )
        industry_dropdown.set("451")
        industry_dropdown.grid(
            row=0, column=1,
            padx=15, pady=15
        )

        # Additional delay.
        ctk.CTkLabel(
            form,
            text="Additional Payment Delay (Days)",
            font=("Arial", 13)
        ).grid(
            row=1, column=0,
            padx=15, pady=15, sticky="w"
        )

        delay_entry = ctk.CTkEntry(
            form,
            width=180,
            placeholder_text="Example: 10"
        )
        delay_entry.insert(0, "10")
        delay_entry.grid(
            row=1, column=1,
            padx=15, pady=15
        )

        result_area = ctk.CTkFrame(
            self.page_frame,
            fg_color="transparent"
        )
        result_area.pack(
            fill="both", expand=True, pady=10
        )

        def run_test():

            for widget in result_area.winfo_children():
                widget.destroy()

            selected_industry = industry_dropdown.get().strip()

            if selected_industry not in INDUSTRY_GROUPS:
                messagebox.showerror(
                    "Invalid Industry",
                    "Please select one of the available industry groups."
                )
                return

            try:
                extra_delay = float(delay_entry.get())
                if extra_delay < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Invalid Delay",
                    "Please enter a valid non-negative number of days."
                )
                return

            stress_results, comparison, dosm_delay = run_stress_test(
                selected_industry,
                extra_delay
            )

            ctk.CTkLabel(
                result_area,
                text="Stress Test Results",
                font=("Arial", 20, "bold")
            ).pack(anchor="w", pady=(5, 8))

            ctk.CTkLabel(
                result_area,
                text=(
                    f"Selected industry: {selected_industry}     |     "
                    f"User-added delay: {extra_delay:g} days     |     "
                    f"DOSM-based delay: {dosm_delay:.2f} days"
                ),
                font=("Arial", 12),
                text_color="#475569"
            ).pack(anchor="w", pady=(0, 8))

            if stress_results.empty:
                ctk.CTkLabel(
                    result_area,
                    text=(
                        "There are no unpaid invoices available for this "
                        "stress test. Record an unpaid invoice or check "
                        "whether invoices in this industry are already paid."
                    ),
                    font=("Arial", 14),
                    wraplength=900
                ).pack(anchor="w", pady=20)
                return

            ctk.CTkLabel(
                result_area,
                text="Invoice-Level Stress Results",
                font=("Arial", 15, "bold")
            ).pack(anchor="w", pady=(5, 0))

            self.create_table(
                result_area,
                stress_results,
                height=7
            )

            if not comparison.empty:

                ctk.CTkLabel(
                    result_area,
                    text="Normal vs Stressed Monthly Cash Collection",
                    font=("Arial", 16, "bold")
                ).pack(anchor="w", pady=(15, 5))

                chart_frame = ctk.CTkFrame(
                    result_area,
                    fg_color="#FFFFFF"
                )
                chart_frame.pack(
                    fill="both", expand=True, pady=5
                )

                figure = Figure(figsize=(9, 3), dpi=100)
                ax = figure.add_subplot(111)

                x = range(len(comparison))
                width = 0.35

                ax.bar(
                    [i - width / 2 for i in x],
                    comparison["normal_collection"],
                    width=width,
                    label="Normal"
                )

                ax.bar(
                    [i + width / 2 for i in x],
                    comparison["stressed_collection"],
                    width=width,
                    label="Stressed"
                )

                ax.set_xticks(list(x))
                ax.set_xticklabels(
                    comparison["month"].astype(str),
                    rotation=30
                )

                ax.set_ylabel("Cash Collection (RM)")
                ax.set_title("Normal vs Stressed Cashflow")
                ax.legend()

                figure.tight_layout()
                self.add_chart(chart_frame, figure)

                ctk.CTkLabel(
                    result_area,
                    text=(
                        "The stress test shifts the expected payment date "
                        "of unpaid invoices in the selected industry. "
                        "The monthly chart compares normal and stressed "
                        "cash collection estimates."
                    ),
                    font=("Arial", 11),
                    text_color="#64748B",
                    wraplength=950
                ).pack(anchor="w", pady=8)

        ctk.CTkButton(
            form,
            text="Run Stress Test",
            width=180,
            height=42,
            command=run_test
        ).grid(
            row=2, column=0,
            columnspan=2,
            padx=15, pady=15
        )

        ctk.CTkLabel(
            self.page_frame,
            text=(
                "Note: The DOSM-based delay is a simplified project "
                "assumption. A negative industry growth value adds "
                "0.5 days of delay for each percentage point of decline."
            ),
            font=("Arial", 11),
            text_color="#64748B",
            wraplength=1000
        ).pack(anchor="w", pady=8)


# ============================================================
# 10. START APPLICATION
# ============================================================

if __name__ == "__main__":

    warnings.filterwarnings("ignore", category=FutureWarning)

    print("Starting SME Dashboard...")

    try:
        clients = load_clients()
        invoices = load_invoices()
        dosm = load_dosm()

        print("Data loaded successfully.")

        print("\n========== CREDIT SCORE DIAGNOSTIC ==========")

        print("Total clients:", len(clients))
        print("Total invoices:", len(invoices))

        print("\nClient columns:")
        print(clients.columns.tolist())

        print("\nInvoice columns:")
        print(invoices.columns.tolist())

        print("\nClient IDs:")
        print(clients["client_id"].head(10).tolist())

        print("\nInvoice client IDs:")
        print(invoices["client_id"].head(10).tolist())

        print("\nInvoice date range:")
        print("Earliest:", invoices["invoice_date"].min())
        print("Latest:", invoices["invoice_date"].max())

        print("\nInvoices per client:")

        invoice_counts = invoices.groupby("client_id").size()

        print(invoice_counts.to_string())

        print("\nInvoices within latest six months per client:")

        for _, client in clients.iterrows():

            cid = str(client["client_id"])

            client_data = invoices[
                invoices["client_id"].astype(str) == cid
                ].copy()

            client_data = client_data[
                client_data["invoice_date"].notna()
            ]

            if not client_data.empty:
                latest_date = client_data["invoice_date"].max()

                start_date = latest_date - pd.DateOffset(months=6)

                eligible = client_data[
                    client_data["invoice_date"] >= start_date
                    ]

                print(
                    cid,
                    client["company_name"],
                    "Total:", len(client_data),
                    "Eligible:", len(eligible)
                )

        print("\n========== END DIAGNOSTIC ==========")

        print("Client records:", len(clients))
        print("Invoice records:", len(invoices))
        print("DOSM columns:", list(dosm.columns))

        initialise_database()

        print("Opening CTk window...")

        app = SMEDashboard()
        app.mainloop()

    except Exception as error:
        print("Application error:", error)
        messagebox.showerror(
            "Application Error",
            str(error)
        )

