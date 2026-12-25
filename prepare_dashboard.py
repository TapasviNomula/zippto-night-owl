import pandas as pd

LAUNCH = pd.Timestamp("2026-09-28")
START = pd.Timestamp("2026-08-03")

o = pd.read_csv("data/clean/orders_clean.csv", parse_dates=["created_ist"])
stores = pd.read_csv("data/raw/stores.csv")
rider = pd.read_csv("data/raw/cost_rider_by_hour.csv")
users = pd.read_csv("data/raw/experiment_assignment.csv")

o["date"] = o["created_ist"].dt.date
o["hour"] = o["created_ist"].dt.hour
o["week"] = (o["created_ist"] - START).dt.days // 7 + 1
o["hour_band"] = pd.cut(
    o["hour"], bins=[0, 4, 12, 17, 22, 24], right=False,
    labels=["1. Night 00-04", "2. Morning 04-12", "3. Afternoon 12-17",
            "4. Evening 17-22", "5. Late 22-24"]).astype(str)

o = o.merge(rider, on="hour", how="left")
o = o.merge(users[["customer_id", "experiment_group"]], on="customer_id", how="left")

# Night store cost: each store-week (7 nights x Rs 2300) is shared by its night orders
night = (o["hour"] < 4) & (o["created_ist"] >= LAUNCH)
night_orders = o[night].groupby(["store_id", "week"])["order_id"].transform("size")
assert len(o[night].groupby(["store_id", "week"])) == stores["night_enabled"].sum() * 8
o["store_cost"] = 0.0
o.loc[night, "store_cost"] = 7 * 2300.0 / night_orders

o["margin"] = (0.22 * (o["gmv"] - o["discount"]) + o["delivery_fee"]
               - o["rider_cost_per_order"] - 7.0 - o["store_cost"])
o["on_time"] = (o["delivered_minutes"] <= o["promised_minutes"]).astype(int)

keep = ["order_id", "date", "week", "hour_band", "city", "store_id", "customer_id",
        "experiment_group", "gmv", "refund_amount", "store_cost", "margin", "on_time"]
o[keep].round({"margin": 4, "store_cost": 4}).to_csv("dashboard_data.csv.gz", index=False)

print("Rows:", len(o))
since = o[o["created_ist"] >= LAUNCH]
print("Night margin per order:", round(since[since["hour"] < 4]["margin"].mean(), 2))
print("Day margin per order:", round(since[since["hour"] >= 4]["margin"].mean(), 2))
