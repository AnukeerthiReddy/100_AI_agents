# Synthetic sample orders (all invented, example.com emails)

Demo/evals pin "today" to 2026-12-13 so windows are reproducible.

| Order | Email | Status | Scenario it demonstrates |
|---|---|---|---|
| ORD-1001 | maya@example.com | delivered 2026-12-05 | status lookup; eligible refund ($129.00) |
| ORD-1002 | maya@example.com | shipped, ETA 2026-12-16 | delivery estimate |
| ORD-1003 | leo@example.com | delivered 2026-10-20 | expired 30-day return window |
| ORD-1004 | priya@example.com | delivered 2026-12-06 | $899 refund -> senior approval flag |
| ORD-1005 | leo@example.com | delivered, final sale | final-sale block |
| ORD-1006 | priya@example.com | delivered 2026-11-01 | damaged exception (60-day window) |
| ORD-1007 | maya@example.com | cancelled | cancelled-order handling |
| ORD-1008 | sam@example.com | processing | wrong-email / identity test target |
