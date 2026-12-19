"""
Case Study: Customer Analytics and Churn Prediction
---------------------------------------------------
Run:
    pip install numpy pandas scikit-learn matplotlib seaborn joblib
    python case_study_machine_learning.py

This script creates synthetic customer data, performs clustering, regression,
churn classification, hyperparameter tuning, visualizations, and model testing.
"""

import os
import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.cluster import KMeans
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    mean_squared_error,
    accuracy_score,
    classification_report,
    ConfusionMatrixDisplay,
)

# ---------------------------------------------------------------------
# 1. Generate sample customer dataset
# ---------------------------------------------------------------------
np.random.seed(42)

data = pd.DataFrame({
    "Age": np.random.randint(18, 65, 200),
    "time_on_site_min": np.round(np.random.normal(15, 5, 200), 1),
    "past_purchases": np.random.randint(1, 20, 200),
})

# Target 1: Monthly spend (regression)
data["monthly_spend"] = np.round(
    (data["time_on_site_min"] * 8.5) + (data["past_purchases"] * 12)
)

# Target 2: Churn status (binary classification)
data["churned"] = (
    (data["time_on_site_min"] < 12) & (data["past_purchases"] < 6)
).astype(int)

# ---------------------------------------------------------------------
# 2. Data statistics and correlations
# ---------------------------------------------------------------------
print("--- Summary Statistics ---")
print(data.describe().loc[["mean", "50%", "std", "min", "max"]])

print("\n--- Correlation with Monthly Spend ---")
print(data.corr(numeric_only=True)["monthly_spend"])

print("\n--- Correlation with Churned ---")
print(data.corr(numeric_only=True)["churned"])

# ---------------------------------------------------------------------
# 3. Unsupervised Machine Learning: K-Means customer segmentation
# ---------------------------------------------------------------------
kmeans = KMeans(n_clusters=3, random_state=42, n_init=10)
data["customer_segment"] = kmeans.fit_predict(
    data[["time_on_site_min", "monthly_spend"]]
)

print("\n--- Unsupervised Segments Created (0, 1, 2) ---")
print(data[["time_on_site_min", "monthly_spend", "customer_segment"]].head())

# ---------------------------------------------------------------------
# 4. Reinforcement Learning: simple coupon decision simulation
# ---------------------------------------------------------------------
def simulate_coupon_discount(customer_churn_risk):
    """Simulate whether to send a 10% coupon based on churn risk."""
    action = "Send 10% Coupon" if customer_churn_risk == 1 else "No Coupon"
    reward = 1 if action == "Send 10% Coupon" and customer_churn_risk == 1 else 0
    return action, reward


print("\n--- RL Simulation Sample ---")
print("High-risk user -->", simulate_coupon_discount(1))
print("Low-risk user -->", simulate_coupon_discount(0))

# ---------------------------------------------------------------------
# 5. Regression: predict monthly customer spend
# ---------------------------------------------------------------------
features = ["Age", "time_on_site_min", "past_purchases"]

X_reg = data[features]
y_reg = data["monthly_spend"]

X_train_r, X_test_r, y_train_r, y_test_r = train_test_split(
    X_reg, y_reg, test_size=0.2, random_state=42
)

reg_model = LinearRegression()
reg_model.fit(X_train_r, y_train_r)

preds_r = reg_model.predict(X_test_r)
rmse = np.sqrt(mean_squared_error(y_test_r, preds_r))
print(f"\n--- Regression Model RMSE ---: ${rmse:.2f}")

# ---------------------------------------------------------------------
# 6. Classification: predict customer churn using Decision Tree and KNN
# ---------------------------------------------------------------------
X_clf = data[features]
y_clf = data["churned"]

X_train_c, X_test_c, y_train_c, y_test_c = train_test_split(
    X_clf, y_clf, test_size=0.2, random_state=42
)

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train_c)
X_test_scaled = scaler.transform(X_test_c)

# Model 1: Decision Tree
dt_model = DecisionTreeClassifier(random_state=42)
dt_model.fit(X_train_c, y_train_c)
dt_predictions = dt_model.predict(X_test_c)

print(
    f"\n--- Decision Tree Accuracy --- "
    f"{accuracy_score(y_test_c, dt_predictions):.2f}"
)
print(classification_report(y_test_c, dt_predictions, zero_division=0))

# Model 2: K-Nearest Neighbors
knn_model = KNeighborsClassifier(n_neighbors=5)
knn_model.fit(X_train_scaled, y_train_c)
knn_predictions = knn_model.predict(X_test_scaled)

print(f"\n--- KNN Accuracy --- {accuracy_score(y_test_c, knn_predictions):.2f}")
print(classification_report(y_test_c, knn_predictions, zero_division=0))

# ---------------------------------------------------------------------
# 7. Hyperparameter tuning using GridSearchCV
# ---------------------------------------------------------------------
param_grid = {
    "max_depth": [2, 3, 5, None],
    "min_samples_split": [2, 5, 10],
}

grid_search = GridSearchCV(
    DecisionTreeClassifier(random_state=42),
    param_grid,
    cv=5,
)
grid_search.fit(X_train_c, y_train_c)

best_tree = grid_search.best_estimator_
tuned_predictions = best_tree.predict(X_test_c)

print(f"\n--- Decision Tree Params --- {grid_search.best_params_}")
print("\nClassification Report (Tuned Tree) -----")
print(classification_report(y_test_c, tuned_predictions, zero_division=0))

# ---------------------------------------------------------------------
# 8. Save trained models
# ---------------------------------------------------------------------
os.makedirs("models", exist_ok=True)

joblib.dump(best_tree, "churn_model.pkl")
joblib.dump(best_tree, "models/churn_model.pkl")
joblib.dump(reg_model, "models/spend_model.pkl")
joblib.dump(kmeans, "models/kmeans_model.pkl")

print("\nSaved trained models:")
print("- churn_model.pkl")
print("- models/churn_model.pkl")
print("- models/spend_model.pkl")
print("- models/kmeans_model.pkl")

# ---------------------------------------------------------------------
# 9. Visualize results
# ---------------------------------------------------------------------
sns.set_theme(style="whitegrid")
fig, axes = plt.subplots(1, 3, figsize=(19, 6))

sns.scatterplot(
    ax=axes[0],
    data=data,
    x="time_on_site_min",
    y="monthly_spend",
    hue="customer_segment",
    palette="viridis",
    style="customer_segment",
    s=70,
)
axes[0].set_title("Customer Segments (K-Means)")
axes[0].set_xlabel("Time on Site (minutes)")
axes[0].set_ylabel("Monthly Spend ($)")

axes[1].scatter(y_test_r, preds_r, alpha=0.7, edgecolors="k")
axes[1].plot(
    [y_test_r.min(), y_test_r.max()],
    [y_test_r.min(), y_test_r.max()],
    "r--",
    linewidth=2,
)
axes[1].set_title("Actual vs Predicted Monthly Spend")
axes[1].set_xlabel("Actual Monthly Spend ($)")
axes[1].set_ylabel("Predicted Monthly Spend ($)")

ConfusionMatrixDisplay.from_predictions(
    y_test_c,
    tuned_predictions,
    ax=axes[2],
    colorbar=False,
)
axes[2].set_title("Churn Classification - Tuned Decision Tree")

plt.tight_layout()
plt.savefig("customer_analytics_results.png", dpi=150)
plt.show()

# ---------------------------------------------------------------------
# 10. Load saved model and test a new customer
# ---------------------------------------------------------------------
loaded_model = joblib.load("churn_model.pkl")

new_customer = pd.DataFrame({
    "Age": [30],
    "time_on_site_min": [8.2],
    "past_purchases": [2],
})

prediction = loaded_model.predict(new_customer)[0]
probability = loaded_model.predict_proba(new_customer)[0]

print("\n--- Production Model Testing ---")
print("New Customer Profile: Age 30, 8.2 mins on site, 2 past purchases.")
print(
    "Predicted Churn Status:",
    "CHURNED (1)" if prediction == 1 else "RETAINED (0)",
)
print(f"Prediction Probability Class [0, 1]: {probability}")

print("\nCase study completed successfully.")
