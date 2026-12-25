import numpy as np
import pandas as pd
from scipy import stats

LAUNCH = pd.Timestamp("2026-09-28")

o = pd.read_csv("data/clean/orders_clean.csv", parse_dates=["created_ist"])
users = pd.read_csv("data/raw/experiment_assignment.csv")
users = users.merge(pd.read_csv("data/raw/customers.csv"), on="customer_id", how="left")
rider = pd.read_csv("data/raw/cost_rider_by_hour.csv")

o["hour"] = o["created_ist"].dt.hour
o["night"] = o["hour"] < 4
o = o.merge(rider, on="hour", how="left")
# Margin before the fixed night store cost (that cost does not change with the group)
o["margin"] = (0.22 * (o["gmv"] - o["discount"]) + o["delivery_fee"]
               - o["rider_cost_per_order"] - 7.0)

pre = o[o["created_ist"] < LAUNCH]
post = o[o["created_ist"] >= LAUNCH]

# One row per assigned user (users with no orders get 0)
def per_user(data, column, how):
    return users["customer_id"].map(data.groupby("customer_id")[column].agg(how)).fillna(0)

users["pre_orders"] = per_user(pre, "gmv", "size")
users["pre_gmv"] = per_user(pre, "gmv", "sum")
users["night_orders"] = per_user(post[post["night"]], "gmv", "size")
users["converted"] = (users["night_orders"] > 0).astype(int)
users["night_margin"] = per_user(post[post["night"]], "margin", "sum")
users["day_orders"] = per_user(post[~post["night"]], "gmv", "size")
users["total_margin"] = per_user(post, "margin", "sum")

free = users[users["experiment_group"] == "free_delivery"]
ctrl = users[users["experiment_group"] == "control"]

print("=== 1. Randomisation check ===")
n = [len(ctrl), len(free)]
print("Users: control", n[0], " free", n[1], " 50/50 split p =", round(stats.chisquare(n).pvalue, 3))
for col in ["pre_orders", "pre_gmv"]:
    p = stats.ttest_ind(free[col], ctrl[col], equal_var=False).pvalue
    print(f"{col}: control {ctrl[col].mean():.3f}  free {free[col].mean():.3f}  p = {p:.3f}")
table = pd.crosstab(users["city"], users["experiment_group"])
print("City balance p =", round(stats.chi2_contingency(table).pvalue, 3))

results = []
def add(metric, c, f, diff, se):
    p = 2 * stats.norm.sf(abs(diff / se))
    results.append({"metric": metric, "control": round(c, 4), "free": round(f, 4),
                    "diff": round(diff, 4), "lift_pct": round(100 * diff / abs(c), 2),
                    "ci_low": round(diff - 1.96 * se, 4), "ci_high": round(diff + 1.96 * se, 4),
                    "p_value": float(f"{p:.3g}")})

def compare_users(metric, col):
    c, f = ctrl[col], free[col]
    se = np.sqrt(c.var() / len(c) + f.var() / len(f))
    add(metric, c.mean(), f.mean(), f.mean() - c.mean(), se)

# For per-order metrics the user is the unit of randomisation, so use the delta method
def compare_orders(metric, col):
    night = post[post["night"]]
    stat = []
    for group in (ctrl, free):
        total = per_user(night, col, "sum")[group.index]
        count = group["night_orders"]
        ratio = total.sum() / count.sum()
        var = (total - ratio * count).var() / (len(group) * count.mean() ** 2)
        stat.append((ratio, var))
    (c, vc), (f, vf) = stat
    add(metric, c, f, f - c, np.sqrt(vc + vf))

compare_users("Conversion (share with a night order)", "converted")
compare_users("Night orders per user", "night_orders")
compare_orders("Night AOV (Rs)", "gmv")
compare_orders("Night margin per order (Rs)", "margin")
compare_users("Night margin per user (Rs)", "night_margin")
compare_users("Day orders per user", "day_orders")
compare_users("Total margin per user (Rs)", "total_margin")

results = pd.DataFrame(results)
print("\n=== 2. Effects since launch (free minus control, 95% CI) ===")
print(results.to_string(index=False))
results.to_csv("experiment_results.csv", index=False)

print("\n=== 3. Novelty check: night orders per user by week ===")
night = post[post["night"]].merge(users[["customer_id", "experiment_group"]], on="customer_id")
week = (night["created_ist"] - LAUNCH).dt.days // 7 + 1
weekly = night.groupby([week, "experiment_group"]).size().unstack()
weekly["control"] /= len(ctrl)
weekly["free_delivery"] /= len(free)
weekly["lift_pct"] = 100 * (weekly["free_delivery"] / weekly["control"] - 1)
weekly.index.name = "week"
print(weekly.round(4).to_string())
weekly.to_csv("experiment_weekly.csv")
