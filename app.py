import os
import psycopg2
import pandas as pd

from dash import Dash, dcc, html, Input, Output
import plotly.express as px


# ----------------------------
# DB CONNECTION (Azure Postgres)
# ----------------------------
SERVER = os.getenv("PAWS_SERVER", "215serveramy.postgres.database.azure.com")
DBNAME = os.getenv("PAWS_DBNAME", "paws_olap")
USER = os.getenv("PAWS_USER", "amyfinal215")
PASSWORD = os.getenv("PAWS_PASSWORD", "Indeng215finalproject")  
PORT = int(os.getenv("PAWS_PORT", "5432"))

def connect_olap():
    return psycopg2.connect(
        host=SERVER,
        database=DBNAME,
        user=USER,
        password=PASSWORD,
        port=PORT,
        sslmode="require"
    )

# ----------------------------
# FETCH DATA (runs at dashboard load)
# ----------------------------
def load_data():
    conn = connect_olap()

    # 1) Sales fact joined to dims (for product + channel + customer geography + date)
    sales_sql = """
        SELECT
            d.full_date,
            d.year,
            d.month,
            p.category,
            p.product_name,
            c.state,
            ch.channel_name AS channel,
            sf.quantity_sold,
            sf.sales_amount
        FROM Sales_Fact sf
        JOIN Date_Dim d      ON sf.date_key = d.date_key
        JOIN Product_Dim p   ON sf.product_key = p.product_key
        JOIN Customer_Dim c  ON sf.customer_key = c.customer_key
        JOIN Channel_Dim ch  ON sf.channel_key = ch.channel_key;
    """

    # 2) Service fact joined to dims (for service type + staff role + pet + date)
    service_sql = """
        SELECT
            d.full_date,
            d.year,
            d.month,
            st.service_type,
            sd.role AS staff_role,
            pd.species,
            sf.service_revenue
        FROM Service_Fact sf
        JOIN Date_Dim d           ON sf.date_key = d.date_key
        JOIN Service_Type_Dim st  ON sf.service_type_key = st.service_type_key
        LEFT JOIN Staff_Dim sd    ON sf.staff_key = sd.staff_key
        JOIN Pet_Dim pd           ON sf.pet_key = pd.pet_key;
    """

    sales_df = pd.read_sql(sales_sql, conn)
    service_df = pd.read_sql(service_sql, conn)
    conn.close()

    # Ensure date type
    sales_df["full_date"] = pd.to_datetime(sales_df["full_date"])
    service_df["full_date"] = pd.to_datetime(service_df["full_date"])

    return sales_df, service_df


sales_df, service_df = load_data()

# Precompute dropdown options from loaded data
min_date = min(sales_df["full_date"].min(), service_df["full_date"].min())
max_date = max(sales_df["full_date"].max(), service_df["full_date"].max())

channel_opts = [{"label": x, "value": x} for x in sorted(sales_df["channel"].dropna().unique())]
category_opts = [{"label": x, "value": x} for x in sorted(sales_df["category"].dropna().unique())]
state_opts = [{"label": x, "value": x} for x in sorted(sales_df["state"].dropna().unique())]
service_type_opts = [{"label": x, "value": x} for x in sorted(service_df["service_type"].dropna().unique())]


# ----------------------------
# DASH APP
# ----------------------------
app = Dash(__name__)
app.title = "Paws & Whiskers Management Dashboard"

app.layout = html.Div(
    style={"maxWidth": "1200px", "margin": "0 auto", "fontFamily": "Arial"},
    children=[
        html.H2("Paws & Whiskers: OLAP Management Dashboard"),

        html.Div(
            style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "12px"},
            children=[
                html.Div([
                    html.Label("Date range"),
                    dcc.DatePickerRange(
                        id="date-range",
                        start_date=min_date.date(),
                        end_date=max_date.date(),
                        min_date_allowed=min_date.date(),
                        max_date_allowed=max_date.date(),
                    )
                ]),
                html.Div([
                    html.Label("Channel (sales)"),
                    dcc.Dropdown(
                        id="channel-filter",
                        options=channel_opts,
                        value=[opt["value"] for opt in channel_opts],
                        multi=True
                    )
                ]),
                html.Div([
                    html.Label("Product category (sales)"),
                    dcc.Dropdown(
                        id="category-filter",
                        options=category_opts,
                        value=[opt["value"] for opt in category_opts],
                        multi=True
                    )
                ]),
                html.Div([
                    html.Label("Customer state (sales)"),
                    dcc.Dropdown(
                        id="state-filter",
                        options=state_opts,
                        value=[opt["value"] for opt in state_opts][:10],  # default subset if many
                        multi=True
                    )
                ]),
                html.Div([
                    html.Label("Service type (services)"),
                    dcc.Dropdown(
                        id="service-type-filter",
                        options=service_type_opts,
                        value=[opt["value"] for opt in service_type_opts],
                        multi=True
                    )
                ]),
            ]
        ),

        html.Hr(),

        # KPI cards
        html.Div(
            style={"display": "grid", "gridTemplateColumns": "1fr 1fr 1fr", "gap": "12px"},
            children=[
                html.Div(id="kpi-sales", style={"padding": "12px", "border": "1px solid #ddd", "borderRadius": "8px"}),
                html.Div(id="kpi-service", style={"padding": "12px", "border": "1px solid #ddd", "borderRadius": "8px"}),
                html.Div(id="kpi-orders", style={"padding": "12px", "border": "1px solid #ddd", "borderRadius": "8px"}),
            ]
        ),

        html.Br(),

        # 3+ visualizations
        dcc.Graph(id="sales-trend"),
        dcc.Graph(id="sales-by-category"),
        dcc.Graph(id="service-trend"),
        dcc.Graph(id="sales-by-state"),
    ]
)


# ----------------------------
# HELPERS
# ----------------------------
def filter_sales(df, start_date, end_date, channels, categories, states):
    out = df.copy()
    out = out[(out["full_date"] >= pd.to_datetime(start_date)) & (out["full_date"] <= pd.to_datetime(end_date))]
    if channels:
        out = out[out["channel"].isin(channels)]
    if categories:
        out = out[out["category"].isin(categories)]
    if states:
        out = out[out["state"].isin(states)]
    return out

def filter_service(df, start_date, end_date, service_types):
    out = df.copy()
    out = out[(out["full_date"] >= pd.to_datetime(start_date)) & (out["full_date"] <= pd.to_datetime(end_date))]
    if service_types:
        out = out[out["service_type"].isin(service_types)]
    return out


# ----------------------------
# CALLBACK: update KPIs + charts
# ----------------------------
@app.callback(
    Output("kpi-sales", "children"),
    Output("kpi-service", "children"),
    Output("kpi-orders", "children"),
    Output("sales-trend", "figure"),
    Output("sales-by-category", "figure"),
    Output("service-trend", "figure"),
    Output("sales-by-state", "figure"),
    Input("date-range", "start_date"),
    Input("date-range", "end_date"),
    Input("channel-filter", "value"),
    Input("category-filter", "value"),
    Input("state-filter", "value"),
    Input("service-type-filter", "value"),
)
def update_dashboard(start_date, end_date, channels, categories, states, service_types):
    s = filter_sales(sales_df, start_date, end_date, channels, categories, states)
    v = filter_service(service_df, start_date, end_date, service_types)

    # KPIs
    total_sales = s["sales_amount"].sum() if len(s) else 0
    total_service = v["service_revenue"].sum() if len(v) else 0
    # "Orders" proxy: count distinct (date, customer, channel) combos (since OLAP doesn't store order id)
    orders_proxy = s[["full_date", "state", "channel"]].drop_duplicates().shape[0] if len(s) else 0

    kpi_sales = [
        html.H4("Total Sales Revenue"),
        html.Div(f"${total_sales:,.2f}")
    ]
    kpi_service = [
        html.H4("Total Service Revenue"),
        html.Div(f"${total_service:,.2f}")
    ]
    kpi_orders = [
        html.H4("Sales Activity (proxy)"),
        html.Div(f"{orders_proxy:,} distinct sales groups")
    ]

    # Chart 1: Sales trend over time
    sales_daily = s.groupby("full_date", as_index=False)["sales_amount"].sum()
    fig_sales_trend = px.line(sales_daily, x="full_date", y="sales_amount", title="Sales Revenue Over Time")

    # Chart 2: Sales by category
    sales_cat = s.groupby("category", as_index=False)["sales_amount"].sum().sort_values("sales_amount", ascending=False)
    fig_sales_cat = px.bar(sales_cat, x="category", y="sales_amount", title="Sales Revenue by Product Category")

    # Chart 3: Service revenue over time (by service type)
    service_daily = v.groupby(["full_date", "service_type"], as_index=False)["service_revenue"].sum()
    fig_service_trend = px.line(service_daily, x="full_date", y="service_revenue", color="service_type",
                                title="Service Revenue Over Time (by Service Type)")

    # Chart 4 (extra): Sales by state (top 10)
    sales_state = s.groupby("state", as_index=False)["sales_amount"].sum().sort_values("sales_amount", ascending=False)
    sales_state = sales_state.head(10)
    fig_sales_state = px.bar(sales_state, x="state", y="sales_amount", title="Top States by Sales Revenue")

    return kpi_sales, kpi_service, kpi_orders, fig_sales_trend, fig_sales_cat, fig_service_trend, fig_sales_state


if __name__ == "__main__":
    app.run(debug=True)

