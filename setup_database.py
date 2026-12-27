import duckdb

# Create database and establish connection

con = duckdb.connect("data/zippto.duckdb")

print("Database connected successfully!")

# Test database connection

result = con.execute(
    "SELECT current_database();"
).fetchall()

print("Current database:", result)

# Display available tables

print("\nAvailable tables:")

print(con.execute("SHOW TABLES;").fetchall())

# Close database connection

con.close()





import duckdb

# Connect to database

con = duckdb.connect("data/zippto.duckdb")

# Table names and CSV file paths

tables = {
    "raw_orders": "data/raw/orders.csv",

    "cleaned_orders":
        "data/cleaned/cleaned_orders.csv",

    "orders_with_economics":
        "data/cleaned/orders_with_economics.csv",

    "store_nights":
        "data/cleaned/store_nights.csv",

    "stores": "data/raw/stores.csv",

    "rider_costs":
        "data/raw/cost_rider_by_hour.csv",

    "data_quality_audit":
        "reports/data_quality_audit.csv"
}

# Import CSV files into SQL tables

for table_name, file_path in tables.items():

    con.execute(f"""
        CREATE OR REPLACE TABLE {table_name} AS
        SELECT *
        FROM read_csv_auto('{file_path}');
    """)

    count = con.execute(f"""
        SELECT COUNT(*)
        FROM {table_name};
    """).fetchone()[0]

    print(f"{table_name}: {count} rows imported")

# Display all tables

print("\nAvailable Tables:")

print(con.execute("SHOW TABLES;").df())

con.close()

print("\nDatabase setup completed!")