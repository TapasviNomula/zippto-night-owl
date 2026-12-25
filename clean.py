import os
import pandas as pd

os.makedirs("data/clean", exist_ok=True)
df = pd.read_csv("data/raw/orders.csv")
log = []

def note(step, affected, rows_after):
    log.append({"step": step, "rows_affected": affected, "rows_after": rows_after})

note("0. Raw data", 0, len(df))

# 1. UTC -> IST (UTC timestamps end with 'Z')
is_utc = df["created_at"].str.endswith("Z")
text = df["created_at"].str.replace("T", " ").str.rstrip("Z")
df["created_ist"] = pd.to_datetime(text, format="%Y-%m-%d %H:%M:%S")
df.loc[is_utc, "created_ist"] += pd.Timedelta(hours=5, minutes=30)
note("1. UTC timestamps converted to IST", int(is_utc.sum()), len(df))

# 2. City spellings
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
fixed = df["city"].str.strip().str.lower().map(city_map)
assert fixed.notna().all(), "Unknown city spelling found"
changed = int((fixed != df["city"]).sum())
df["city"] = fixed
note("2. City spellings fixed", changed, len(df))

# 3. Duplicates (same order_id and status)
before = len(df)
df = df.drop_duplicates(subset=["order_id", "status"])
note("3. Duplicate rows removed", before - len(df), len(df))

# 4. Test orders
before = len(df)
df = df[~df["is_test"]]
note("4. Test orders removed", before - len(df), len(df))

# 5. Refunds are separate negative rows, order_id ends with '-R'
refunds = df[df["status"] == "REFUNDED"].copy()
refunds["order_id"] = refunds["order_id"].str.replace("-R", "", regex=False)
refunds["refund_amount"] = -refunds["gmv"]
refunds = refunds.groupby("order_id", as_index=False)["refund_amount"].sum()
note("5. Refund rows separated", int((df["status"] == "REFUNDED").sum()),
     int((df["status"] != "REFUNDED").sum()))

# 6. Keep delivered orders only
cancelled = int((df["status"] == "CANCELLED").sum())
orders = df[df["status"] == "DELIVERED"].copy()
note("6. Cancelled orders removed", cancelled, len(orders))

# 7. Attach each refund to its original order
unmatched = int((~refunds["order_id"].isin(orders["order_id"])).sum())
orders = orders.merge(refunds, on="order_id", how="left")
orders["refund_amount"] = orders["refund_amount"].fillna(0)

orders.to_csv("data/clean/orders_clean.csv", index=False)
pd.DataFrame(log).to_csv("data_quality_log.csv", index=False)

print(pd.DataFrame(log).to_string(index=False))
print("Refunds without a delivered order:", unmatched)
print("Final delivered orders:", len(orders))
