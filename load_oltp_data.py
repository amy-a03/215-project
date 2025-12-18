import psycopg2
from faker import Faker
import random
from datetime import datetime, timedelta

fake = Faker()

conn = psycopg2.connect(
    host="215serveramy.postgres.database.azure.com",
    database="paws_oltp",
    user="amyfinal215",
    password="Indeng215finalproject",
    port=5432,
    sslmode="require"
)

cur = conn.cursor()

import re
import random

def short_phone(max_len=20):
    s = re.sub(r"\D", "", fake.phone_number())  # digits only
    if not s:
        s = str(random.randint(2000000000, 9999999999))
    return s[:max_len]

# Customers
customers = []
for _ in range(200):
    customers.append((
        fake.first_name(),
        fake.last_name(),
        short_phone(),
        fake.email(),
        fake.street_address(),
        fake.city(),
        fake.state_abbr(),
        fake.postcode()
    ))

cur.executemany("""
    INSERT INTO Customer
    (first_name, last_name, phone, email, street, city, state, zip)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
""", customers)

conn.commit()

cur.execute("SELECT cid FROM Customer;")
customer_ids = [row[0] for row in cur.fetchall()]

# Suppliers
suppliers = []
for _ in range(20):
    suppliers.append((
        fake.company()[:100],           
        fake.company_email()[:100],    
        short_phone(20)                 
    ))

cur.executemany("""
    INSERT INTO Supplier (supplier_name, contact_email, contact_phone)
    VALUES (%s,%s,%s)
""", suppliers)

conn.commit()

cur.execute("SELECT supplier_id FROM Supplier;")
supplier_ids = [row[0] for row in cur.fetchall()]

# Products + Inventory
products = []
for _ in range(100):
    products.append((
        random.choice(supplier_ids),
        fake.word().capitalize(),
        random.choice(["Food", "Toy", "Accessory", "Health"]),
        round(random.uniform(5, 100), 2)
    ))

cur.executemany("""
    INSERT INTO Product (supplier_id, product_name, category, unit_price)
    VALUES (%s,%s,%s,%s)
""", products)

conn.commit()

cur.execute("SELECT product_id FROM Product;")
product_ids = [row[0] for row in cur.fetchall()]

inventory = []
for pid in product_ids:
    inventory.append((
        pid,
        random.randint(10, 200),
        random.randint(5, 50)
    ))

cur.executemany("""
    INSERT INTO Inventory (product_id, quantity_on_hand, reorder_level)
    VALUES (%s,%s,%s)
""", inventory)

conn.commit()

# Staff
staff = []
for _ in range(25):
    staff.append((
        fake.first_name(),
        fake.last_name(),
        random.choice(["Groomer", "Cashier", "Manager"]),
        round(random.uniform(15, 40), 2)
    ))

cur.executemany("""
    INSERT INTO Staff (first_name, last_name, role, hourly_rate)
    VALUES (%s,%s,%s,%s)
""", staff)

conn.commit()

cur.execute("SELECT staff_id FROM Staff;")
staff_ids = [row[0] for row in cur.fetchall()]

# Pets
pets = []
for _ in range(300):
    pets.append((
        random.choice(customer_ids),
        fake.first_name(),
        random.choice(["Dog", "Cat"]),
        fake.word()
    ))

cur.executemany("""
    INSERT INTO Pet (cid, pet_name, species, breed)
    VALUES (%s,%s,%s,%s)
""", pets)

conn.commit()

cur.execute("SELECT pet_id FROM Pet;")
pet_ids = [row[0] for row in cur.fetchall()]

# Orders + Order Lines
order_ids = []

for _ in range(500):
    cur.execute("""
        INSERT INTO "Order" (cid, order_date, channel)
        VALUES (%s,%s,%s)
        RETURNING oid;
    """, (
        random.choice(customer_ids),
        fake.date_time_between(start_date="-6M", end_date="now"),
        random.choice(["Online", "InStore"])
    ))
    order_ids.append(cur.fetchone()[0])

conn.commit()

order_lines = []
for oid in order_ids:
    for line_num in range(1, random.randint(1, 5)):
        pid = random.choice(product_ids)
        cur.execute("SELECT unit_price FROM Product WHERE product_id = %s;", (pid,))
        price = cur.fetchone()[0]

        order_lines.append((
            oid,
            line_num,
            pid,
            random.randint(1, 4),
            price
        ))

cur.executemany("""
    INSERT INTO Order_Line
    (oid, line_number, product_id, quantity, unit_price)
    VALUES (%s,%s,%s,%s,%s)
""", order_lines)

conn.commit()

# Services
grooming = []
for _ in range(200):
    grooming.append((
        random.choice(pet_ids),
        random.choice(staff_ids),
        fake.date_time_between(start_date="-6M", end_date="now"),
        round(random.uniform(30, 90), 2)
    ))

cur.executemany("""
    INSERT INTO Grooming_Appointment
    (pet_id, staff_id, appointment_date, service_price)
    VALUES (%s,%s,%s,%s)
""", grooming)

boarding = []
for _ in range(150):
    start = fake.date_between(start_date="-6M", end_date="today")
    end = start + timedelta(days=random.randint(1, 7))
    boarding.append((
        random.choice(pet_ids),
        start,
        end,
        random.randint(50, 300)
    ))

cur.executemany("""
    INSERT INTO Boarding_Reservation
    (pet_id, check_in_date, check_out_date, total_price)
    VALUES (%s,%s,%s,%s)
""", boarding)

conn.commit()

# Close connection
cur.close()
conn.close()
print("Synthetic OLTP data loaded successfully.")
