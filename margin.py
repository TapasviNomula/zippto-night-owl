import pandas as pd

LAUNCH = pd.Timestamp("2026-09-28")

o = pd.read_csv("data/clean/orders_clean.csv", parse_dates=["created_ist"])
o = o[o["created_ist"] >= LAUNCH].copy()
stores = pd.read_csv("data/raw/stores.csv")
rider = pd.read_csv("data/raw/cost_rider_by_hour.csv")

# Hour bands
o["hour"] = o["created_ist"].dt.hour
o["hour_band"] = pd.cut(
    o["hour"], bins=[0, 4, 12, 17, 22, 24], right=False,
    labels=["1. Night 00-04", "2. Morning 04-12", "3. Afternoon 12-17",
            "4. Evening 17-22", "5. Late 22-24"])

# Margin build-up, one column per step
o = o.merge(rider, on="hour", how="left")
o["net_revenue"] = 0.22 * (o["gmv"] - o["discount"]) + o["delivery_fee"]
o["rider_cost"] = o["rider_cost_per_order"]
o["packaging"] = 7.0

# Night store cost: Rs 2300 per night-enabled store per night, including empty nights
nights = (o["created_ist"].max().normalize() - LAUNCH).days + 1
night_stores = stores[stores["night_enabled"]].groupby("city").size()
store_cost_by_city = night_stores * nights * 2300.0

cols = ["gmv", "discount", "delivery_fee", "net_revenue", "rider_cost", "packaging"]

def summarise(keys):
    g = o.groupby(keys, observed=True)
    t = g[cols].sum()
    t.insert(0, "orders", g.size())
    return t

def finish(t, store_cost):
    t["store_cost"] = store_cost
    t["margin"] = t["net_revenue"] - t["rider_cost"] - t["packaging"] - t["store_cost"]
    per_order = t.drop(columns="orders").div(t["orders"], axis=0)
    per_order.insert(0, "orders", t["orders"])
    return per_order.round(2)

band = summarise("hour_band")
cost = pd.Series(0.0, index=band.index)
cost.iloc[0] = store_cost_by_city.sum()
by_band = finish(band, cost)

both = summarise(["city", "hour_band"])
cost = [store_cost_by_city[c] if b.startswith("1.") else 0.0 for c, b in both.index]
by_city_band = finish(both, cost)

print("=== Margin per order by hour band (since launch) ===")
print(by_band.T.to_string())
print("\n=== Margin per order by city and hour band ===")
print(by_city_band["margin"].unstack().to_string())

by_band.to_csv("margin_by_hour_band.csv")
by_city_band.to_csv("margin_by_city_hour_band.csv")
