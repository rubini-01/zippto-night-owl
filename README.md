# Zippto Night Owl dataset (v1.1)

India AI Open, Round 2, Data Analyst (Build).

- `orders.csv`: about 340,000 raw order rows over 16 weeks (from 3 August 2026), with promo codes, delivery fees, promised and delivered minutes, refunds (negative rows, status REFUNDED) and real-world mess: duplicates, city spellings, UTC and IST timestamps mixed (`source_system`), test orders.
- `customers.csv`, `stores.csv`, `riders.csv`: dimensions.
- `experiment_assignment.csv`: each customer's group (`free_delivery` or `control`) for the night free-delivery experiment.
- `cost_sheet.json`, `cost_rider_by_hour.csv`: margin, packaging, night store and rider costs.
- `questions.md`: the 12 business questions and the definitions to use.

v1.1 adds `questions.md` and this README. The data files are unchanged from v1.



## M2 – Unit Economics

### Calculation Methodology

- Goods margin: 22%
- Packaging cost: ₹7 per delivered order
- Rider cost: Based on order placement hour in IST
- Night store operating cost: ₹2,300 per enabled store per night
- Night window: 00:00–04:00 IST, excluding 04:00
- Launch date: 28 September 2026

### Revenue and Contribution Margin

Net Revenue = 0.22 × (GMV − Discount) + Delivery Fee

Contribution Margin = Net Revenue − Rider Cost − Packaging Cost − Allocated Night Store Cost

### Zero-Order Store-Nights

A complete store-date grid is generated using a cross join between night-enabled stores and post-launch dates. Store operating costs are included even when no orders are received.

### Assumptions

- Refund-adjusted revenue is calculated separately using net GMV, retaining the original discount and delivery fee.
- Zero-order store-night costs are deducted at the aggregate level.
- For hourly reporting, zero-order store-night costs are distributed equally across the four night hours.
- The analysis end date is currently derived from the maximum cleaned order date and must be verified against the official observation period.

### Output Reports

- `reports/day_night_margin.csv`
- `reports/city_unit_economics.csv`
- `reports/hourly_unit_economics.csv`
- `reports/night_city_ranking.csv`
- `data/cleaned/store_nights.csv`
- `data/cleaned/orders_with_economics.csv`
