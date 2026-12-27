import pandas as pd
import json

# Load cleaned orders
orders = pd.read_csv(
    "data/cleaned/cleaned_orders.csv"
)

# Load cost sheet
with open("data/raw/cost_sheet.json", "r") as file:
    cost_sheet = json.load(file)

# Load rider costs
rider_cost = pd.read_csv(
    "data/raw/cost_rider_by_hour.csv"
)

# Load store details
stores = pd.read_csv("data/raw/stores.csv")

# Extract cost values
goods_margin = cost_sheet["gross_margin_on_goods"]

packaging_cost = cost_sheet["packaging_cost_per_order"]

night_store_cost = cost_sheet[
    "night_store_cost_per_store_per_night_inr"
]

# Display details
print("Total orders:", len(orders))

print("Goods margin:", goods_margin)
print("Packaging cost:", packaging_cost)
print("Night store cost:", night_store_cost)

print("\nRider cost details:")
print(rider_cost.head())

print("\nStore details:")
print(stores.head())





# Calculate net revenue using cost sheet formula

orders["net_revenue"] = (
    goods_margin * (orders["gmv"] - orders["discount"])
    + orders["delivery_fee"]
)

# Calculate refund-adjusted revenue

orders["adjusted_net_revenue"] = (
    goods_margin * (
        orders["net_gmv"] - orders["discount"]
    )
    + orders["delivery_fee"]
)

# Calculate revenue impact of refunds

orders["refund_revenue_impact"] = (
    orders["net_revenue"]
    - orders["adjusted_net_revenue"]
)

# Display sample results

print("\nNet Revenue Calculation:")

print(orders[[
    "order_id",
    "gmv",
    "discount",
    "delivery_fee",
    "refund_amount",
    "net_gmv",
    "net_revenue",
    "adjusted_net_revenue"
]].head())

print("\nTotal net revenue:",
      round(orders["net_revenue"].sum(), 2))

print("Total adjusted net revenue:",
      round(orders["adjusted_net_revenue"].sum(), 2))

print("Revenue impact of refunds:",
      round(orders["refund_revenue_impact"].sum(), 2))





# Hour-wise rider cost calculation

before_merge = len(orders)

orders = orders.merge(
    rider_cost,
    on="hour",
    how="left",
    validate="many_to_one"
)

# Validate merge
assert len(orders) == before_merge

assert orders["rider_cost_per_order"].notna().all()

print("\nRider Cost Calculation:")

print(orders[[
    "order_id",
    "hour",
    "hour_band",
    "rider_cost_per_order"
]].head(10))

print("\nMissing rider costs:",
      orders["rider_cost_per_order"].isna().sum())

print("Total rider cost:",
      orders["rider_cost_per_order"].sum())

print("\nAverage rider cost by hour band:")

print(
    orders.groupby("hour_band")[
        "rider_cost_per_order"
    ].mean()
)







# Packaging cost calculation

orders["packaging_cost"] = packaging_cost

print("\nPackaging Cost Calculation:")

print(orders[[
    "order_id",
    "hour_band",
    "packaging_cost"
]].head())

print("\nTotal packaging cost:",
      orders["packaging_cost"].sum())

print("\nPackaging cost by hour band:")

print(
    orders.groupby("hour_band")[
        "packaging_cost"
    ].sum()
)






# Identify night-enabled stores

night_stores = stores[
    stores["night_enabled"] == True
].copy()

print("\nStore Details:")

print("Total stores:", len(stores))

print("Night-enabled stores:", len(night_stores))

print("Non-night-enabled stores:",
      len(stores) - len(night_stores))

print("\nNight-enabled stores by city:")

print(
    night_stores.groupby("city")["store_id"].nunique()
)

# Calculate daily night operating cost

daily_night_cost = len(night_stores) * night_store_cost

print("\nDaily night operating cost:",
      daily_night_cost)






# Convert timestamp column to datetime

orders["created_at_ist"] = pd.to_datetime(
    orders["created_at_ist"]
)

orders["order_date"] = (
    orders["created_at_ist"].dt.normalize()
)

# Define launch period

launch_date = pd.Timestamp("2026-09-28")

end_date = orders["order_date"].max()

launch_orders = orders[
    orders["order_date"] >= launch_date
].copy()

# Generate all dates since launch

dates = pd.DataFrame({
    "order_date": pd.date_range(
        start=launch_date,
        end=end_date,
        freq="D"
    )
})

print("\nLaunch date:", launch_date)
print("End date:", end_date)
print("Total launch days:", len(dates))

# Create all store-night combinations

store_nights = night_stores[[
    "store_id",
    "city"
]].merge(
    dates,
    how="cross"
)

print("\nTotal store-nights:", len(store_nights))

print(store_nights.head())

# Filter night orders since launch

night_orders = launch_orders[
    launch_orders["hour_band"] == "night"
].copy()

# Count orders per store per night

night_order_counts = (
    night_orders.groupby([
        "store_id",
        "order_date"
    ])
    .size()
    .reset_index(name="night_order_count")
)

print("\nNight order counts:")
print(night_order_counts.head())

# Merge actual orders with all store-nights

store_nights = store_nights.merge(
    night_order_counts,
    on=["store_id", "order_date"],
    how="left",
    validate="one_to_one"
)

# Replace missing counts with zero

store_nights["night_order_count"] = (
    store_nights["night_order_count"]
    .fillna(0)
    .astype(int)
)

# Assign fixed operating cost

store_nights["store_night_cost"] = night_store_cost

# Identify zero-order store-nights

zero_order_nights = store_nights[
    store_nights["night_order_count"] == 0
]

print("\nTotal store-nights:", len(store_nights))

print("Zero-order store-nights:",
      len(zero_order_nights))

print("Total night operating cost:",
      store_nights["store_night_cost"].sum())

print("Cost of zero-order store-nights:",
      zero_order_nights["store_night_cost"].sum())

# Validate all night orders are accounted for

assert (
    store_nights["night_order_count"].sum()
    == len(night_orders)
), "Some night orders are not mapped to enabled stores"

# Save store-night details

store_nights.to_csv(
    "data/cleaned/store_nights.csv",
    index=False
)




# Contribution margin before store cost

launch_orders["margin_before_store_cost"] = (
    launch_orders["net_revenue"]
    - launch_orders["rider_cost_per_order"]
    - launch_orders["packaging_cost"]
)

# Refund-adjusted margin

launch_orders["adjusted_margin_before_store_cost"] = (
    launch_orders["adjusted_net_revenue"]
    - launch_orders["rider_cost_per_order"]
    - launch_orders["packaging_cost"]
)




# Calculate cost allocation per night order

store_nights["cost_per_night_order"] = 0.0

active_mask = store_nights["night_order_count"] > 0

store_nights.loc[
    active_mask, "cost_per_night_order"
] = (
    store_nights.loc[active_mask, "store_night_cost"]
    / store_nights.loc[active_mask, "night_order_count"]
)

# Merge allocation with launch orders

launch_orders = launch_orders.merge(
    store_nights[[
        "store_id",
        "order_date",
        "cost_per_night_order"
    ]],
    on=["store_id", "order_date"],
    how="left",
    validate="many_to_one"
)

# Store cost applies only to night orders

launch_orders["allocated_store_cost"] = 0.0

night_mask = launch_orders["hour_band"] == "night"

assert launch_orders.loc[
    night_mask, "cost_per_night_order"
].notna().all()

launch_orders.loc[
    night_mask, "allocated_store_cost"
] = launch_orders.loc[
    night_mask, "cost_per_night_order"
]


# Order-level contribution margin

launch_orders["contribution_margin"] = (
    launch_orders["margin_before_store_cost"]
    - launch_orders["allocated_store_cost"]
)

launch_orders["adjusted_contribution_margin"] = (
    launch_orders["adjusted_margin_before_store_cost"]
    - launch_orders["allocated_store_cost"]
)



# Unallocated cost from zero-order store-nights

zero_order_cost = store_nights.loc[
    store_nights["night_order_count"] == 0,
    "store_night_cost"
].sum()

# Validate store cost reconciliation

allocated_cost = (
    launch_orders["allocated_store_cost"].sum()
)

total_store_cost = (
    store_nights["store_night_cost"].sum()
)

assert abs(
    allocated_cost + zero_order_cost
    - total_store_cost
) < 0.01

# Day and night contribution margin

margin_summary = launch_orders.groupby(
    "hour_band"
).agg(
    total_orders=("order_id", "count"),
    total_margin=("contribution_margin", "sum"),
    adjusted_margin=(
        "adjusted_contribution_margin", "sum"
    )
)

# Deduct zero-order store costs from night margin

margin_summary.loc[
    "night", "total_margin"
] -= zero_order_cost

margin_summary.loc[
    "night", "adjusted_margin"
] -= zero_order_cost

# Calculate contribution margin per order

margin_summary["margin_per_order"] = (
    margin_summary["total_margin"]
    / margin_summary["total_orders"]
)

margin_summary["adjusted_margin_per_order"] = (
    margin_summary["adjusted_margin"]
    / margin_summary["total_orders"]
)

print("\nContribution Margin Summary:")
print(margin_summary.round(2).to_string())

print("\nAllocated store cost:", allocated_cost)
print("Zero-order store cost:", zero_order_cost)
print("Total store cost:", total_store_cost)





# City-wise unit economics

city_summary = launch_orders.groupby(
    ["city", "hour_band"]
).agg(
    total_orders=("order_id", "count"),
    total_gmv=("gmv", "sum"),
    net_gmv=("net_gmv", "sum"),
    net_revenue=("net_revenue", "sum"),
    total_rider_cost=("rider_cost_per_order", "sum"),
    total_packaging_cost=("packaging_cost", "sum"),
    allocated_store_cost=("allocated_store_cost", "sum"),
    total_margin=("contribution_margin", "sum"),
    adjusted_margin=("adjusted_contribution_margin", "sum")
).reset_index()




# Zero-order store costs by city

city_zero_cost = (
    store_nights[
        store_nights["night_order_count"] == 0
    ]
    .groupby("city")["store_night_cost"]
    .sum()
)

city_summary["zero_order_cost"] = 0.0

city_night_mask = (
    city_summary["hour_band"] == "night"
)

city_summary.loc[
    city_night_mask, "zero_order_cost"
] = (
    city_summary.loc[city_night_mask, "city"]
    .map(city_zero_cost)
    .fillna(0)
)

# Deduct zero-order costs

city_summary["total_margin"] -= (
    city_summary["zero_order_cost"]
)

city_summary["adjusted_margin"] -= (
    city_summary["zero_order_cost"]
)

# Calculate margin per order

city_summary["margin_per_order"] = (
    city_summary["total_margin"]
    / city_summary["total_orders"]
)

city_summary["adjusted_margin_per_order"] = (
    city_summary["adjusted_margin"]
    / city_summary["total_orders"]
)

print("\nCity-wise Unit Economics:")
print(city_summary.round(2).to_string(index=False))



# Rank cities by night contribution margin

night_city_summary = city_summary[
    city_summary["hour_band"] == "night"
].sort_values("margin_per_order")

print("\nNight City Ranking:")

print(night_city_summary[[
    "city",
    "total_orders",
    "total_margin",
    "margin_per_order"
]].round(2).to_string(index=False))

worst_city = night_city_summary.iloc[0]

print("\nWorst performing night city:",
      worst_city["city"])

print("Contribution margin per order:",
      round(worst_city["margin_per_order"], 2))



# Hour-wise unit economics

hour_summary = launch_orders.groupby(
    "hour"
).agg(
    total_orders=("order_id", "count"),
    net_gmv=("net_gmv", "sum"),
    net_revenue=("net_revenue", "sum"),
    rider_cost=("rider_cost_per_order", "sum"),
    packaging_cost=("packaging_cost", "sum"),
    allocated_store_cost=("allocated_store_cost", "sum"),
    total_margin=("contribution_margin", "sum"),
    adjusted_margin=("adjusted_contribution_margin", "sum")
).reindex(range(24), fill_value=0).reset_index()

# Distribute zero-order costs across night hours

hour_summary["zero_order_cost"] = 0.0

hour_summary.loc[
    hour_summary["hour"] < 4,
    "zero_order_cost"
] = zero_order_cost / 4

hour_summary["total_margin"] -= (
    hour_summary["zero_order_cost"]
)

hour_summary["adjusted_margin"] -= (
    hour_summary["zero_order_cost"]
)

# Calculate hourly margin per order

hour_summary["margin_per_order"] = (
    hour_summary["total_margin"]
    / hour_summary["total_orders"].replace(0, float("nan"))
)

print("\nHour-wise Unit Economics:")
print(hour_summary.round(2).to_string(index=False))




# Validate margin reconciliation

overall_margin = margin_summary["total_margin"].sum()

city_margin = city_summary["total_margin"].sum()

hour_margin = hour_summary["total_margin"].sum()

assert abs(overall_margin - city_margin) < 0.01

assert abs(overall_margin - hour_margin) < 0.01

print("\nOverall margin:", round(overall_margin, 2))
print("City margin:", round(city_margin, 2))
print("Hourly margin:", round(hour_margin, 2))

print("Margin reconciliation successful!")







# Export unit economics reports

margin_summary.to_csv(
    "reports/day_night_margin.csv"
)

city_summary.to_csv(
    "reports/city_unit_economics.csv",
    index=False
)

hour_summary.to_csv(
    "reports/hourly_unit_economics.csv",
    index=False
)

night_city_summary.to_csv(
    "reports/night_city_ranking.csv",
    index=False
)

store_nights.to_csv(
    "data/cleaned/store_nights.csv",
    index=False
)

launch_orders.to_csv(
    "data/cleaned/orders_with_economics.csv",
    index=False
)

print("\nAll unit economics reports saved!")





# Final unit economics validation

import numpy as np

assert launch_orders["order_id"].is_unique

assert launch_orders[
    "rider_cost_per_order"
].notna().all()

assert np.isclose(
    launch_orders["allocated_store_cost"].sum()
    + zero_order_cost,
    store_nights["store_night_cost"].sum(),
    rtol=0,
    atol=0.01
)

assert city_summary["total_orders"].sum() == len(
    launch_orders
)

assert hour_summary["total_orders"].sum() == len(
    launch_orders
)

# Validate both margin calculations

for column in ["total_margin", "adjusted_margin"]:

    assert np.isclose(
        margin_summary[column].sum(),
        city_summary[column].sum(),
        rtol=0,
        atol=0.01
    )

    assert np.isclose(
        margin_summary[column].sum(),
        hour_summary[column].sum(),
        rtol=0,
        atol=0.01
    )

print("\nAll M2 validations passed!")
print("M2 - Unit Economics Completed!")