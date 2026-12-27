
import pandas as pd
import numpy as np
from scipy import stats
from pathlib import Path

# ==========================================
# M4 - A/B EXPERIMENT ANALYSIS
# Zippto Night Owl
# ==========================================

REPORT_DIR = Path("reports")
REPORT_DIR.mkdir(exist_ok=True)

LAUNCH_DATE = pd.Timestamp("2026-09-28")

CONTROL = "control"
TREATMENT = "free_delivery"

ALPHA = 0.05


# ==========================================
# A. LOAD DATA
# ==========================================

experiment = pd.read_csv(
    "data/raw/experiment_assignment.csv"
)

orders = pd.read_csv(
    "data/cleaned/cleaned_orders.csv"
)

economics = pd.read_csv(
    "data/cleaned/orders_with_economics.csv"
)

store_nights = pd.read_csv(
    "data/cleaned/store_nights.csv"
)

orders["created_at_ist"] = pd.to_datetime(
    orders["created_at_ist"]
)

economics["created_at_ist"] = pd.to_datetime(
    economics["created_at_ist"]
)

experiment["assigned_at"] = pd.to_datetime(
    experiment["assigned_at"]
)

store_nights["order_date"] = pd.to_datetime(
    store_nights["order_date"]
)

print("\n===== A. DATA LOADING =====")

print("Assigned customers:", len(experiment))
print("Cleaned orders:", len(orders))
print("Economics records:", len(economics))

# Data validation
assert experiment["customer_id"].is_unique
assert experiment["customer_id"].notna().all()
assert experiment["experiment_group"].notna().all()
assert orders["order_id"].is_unique
assert economics["order_id"].is_unique

assert set(experiment["experiment_group"]) == {
    CONTROL, TREATMENT
}

assert experiment["assigned_at"].eq(LAUNCH_DATE).all()


# ==========================================
# B. RANDOMIZATION AND GROUP BALANCE
# ==========================================

group_balance = (
    experiment.groupby("experiment_group")
    .size()
    .reset_index(name="assigned_users")
)

group_balance["percentage"] = (
    group_balance["assigned_users"]
    / len(experiment) * 100
)

print("\n===== B. GROUP BALANCE =====")
print(group_balance.round(4))

# Sample Ratio Mismatch test
# Assumption: intended allocation is 50:50

observed = group_balance["assigned_users"].to_numpy()

expected = np.repeat(
    observed.sum() / 2,
    2
)

chi_square, srm_pvalue = stats.chisquare(
    observed,
    expected
)

print("SRM Chi-square:", round(chi_square, 4))
print("SRM P-value:", round(srm_pvalue, 6))

if srm_pvalue < ALPHA:
    print("WARNING: Possible allocation mismatch")
else:
    print("No significant allocation mismatch detected")


# Pre-experiment order behaviour check

pre_orders = orders[
    orders["created_at_ist"] < LAUNCH_DATE
].copy()

pre_counts = (
    pre_orders.groupby("customer_id")
    .size()
    .reset_index(name="pre_experiment_orders")
)

baseline = experiment.merge(
    pre_counts,
    on="customer_id",
    how="left"
)

baseline["pre_experiment_orders"] = (
    baseline["pre_experiment_orders"].fillna(0)
)

baseline_summary = (
    baseline.groupby("experiment_group")
    .agg(
        assigned_users=("customer_id", "count"),
        avg_pre_orders=("pre_experiment_orders", "mean")
    )
    .reset_index()
)

print("\nPre-experiment balance:")
print(baseline_summary.round(4))


# ==========================================
# C. CONVERSION RATE
# ==========================================

night_orders = orders[
    (orders["created_at_ist"] >= LAUNCH_DATE)
    & (orders["created_at_ist"].dt.hour < 4)
].copy()

# Attach experiment assignment

night_orders = night_orders.merge(
    experiment[
        ["customer_id", "experiment_group"]
    ],
    on="customer_id",
    how="inner",
    validate="many_to_one"
)

customer_metrics = (
    night_orders.groupby("customer_id")
    .agg(
        night_orders=("order_id", "count"),
        total_gmv=("gmv", "sum")
    )
    .reset_index()
)

# Include customers who placed zero orders

experiment_users = experiment.merge(
    customer_metrics,
    on="customer_id",
    how="left",
    validate="one_to_one"
)

experiment_users[
    ["night_orders", "total_gmv"]
] = experiment_users[
    ["night_orders", "total_gmv"]
].fillna(0)

experiment_users["night_orders"] = (
    experiment_users["night_orders"].astype(int)
)

experiment_users["converted"] = (
    experiment_users["night_orders"] > 0
).astype(int)

summary = (
    experiment_users.groupby("experiment_group")
    .agg(
        assigned_users=("customer_id", "count"),
        converted_users=("converted", "sum"),
        total_night_orders=("night_orders", "sum"),
        total_gmv=("total_gmv", "sum")
    )
)

summary["conversion_rate_pct"] = (
    summary["converted_users"]
    / summary["assigned_users"] * 100
)

print("\n===== C. CONVERSION RATE =====")

print(summary[
    [
        "assigned_users",
        "converted_users",
        "conversion_rate_pct"
    ]
].round(4))


# ==========================================
# D. ORDER FREQUENCY AND Q12
# ==========================================

summary["night_orders_per_user"] = (
    summary["total_night_orders"]
    / summary["assigned_users"]
)

def relative_lift(treatment, control):
    if control == 0:
        return np.nan

    return (treatment - control) / control * 100


control_frequency = summary.loc[
    CONTROL, "night_orders_per_user"
]

treatment_frequency = summary.loc[
    TREATMENT, "night_orders_per_user"
]

frequency_lift = relative_lift(
    treatment_frequency,
    control_frequency
)

conversion_lift = relative_lift(
    summary.loc[TREATMENT, "conversion_rate_pct"],
    summary.loc[CONTROL, "conversion_rate_pct"]
)

conversion_difference = (
    summary.loc[TREATMENT, "conversion_rate_pct"]
    - summary.loc[CONTROL, "conversion_rate_pct"]
)

print("\n===== D. ORDER FREQUENCY / Q12 =====")

print("Control orders per user:",
      round(control_frequency, 4))

print("Free delivery orders per user:",
      round(treatment_frequency, 4))

print("Order frequency lift (%):",
      round(frequency_lift, 4))

print("Conversion relative lift (%):",
      round(conversion_lift, 4))

print("Conversion difference (percentage points):",
      round(conversion_difference, 4))


# ==========================================
# E. AVERAGE ORDER VALUE
# ==========================================

summary["average_order_value"] = (
    summary["total_gmv"]
    / summary["total_night_orders"].replace(0, np.nan)
)

aov_lift = relative_lift(
    summary.loc[TREATMENT, "average_order_value"],
    summary.loc[CONTROL, "average_order_value"]
)

print("\n===== E. AVERAGE ORDER VALUE =====")

print(summary["average_order_value"].round(2))
print("AOV lift (%):", round(aov_lift, 4))


# ==========================================
# F. CONTRIBUTION MARGIN ANALYSIS
# ==========================================

night_economics = economics[
    (economics["created_at_ist"] >= LAUNCH_DATE)
    & (economics["created_at_ist"].dt.hour < 4)
].copy()

night_economics = night_economics.merge(
    experiment[
        ["customer_id", "experiment_group"]
    ],
    on="customer_id",
    how="inner",
    validate="many_to_one"
)

margin_by_group = (
    night_economics.groupby("experiment_group")
    ["contribution_margin"]
    .sum()
    .reindex(summary.index, fill_value=0)
)

# Store nights with no orders
zero_order_nights = store_nights[
    (store_nights["order_date"] >= LAUNCH_DATE)
    & (store_nights["night_order_count"] == 0)
]

zero_order_cost = (
    zero_order_nights["store_night_cost"].sum()
)

# Reporting assumption:
# Allocate zero-order store costs proportionally
# to the number of assigned users in each group.

summary["allocated_zero_order_cost"] = (
    zero_order_cost
    * summary["assigned_users"]
    / summary["assigned_users"].sum()
)

summary["total_contribution_margin"] = (
    margin_by_group
    - summary["allocated_zero_order_cost"]
)

summary["margin_per_order"] = (
    summary["total_contribution_margin"]
    / summary["total_night_orders"].replace(0, np.nan)
)

summary["margin_per_assigned_user"] = (
    summary["total_contribution_margin"]
    / summary["assigned_users"]
)

# Build customer-level margin for statistical testing

customer_margin = (
    night_economics.groupby("customer_id")
    ["contribution_margin"]
    .sum()
    .reset_index(name="customer_margin")
)

experiment_users = experiment_users.merge(
    customer_margin,
    on="customer_id",
    how="left",
    validate="one_to_one"
)

experiment_users["customer_margin"] = (
    experiment_users["customer_margin"].fillna(0)
)

experiment_users["customer_margin"] -= (
    zero_order_cost / len(experiment_users)
)

margin_difference = (
    summary.loc[TREATMENT, "margin_per_assigned_user"]
    - summary.loc[CONTROL, "margin_per_assigned_user"]
)

print("\n===== F. CONTRIBUTION MARGIN =====")

print(summary[
    [
        "total_contribution_margin",
        "margin_per_order",
        "margin_per_assigned_user"
    ]
].round(4))

print("Zero-order store cost:", zero_order_cost)

print("Margin difference per assigned user:",
      round(margin_difference, 4))


# ==========================================
# G. STATISTICAL SIGNIFICANCE
# ==========================================

control_users = experiment_users[
    experiment_users["experiment_group"] == CONTROL
]

treatment_users = experiment_users[
    experiment_users["experiment_group"] == TREATMENT
]

# Conversion rate: two-proportion Z-test

n_control = len(control_users)
n_treatment = len(treatment_users)

converted_control = control_users["converted"].sum()
converted_treatment = treatment_users["converted"].sum()

p_control = converted_control / n_control
p_treatment = converted_treatment / n_treatment

pooled_p = (
    (converted_control + converted_treatment)
    / (n_control + n_treatment)
)

pooled_se = np.sqrt(
    pooled_p * (1 - pooled_p)
    * (1 / n_control + 1 / n_treatment)
)

if pooled_se > 0:
    z_stat = (
        p_treatment - p_control
    ) / pooled_se

    conversion_pvalue = (
        2 * stats.norm.sf(abs(z_stat))
    )
else:
    z_stat = 0
    conversion_pvalue = 1.0


# Order frequency: Welch's independent t-test

frequency_test = stats.ttest_ind(
    treatment_users["night_orders"],
    control_users["night_orders"],
    equal_var=False
)

# Margin per assigned user: Welch's t-test

margin_test = stats.ttest_ind(
    treatment_users["customer_margin"],
    control_users["customer_margin"],
    equal_var=False
)

print("\n===== G. SIGNIFICANCE TESTING =====")

print("Conversion P-value:",
      round(conversion_pvalue, 8))

print("Frequency P-value:",
      round(frequency_test.pvalue, 8))

print("Margin P-value:",
      round(margin_test.pvalue, 8))


# ==========================================
# H. 95% CONFIDENCE INTERVALS
# ==========================================

def welch_confidence_interval(treatment, control):

    treatment = np.asarray(treatment, dtype=float)
    control = np.asarray(control, dtype=float)

    n1 = len(treatment)
    n2 = len(control)

    difference = (
        treatment.mean() - control.mean()
    )

    v1 = treatment.var(ddof=1) / n1
    v2 = control.var(ddof=1) / n2

    se = np.sqrt(v1 + v2)

    if se == 0:
        return difference, difference, difference

    df = (v1 + v2) ** 2 / (
        v1 ** 2 / (n1 - 1)
        + v2 ** 2 / (n2 - 1)
    )

    critical = stats.t.ppf(0.975, df)

    lower = difference - critical * se
    upper = difference + critical * se

    return difference, lower, upper


frequency_diff, frequency_lower, frequency_upper = (
    welch_confidence_interval(
        treatment_users["night_orders"],
        control_users["night_orders"]
    )
)

margin_diff, margin_lower, margin_upper = (
    welch_confidence_interval(
        treatment_users["customer_margin"],
        control_users["customer_margin"]
    )
)

# Conversion rate difference confidence interval

conversion_se = np.sqrt(
    p_treatment * (1 - p_treatment) / n_treatment
    + p_control * (1 - p_control) / n_control
)

conversion_diff = p_treatment - p_control

conversion_lower = (
    conversion_diff - 1.96 * conversion_se
) * 100

conversion_upper = (
    conversion_diff + 1.96 * conversion_se
) * 100

statistical_results = pd.DataFrame([
    {
        "metric": "conversion_percentage_points",
        "difference": conversion_diff * 100,
        "ci_lower": conversion_lower,
        "ci_upper": conversion_upper,
        "p_value": conversion_pvalue
    },
    {
        "metric": "night_orders_per_user",
        "difference": frequency_diff,
        "ci_lower": frequency_lower,
        "ci_upper": frequency_upper,
        "p_value": frequency_test.pvalue
    },
    {
        "metric": "margin_per_assigned_user",
        "difference": margin_diff,
        "ci_lower": margin_lower,
        "ci_upper": margin_upper,
        "p_value": margin_test.pvalue
    }
])

statistical_results["significant"] = (
    statistical_results["p_value"] < ALPHA
)

print("\n===== H. CONFIDENCE INTERVALS =====")
print(statistical_results.round(6))


# ==========================================
# I. NOVELTY EFFECT ANALYSIS
# ==========================================

night_orders["experiment_week"] = (
    (
        night_orders["created_at_ist"].dt.normalize()
        - LAUNCH_DATE
    ).dt.days // 7 + 1
)

# Include weeks with zero orders

last_date = orders["created_at_ist"].max().normalize()

number_of_weeks = (
    (last_date - LAUNCH_DATE).days // 7 + 1
)

weekly_index = pd.MultiIndex.from_product(
    [
        range(1, number_of_weeks + 1),
        [CONTROL, TREATMENT]
    ],
    names=["experiment_week", "experiment_group"]
)

weekly = (
    night_orders.groupby(
        ["experiment_week", "experiment_group"]
    )
    .agg(
        total_orders=("order_id", "count"),
        active_users=("customer_id", "nunique"),
        total_gmv=("gmv", "sum")
    )
    .reindex(weekly_index, fill_value=0)
    .reset_index()
)

assigned_counts = (
    experiment.groupby("experiment_group")
    ["customer_id"].count()
)

weekly["assigned_users"] = (
    weekly["experiment_group"].map(assigned_counts)
)

weekly["orders_per_user"] = (
    weekly["total_orders"]
    / weekly["assigned_users"]
)

weekly["conversion_rate_pct"] = (
    weekly["active_users"]
    / weekly["assigned_users"] * 100
)

weekly_lift = weekly.pivot(
    index="experiment_week",
    columns="experiment_group",
    values="orders_per_user"
)

weekly_lift["relative_lift_pct"] = (
    (
        weekly_lift[TREATMENT]
        - weekly_lift[CONTROL]
    )
    / weekly_lift[CONTROL].replace(0, np.nan)
    * 100
)

weekly_lift["absolute_lift"] = (
    weekly_lift[TREATMENT]
    - weekly_lift[CONTROL]
)

# Flag incomplete final week

weekly_lift["complete_week"] = [
    LAUNCH_DATE + pd.Timedelta(days=w * 7 - 1)
    <= last_date
    for w in weekly_lift.index
]

print("\n===== I. NOVELTY EFFECT =====")
print(weekly_lift.round(4))

complete_weeks = weekly_lift[
    weekly_lift["complete_week"]
]

if len(complete_weeks) >= 4:

    early_lift = (
        complete_weeks["absolute_lift"].iloc[:2].mean()
    )

    late_lift = (
        complete_weeks["absolute_lift"].iloc[-2:].mean()
    )

    print("First two weeks average absolute lift:",
          round(early_lift, 4))

    print("Last two weeks average absolute lift:",
          round(late_lift, 4))

    if early_lift > 0 and late_lift < early_lift:
        print("Possible novelty effect: lift declined")
    else:
        print("No clear descriptive novelty decline")

else:
    print("Insufficient complete weeks for comparison")


# ==========================================
# J. BUSINESS RECOMMENDATION AND EXPORT
# ==========================================

print("\n===== J. BUSINESS RECOMMENDATION =====")

if frequency_lower > 0 and margin_lower > 0:

    recommendation = (
        "Positive order and margin impact detected. "
        "Consider a controlled rollout."
    )

elif frequency_lower > 0 and margin_upper < 0:

    recommendation = (
        "Orders increased but margin declined. "
        "Avoid broad rollout; redesign the offer."
    )

else:

    recommendation = (
        "Evidence is inconclusive for profitable rollout. "
        "Investigate further before scaling."
    )

print(recommendation)


# Q12 business answer

q12_answer = pd.DataFrame([
    {
        "question_id": "Q12",
        "metric": "Control night orders per user",
        "answer": control_frequency,
        "unit": "orders/user"
    },
    {
        "question_id": "Q12",
        "metric": "Free delivery night orders per user",
        "answer": treatment_frequency,
        "unit": "orders/user"
    },
    {
        "question_id": "Q12",
        "metric": "Experiment relative lift",
        "answer": frequency_lift,
        "unit": "percentage"
    }
])


# Final validations

assert len(experiment_users) == len(experiment)

assert summary["assigned_users"].sum() == len(experiment)

assert summary["total_night_orders"].sum() == len(night_orders)

assert summary["conversion_rate_pct"].between(0, 100).all()

assert np.isclose(
    summary["allocated_zero_order_cost"].sum(),
    zero_order_cost
)

assert np.isclose(
    summary["total_contribution_margin"].sum(),
    experiment_users["customer_margin"].sum()
)

assert np.isclose(
    weekly["total_orders"].sum(),
    len(night_orders)
)


# Export all reports

group_balance.to_csv(
    REPORT_DIR / "experiment_group_balance.csv",
    index=False
)

baseline_summary.to_csv(
    REPORT_DIR / "experiment_baseline.csv",
    index=False
)

summary.round(6).reset_index().to_csv(
    REPORT_DIR / "experiment_summary.csv",
    index=False
)

statistical_results.to_csv(
    REPORT_DIR / "experiment_statistical_tests.csv",
    index=False
)

weekly.to_csv(
    REPORT_DIR / "experiment_weekly_metrics.csv",
    index=False
)

weekly_lift.reset_index().to_csv(
    REPORT_DIR / "experiment_novelty.csv",
    index=False
)

q12_answer.to_csv(
    REPORT_DIR / "experiment_q12_answer.csv",
    index=False
)

experiment_users.to_csv(
    "data/cleaned/experiment_user_metrics.csv",
    index=False
)

with open(
    REPORT_DIR / "experiment_recommendation.txt",
    "w",
    encoding="utf-8"
) as file:

    file.write(recommendation + "\n")

    file.write(
        f"\nFrequency lift: {frequency_lift:.4f}%"
    )

    file.write(
        f"\nMargin difference per user: "
        f"{margin_difference:.4f} INR"
    )

    file.write(
        "\nAssumptions: 50:50 intended allocation; "
        "zero-order store costs allocated equally "
        "per assigned user; post-launch observation "
        "through the end of the dataset."
    )

print("\n===== FINAL EXPERIMENT SUMMARY =====")
print(summary.round(4).to_string())

print("\nAll final validations passed.")
print("Experiment reports exported successfully.")
