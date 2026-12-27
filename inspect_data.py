import pandas as pd

orders = pd.read_csv("data/raw/orders.csv")

print("Dataset loaded successfully")

print("\nTotal rows:", len(orders))

print("\nTotal columns:", len(orders.columns))

print("\nColumn names:")
print(orders.columns.tolist())

print("\nFirst 5 rows:")
print(orders.head())