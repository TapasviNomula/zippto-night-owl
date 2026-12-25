import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    return pd.read_csv("dashboard_data.csv.gz")

data = load()

st.title("Zippto Night Owl: are late-night orders making money?")
st.caption("Cleaned, delivered orders. Times in IST. Launch = week 9 (28 Sep 2026). "
           "Margin includes rider, packaging and night store cost.")

# ---------- Summary for the CFO (fixed: all orders since launch) ----------
since = data[data["week"] >= 9]
night = since[since["hour_band"].str.startswith("1.")]
day = since[~since["hour_band"].str.startswith("1.")]

st.error(f"Night delivery loses money today: Rs {night['margin'].mean():.2f} per order, "
         f"Rs {-night['margin'].sum() / 1e5:.2f} lakh in 8 weeks. Stop free delivery and "
         "fix the store cost in Gurugram and Hyderabad.")

a, b, c = st.columns(3)
a.metric("Night margin per order", f"Rs {night['margin'].mean():.2f}")
b.metric("Day margin per order", f"Rs {day['margin'].mean():.2f}")
c.metric("Night margin before store cost",
         f"Rs {(night['margin'] + night['store_cost']).mean():.2f}")

left, right = st.columns(2)

# What if every night order paid the fee, as the control group does?
rows = []
for city_name, part in night.groupby("city"):
    control = part[part["experiment_group"] == "control"]
    before_store = (control["margin"] + control["store_cost"]).mean()
    rows.append({"city": city_name, "Today": part["margin"].mean(),
                 "If all pay the fee (estimate)": before_store - part["store_cost"].mean()})
left.plotly_chart(px.bar(pd.DataFrame(rows).round(2), x="city",
                         y=["Today", "If all pay the fee (estimate)"], barmode="group",
                         title="Night margin per order by city (Rs)"))

lift = pd.read_csv("experiment_weekly.csv")
right.plotly_chart(px.line(lift, x="week", y="lift_pct", markers=True,
                           title="Free delivery: lift in night orders faded to zero (%)"))
st.caption("The estimate assumes customers who pay the fee behave like the control group.")

st.header("Explore the data (use the filters on the left)")

# ---------- Filters ----------
def pick(label, column, default=None):
    options = sorted(data[column].dropna().unique())
    return st.sidebar.multiselect(label, options, default=default or options)

cities = pick("City", "city")
bands = pick("Hour band (IST)", "hour_band")
weeks = pick("Week (9 to 16 = since launch)", "week", default=list(range(9, 17)))
groups = pick("Experiment group", "experiment_group")

df = data[data["city"].isin(cities) & data["hour_band"].isin(bands)
          & data["week"].isin(weeks) & data["experiment_group"].isin(groups)]

if df.empty:
    st.warning("No orders for these filters.")
    st.stop()

# ---------- Metrics ----------
def metrics(d):
    per_customer = d.groupby("customer_id").size()
    return {
        "Orders": len(d),
        "GMV (Rs)": d["gmv"].sum(),
        "Net GMV (Rs)": d["gmv"].sum() - d["refund_amount"].sum(),
        "AOV (Rs)": d["gmv"].mean(),
        "Margin per order (Rs)": d["margin"].mean(),
        "Repeat rate (%)": 100 * (per_customer >= 2).mean(),
        "On-time (%)": 100 * d["on_time"].mean(),
    }

def table(column):
    rows = [{column: key, **metrics(part)} for key, part in df.groupby(column)]
    return pd.DataFrame(rows).round(2)

total = metrics(df)
names = ["Orders", "GMV (Rs)", "AOV (Rs)", "Margin per order (Rs)",
         "Repeat rate (%)", "On-time (%)"]
for box, name in zip(st.columns(len(names)), names):
    value = total[name]
    if name == "Orders":
        text = f"{value:,.0f}"
    elif name == "GMV (Rs)":
        text = f"{value / 1e7:,.2f} Cr"
    else:
        text = f"{value:,.2f}"
    box.metric(name, text)

# ---------- Charts ----------
choice = st.selectbox("Metric to chart", list(total.keys()), index=4)

left, right = st.columns(2)
left.plotly_chart(px.bar(table("hour_band"), x="hour_band", y=choice,
                         title=f"{choice} by hour band"))
right.plotly_chart(px.bar(table("city"), x="city", y=choice,
                          title=f"{choice} by city"))

weekly = []
for (week, group), part in df.groupby(["week", "experiment_group"]):
    weekly.append({"week": week, "group": group, choice: metrics(part)[choice]})
st.plotly_chart(px.line(pd.DataFrame(weekly), x="week", y=choice, color="group",
                        markers=True, title=f"{choice} by week and experiment group"))

# ---------- Drill-down: city -> store -> day -> orders ----------
st.header("Drill-down")
st.subheader("1. Cities")
st.dataframe(table("city"), hide_index=True)

city = st.selectbox("Choose a city", sorted(df["city"].unique()))
df = df[df["city"] == city]
st.subheader(f"2. Stores in {city}")
st.dataframe(table("store_id"), hide_index=True)

store = st.selectbox("Choose a store", sorted(df["store_id"].unique()))
df = df[df["store_id"] == store]
st.subheader(f"3. Days for {store}")
st.dataframe(table("date"), hide_index=True)

day = st.selectbox("Choose a day", sorted(df["date"].unique()))
st.subheader(f"4. Orders on {day}")
st.dataframe(df[df["date"] == day].drop(columns="customer_id"), hide_index=True)
