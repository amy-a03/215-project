import warnings
warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy connectable")

import psycopg2
import pandas as pd

SERVER = "215serveramy.postgres.database.azure.com"
USER = "amyfinal215"
PWD = "Indeng215finalproject"

def connect(db):
    return psycopg2.connect(
        host=SERVER,
        database=db,
        user=USER,
        password=PWD,
        port=5432,
        sslmode="require"
    )

oltp = connect("paws_oltp")
olap = connect("paws_olap")

# Load date dimension
date_df = pd.read_sql("""
    SELECT DISTINCT order_date::date AS full_date
    FROM "Order"
    UNION
    SELECT DISTINCT appointment_date::date FROM Grooming_Appointment
""", oltp)

date_df["full_date"] = pd.to_datetime(date_df["full_date"])

date_df["day"] = date_df["full_date"].dt.day
date_df["month"] = date_df["full_date"].dt.month
date_df["quarter"] = ((date_df["month"] - 1) // 3) + 1
date_df["year"] = date_df["full_date"].dt.year

cur = olap.cursor()
for _, r in date_df.iterrows():
    cur.execute("""
        INSERT INTO Date_Dim (full_date, day, month, quarter, year)
        VALUES (%s,%s,%s,%s,%s)
        ON CONFLICT (full_date) DO NOTHING;
    """, tuple(r))
olap.commit()

# Customer_Dim
cust_df = pd.read_sql("""
    SELECT cid, city, state FROM Customer
""", oltp)

cur = olap.cursor()
for _, r in cust_df.iterrows():
    cur.execute("""
        INSERT INTO Customer_Dim (customer_id_nk, city, state)
        VALUES (%s,%s,%s)
        ON CONFLICT (customer_id_nk) DO NOTHING;
    """, tuple(r))
olap.commit()

# Product_Dim
prod_df = pd.read_sql("""
    SELECT p.product_id, p.product_name, p.category, s.supplier_name
    FROM Product p
    JOIN Supplier s ON p.supplier_id = s.supplier_id
""", oltp)

for _, r in prod_df.iterrows():
    cur.execute("""
        INSERT INTO Product_Dim (product_id_nk, product_name, category, supplier_name)
        VALUES (%s,%s,%s,%s)
        ON CONFLICT (product_id_nk) DO NOTHING;
    """, tuple(r))
olap.commit()

# Channel_Dim
channels = pd.read_sql("""
    SELECT DISTINCT channel FROM "Order"
""", oltp)

for ch in channels["channel"]:
    cur.execute("""
        INSERT INTO Channel_Dim (channel_name)
        VALUES (%s)
        ON CONFLICT (channel_name) DO NOTHING;
    """, (ch,))
olap.commit()

# Staff_Dim, Pet_Dim, Service_Type_Dim
staff_df = pd.read_sql("SELECT staff_id, role FROM Staff", oltp)
for _, r in staff_df.iterrows():
    cur.execute("""
        INSERT INTO Staff_Dim (staff_id_nk, role)
        VALUES (%s,%s)
        ON CONFLICT (staff_id_nk) DO NOTHING;
    """, tuple(r))

pet_df = pd.read_sql("SELECT pet_id, species, breed FROM Pet", oltp)
for _, r in pet_df.iterrows():
    cur.execute("""
        INSERT INTO Pet_Dim (pet_id_nk, species, breed)
        VALUES (%s,%s,%s)
        ON CONFLICT (pet_id_nk) DO NOTHING;
    """, tuple(r))

for t in ["Grooming", "Boarding"]:
    cur.execute("""
        INSERT INTO Service_Type_Dim (service_type)
        VALUES (%s)
        ON CONFLICT (service_type) DO NOTHING;
    """, (t,))

olap.commit()

# Sales fact
sales_df = pd.read_sql("""
    SELECT
        o.order_date::date AS full_date,
        ol.product_id,
        o.cid,
        o.channel,
        ol.quantity,
        ol.quantity * ol.unit_price AS sales_amount
    FROM "Order" o
    JOIN Order_Line ol ON o.oid = ol.oid
""", oltp)

for _, r in sales_df.iterrows():
    cur.execute("""
        INSERT INTO Sales_Fact (
            date_key, product_key, customer_key, channel_key,
            quantity_sold, sales_amount
        )
        SELECT
            d.date_key,
            p.product_key,
            c.customer_key,
            ch.channel_key,
            %s, %s
        FROM Date_Dim d, Product_Dim p, Customer_Dim c, Channel_Dim ch
        WHERE d.full_date = %s
          AND p.product_id_nk = %s
          AND c.customer_id_nk = %s
          AND ch.channel_name = %s;
    """, (
        r.quantity,
        r.sales_amount,
        r.full_date,
        r.product_id,
        r.cid,
        r.channel
    ))

olap.commit()

# Service fact
groom_df = pd.read_sql("""
    SELECT appointment_date::date AS full_date,
           pet_id, staff_id, service_price
    FROM Grooming_Appointment
""", oltp)

for _, r in groom_df.iterrows():
    cur.execute("""
        INSERT INTO Service_Fact (
            date_key, pet_key, staff_key, service_type_key, service_revenue
        )
        SELECT d.date_key, p.pet_key, s.staff_key, st.service_type_key, %s
        FROM Date_Dim d, Pet_Dim p, Staff_Dim s, Service_Type_Dim st
        WHERE d.full_date = %s
          AND p.pet_id_nk = %s
          AND s.staff_id_nk = %s
          AND st.service_type = 'Grooming';
    """, (
        r.service_price,
        r.full_date,
        r.pet_id,
        r.staff_id
    ))

olap.commit()

# Close
cur.close()
oltp.close()
olap.close()
print("ETL completed successfully.")
