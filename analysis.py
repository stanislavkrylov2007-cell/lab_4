"""Запуск из корневой папки проекта."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import pearsonr

# %%
raw = pd.read_csv("data/Stocks.csv", comment="#", usecols=["Date", "IBM", "ADBE"])
raw["Date"] = pd.to_datetime(raw["Date"], errors="coerce")
for col in ["IBM", "ADBE"]:
    raw[col] = pd.to_numeric(raw[col], errors="coerce")
part = raw[raw.Date.dt.year.between(2000, 2021)]
prices = part.dropna().drop_duplicates("Date").sort_values("Date")
prices = prices.set_index("Date")
assert (prices > 0).all().all()
assert prices.index.equals(pd.date_range("2000-01-01", "2021-12-01", freq="MS"))
changes = prices.pct_change(fill_method=None).dropna() * 100
print("Исходные, период, цены, изменения:", len(raw), len(part),
      len(prices), len(changes))
print(changes.describe().round(3))
Path("results").mkdir(exist_ok=True)
changes.to_csv("results/changes.csv")
# %%
r = changes.corr(method="pearson").loc["IBM", "ADBE"]
check, p = pearsonr(changes.IBM, changes.ADBE)
assert np.isclose(check, r)
print(f"r = {r:.4f}, p = {p:.4g}")
print("Отклоняем H0" if p < 0.05 else "Нет оснований отклонить H0")
print("Спирмен:", changes.corr(method="spearman").iloc[0, 1])
# %%
fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
a, b = axes
a.hist(changes.IBM, bins=np.arange(-40, 96, 5), alpha=.8, label="IBM")
a.hist(changes.ADBE, bins=np.arange(-40, 96, 5), alpha=.6, label="Adobe")
a.set(title="Распределение изменений", xlabel="Изменение за месяц, %",
      ylabel="Число месяцев")
a.legend()
b.scatter(changes.IBM, changes.ADBE, color="#146c88", alpha=.55, s=22)
x = np.linspace(changes.IBM.min(), changes.IBM.max(), 100)
b.plot(x, np.polyval(np.polyfit(changes.IBM, changes.ADBE, 1), x),
       color="#c84722", linewidth=2)
b.set(title=f"Парные наблюдения • r = {r:.3f}", xlabel="IBM, %",
      ylabel="Adobe, %")
for ax in axes:
    ax.grid(alpha=.15)
    ax.set_axisbelow(True)
fig.savefig("results/analysis.png", dpi=160)
plt.show()
