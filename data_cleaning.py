# Remove Duplicates

import pandas as pd

orders = pd.read_csv("data/raw/orders.csv")

# Count raw rows
raw_count = len(orders)
print("Raw rows:", raw_count)

# Find duplicate rows
duplicate_count = orders.duplicated().sum()
print("Duplicate rows:", duplicate_count)

# Remove duplicate rows
orders = orders.drop_duplicates()

# Count remaining rows
print("Rows after removing duplicates:", len(orders))




# City spelling correction

print("\nCity names before cleaning:")
print(orders["city"].value_counts())

city_mapping = {
    "bengaluru": "Bengaluru",
    "Bangalore": "Bengaluru",
    "BLR": "Bengaluru",
    "mumbai": "Mumbai",
    "Bombay": "Mumbai",
    "gurugram": "Gurugram",
    "Gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "Hyd": "Hyderabad"
}




# Count incorrect city names
city_affected = orders["city"].isin(city_mapping.keys()).sum()

print("\nCity rows affected:", city_affected)

orders["city"] = orders["city"].str.strip()

# Correct city names
orders["city"] = orders["city"].replace(city_mapping)

print("\nCity names after cleaning:")
print(orders["city"].value_counts())

# UTC to IST conversion

utc_mask = orders["source_system"] == "legacy_pos"

print("\nUTC rows after duplicate removal:", utc_mask.sum())

# Create a new timestamp column
orders["created_at_ist"] = pd.NaT

# Convert UTC timestamps to IST
orders.loc[utc_mask, "created_at_ist"] = (
    pd.to_datetime(
        orders.loc[utc_mask, "created_at"],
        utc=True
    )
    .dt.tz_convert("Asia/Kolkata")
    .dt.tz_localize(None)
)

# App timestamps are already in IST
orders.loc[~utc_mask, "created_at_ist"] = (
    pd.to_datetime(
        orders.loc[~utc_mask, "created_at"]
    )
)

print("\nTimestamp conversion completed")

print(
    orders[
        ["source_system", "created_at", "created_at_ist"]
    ].head(10)
)

print(
    "\nMissing timestamps:",
    orders["created_at_ist"].isna().sum()
)

# Extract hour from IST timestamp
orders["hour"] = orders["created_at_ist"].dt.hour

# Classify orders as day or night
orders["hour_band"] = "day"

orders.loc[
    orders["hour"] < 4,
    "hour_band"
] = "night"

print("\nHour band counts:")
print(orders["hour_band"].value_counts())





# Refund handling

refunds = orders[
    orders["status"] == "REFUNDED"
].copy()

print("\nRefund rows:", len(refunds))

# Get original order ID
refunds["original_order_id"] = (
    refunds["order_id"].str.replace(
        r"-R$", "", regex=True
    )
)

# Convert negative GMV into positive refund amount
refunds["refund_amount"] = -refunds["gmv"]

# Combine refunds belonging to the same order
refund_summary = refunds.groupby(
    "original_order_id"
)["refund_amount"].sum()

# Link refunds with original orders
orders["refund_amount"] = (
    orders["order_id"]
    .map(refund_summary)
    .fillna(0)
)

# Calculate Net GMV
orders["net_gmv"] = (
    orders["gmv"] - orders["refund_amount"]
)

print("\nTotal refund amount:",
      refunds["refund_amount"].sum())

print("\nRefund summary:")
print(refund_summary.head())




# Test orders removal

print("\nRows before test order removal:", len(orders))

# Count test orders
test_count = orders["is_test"].sum()

print("Test orders:", test_count)

# Remove test orders
orders = orders[orders["is_test"] == False].copy()

print("Rows after test order removal:", len(orders))

# Verify remaining test orders
print("Remaining test orders:", orders["is_test"].sum())




# Remove remaining duplicate order IDs

print("\nRows before second deduplication:", len(orders))

remaining_duplicates = orders.duplicated(
    subset=["order_id"]
).sum()

print("Remaining duplicates:", remaining_duplicates)

orders = orders.drop_duplicates(
    subset=["order_id"],
    keep="first"
).copy()

print("Rows after second deduplication:", len(orders))





# Recalculate refunds after deduplication

refunds = orders[
    orders["status"] == "REFUNDED"
].copy()

refunds["original_order_id"] = (
    refunds["order_id"].str.replace(
        r"-R$", "", regex=True
    )
)

refunds["refund_amount"] = -refunds["gmv"]

refund_summary = refunds.groupby(
    "original_order_id"
)["refund_amount"].sum()

orders["refund_amount"] = (
    orders["order_id"]
    .map(refund_summary)
    .fillna(0)
)

orders["net_gmv"] = (
    orders["gmv"] - orders["refund_amount"]
)




# Delivered orders filtering

print("\nOrder status before filtering:")
print(orders["status"].value_counts())

cleaned_orders = orders[
    orders["status"] == "DELIVERED"
].copy()

print("\nFinal delivered orders:", len(cleaned_orders))

print("Remaining duplicate IDs:",
      cleaned_orders["order_id"].duplicated().sum())





# Data quality audit report

audit_data = {
    "Issue": [
        "Raw dataset",
        "Exact duplicates",
        "City spelling correction",
        "UTC timestamp conversion",
        "Refund records",
        "Test orders",
        "Hidden duplicates",
        "Final delivered orders"
    ],

    "Rows affected": [
        raw_count,
        duplicate_count,
        city_affected,
        int(utc_mask.sum()),
        len(refunds),
        test_count,
        remaining_duplicates,
        len(cleaned_orders)
    ],

    "Action taken": [
        "Loaded original dataset",
        "Removed exact duplicate rows",
        "Standardized city names",
        "Converted UTC to IST",
        "Linked refunds to original orders",
        "Removed test orders",
        "Removed repeated order IDs",
        "Retained delivered orders only"
    ]
}

audit_report = pd.DataFrame(audit_data)

print("\nData Quality Audit Report:")
print(audit_report.to_string(index=False))

# Save audit report
audit_report.to_csv(
    "reports/data_quality_audit.csv",
    index=False
)

print("\nAudit report saved successfully")




# Final data validation

print("\nFinal Data Validation")

print("Total delivered orders:", len(cleaned_orders))

print("Duplicate order IDs:",
      cleaned_orders["order_id"].duplicated().sum())

print("Remaining test orders:",
      cleaned_orders["is_test"].sum())

print("Missing timestamps:",
      cleaned_orders["created_at_ist"].isna().sum())

print("Unique cities:",
      cleaned_orders["city"].nunique())

print("Order statuses:",
      cleaned_orders["status"].unique())

print("Negative net GMV:",
      (cleaned_orders["net_gmv"] < 0).sum())

print("\nMissing values by column:")
print(cleaned_orders.isna().sum())





# Export cleaned dataset

cleaned_orders.to_csv(
    "data/cleaned/cleaned_orders.csv",
    index=False
)

print("\nCleaned dataset saved successfully!")


