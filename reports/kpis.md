# GA4 KPI Report

This report covers the GA4 ecommerce sample from 2020-11-01 to 2021-01-31.

Currency: USD. Conversion rate = orders / sessions. AOV = revenue / orders.

## 1. Conversion rate
- Global conversion rate: **1.37%**
- Total sessions: 360,129
- Total orders: 4,918
- Average channel conversion rate: **1.85%**

### Conversion by channel

| Channel | Sessions | Orders | Conversion rate |
|---|---:|---:|---:|
| Email | 200 | 20 | 10.00% |
| Google Obfuscated | 51,153 | 1,253 | 2.45% |
| Organic Search | 97,219 | 1,690 | 1.74% |
| Referral | 7,057 | 88 | 1.25% |
| Unknown | 157,535 | 1,500 | 0.95% |
| Direct | 37,667 | 316 | 0.84% |
| Paid Search | 7,708 | 48 | 0.62% |
| Social | 202 | 1 | 0.50% |
| Affiliate | 1,386 | 2 | 0.14% |
| Other | 2 | 0 | 0.00% |

### Monthly conversion

| Month | Sessions | Orders | Conversion rate |
|---|---:|---:|---:|
| 2020-11 | 108,401 | 1,711 | 1.58% |
| 2020-12 | 133,351 | 2,312 | 1.73% |
| 2021-01 | 118,377 | 895 | 0.76% |

## 2. Average Order Value (AOV)

- Global AOV: **$69.16**
- Average channel AOV: **$64.98**

### AOV by channel

| Channel | Orders | Revenue (USD) | AOV (USD) |
|---|---:|---:|---:|
| Affiliate | 2 | 167.00 | 83.50 |
| Email | 20 | 1,659.00 | 82.95 |
| Unknown | 1,500 | 112,057.00 | 74.70 |
| Direct | 316 | 22,668.00 | 71.73 |
| Google Obfuscated | 1,253 | 86,238.00 | 68.83 |
| Paid Search | 48 | 3,164.00 | 65.92 |
| Organic Search | 1,690 | 109,197.00 | 64.61 |
| Referral | 88 | 4,979.00 | 56.58 |
| Social | 1 | 16.00 | 16.00 |
| Other | 0 | 0.00 | N/A |

## 3. Product unit prices

The simple average gives equal weight to each item row. The weighted average accounts for purchased quantities. Both averages are calculated in Python using reusable and unit-tested business rules.

| Category | Item rows | Quantity | Simple average (USD) | Weighted average (USD) | Absolute gap |
|---|---:|---:|---:|---:|---:|
| Bags | 670 | 1,015 | 28.07 | 22.38 | 5.69 |
| Uncategorized Items | 572 | 763 | 26.60 | 21.41 | 5.20 |
| Shop by Brand | 787 | 1,162 | 17.81 | 14.09 | 3.72 |
| Accessories | 1,203 | 1,899 | 10.90 | 8.90 | 2.00 |
| Uncategorized | 226 | 585 | 14.16 | 12.18 | 1.98 |
| Clearance | 633 | 872 | 14.39 | 12.45 | 1.94 |
| Campus Collection | 1,412 | 1,998 | 10.73 | 9.34 | 1.38 |
| Lifestyle | 562 | 765 | 17.82 | 16.82 | 1.00 |
| Office | 773 | 1,936 | 5.42 | 4.47 | 0.95 |
| Google | 265 | 664 | 5.43 | 4.60 | 0.83 |
| New | 1,379 | 2,038 | 12.91 | 12.14 | 0.77 |
| Apparel | 4,611 | 5,047 | 32.24 | 31.55 | 0.68 |
| Notebooks & Journals | 40 | 101 | 6.03 | 6.50 | 0.48 |
| Small Goods | 168 | 188 | 9.23 | 8.75 | 0.48 |
| Drinkware | 668 | 1,040 | 14.43 | 14.15 | 0.28 |
| Stationery | 287 | 677 | 2.46 | 2.23 | 0.23 |
| Writing Instruments | 217 | 404 | 2.37 | 2.24 | 0.14 |
| Electronics Accessories | 46 | 51 | 10.30 | 10.27 | 0.03 |
| Fun | 36 | 151 | 2.00 | 2.00 | 0.00 |
| Gift Cards | 58 | 58 | 42.67 | 42.67 | 0.00 |
| Black Lives Matter | 2 | 2 | 52.00 | 52.00 | 0.00 |

**Biggest difference:** Bags with an absolute gap of **$5.69**.

## 4. Engagement analysis

- Mean engagement per session: **70.35 seconds**
- Median engagement per session: **8.23 seconds**
- Mean total engagement per user: **93.77 seconds**
- Average user mean engagement: **56.75 seconds**

**Recommendation:** use the median alongside the mean session engagement to reduce the influence of unusually long sessions. For user-level comparisons, use the average of each user's mean session engagement so that users with many sessions do not automatically dominate the result.

## 5. Rolling 7-day conversion

- Date with maximum difference: **2020-12-21**
- Rolling conversion (ratio of sums): **1.92%**
- Mean of daily conversion rates: **1.80%**
- Maximum absolute difference: **0.13 percentage points (pp)**

The ratio of sums weights each day by its session volume. The mean of daily rates gives each day equal weight. The ratio of sums is generally more representative of overall conversion performance. The maximum absolute difference is expressed in percentage points (pp).

## 6. Self-referral analysis

- Total orders: **4,918**
- Orders in sessions containing self-referrals: **3,131**
- Self-referral order share: **63.66%**
- Orders with an external source before self-referral in the same session: **1,419**
- Orders reattributed using the last historical external source: **2,419**
- Historical reattribution share: **77.26%**
- Orders without a prior external source: **712**
- Share without a prior external source: **22.74%**

### Last external channel before self-referral

| Channel | Orders |
|---|---:|
| Organic Search | 1,327 |
| Google Obfuscated | 947 |
| Referral | 78 |
| Paid Search | 46 |
| Email | 18 |
| Affiliate | 3 |

## 7. Order consistency by dimensions

This query reconciles deduplicated orders with their sessions and groups the results by acquisition channel, device and country. The table below shows the 10 largest combinations. The complete breakdown is available in the CSV export.

| Channel | Device | Country | Orders | Revenue (USD) |
|---|---|---|---:|---:|
| Organic Search | desktop | United States | 424 | 28,974.00 |
| Unknown | desktop | United States | 360 | 26,201.00 |
| Organic Search | mobile | United States | 348 | 23,335.00 |
| Google Obfuscated | desktop | United States | 322 | 23,741.00 |
| Unknown | mobile | United States | 236 | 16,760.00 |
| Google Obfuscated | mobile | United States | 204 | 14,093.00 |
| Organic Search | desktop | India | 99 | 6,356.00 |
| Direct | desktop | United States | 85 | 6,199.00 |
| Organic Search | desktop | Canada | 80 | 5,548.00 |
| Unknown | desktop | India | 72 | 5,480.00 |

**Reconciled total:** 4,918 orders and $340,145.00 revenue.