# SAMPLE - not real factory data
# Production Lead Times and Expedited Schedules

This document details baseline manufacturing lead times, volume tiers, complexity factors, and rush order rules at PrecisionWorks.
*Notice: This is SAMPLE data for OrderLens testing and demonstration purposes.*

## Standard Manufacturing Lead Times (As-Machined Parts)

### Prototyping and Low Volume (1 to 10 parts)
- **Simple Prismatic Parts** (plates, 2.5D brackets, turning without live tooling):
  - Standard Lead Time: **5 business days**.
  - Minimum Expedited / Rush Lead Time: **3 business days** (subject to rush surcharge and machine queue availability).
- **Moderate Complexity Parts** (multi-sided milling, tight tolerances, complex pocketing):
  - Standard Lead Time: **7 to 10 business days**.
  - Minimum Expedited / Rush: **5 business days**.
- **High Complexity / 5-Axis Parts** (organic sculptured surfaces, deep pockets, titanium):
  - Standard Lead Time: **10 to 15 business days**.
  - Expedited: **7 business days**.

### Medium Volume (11 to 100 parts)
- Standard Lead Time: **10 to 15 business days**.
- Requires batch fixture preparation, soft jaws fabrication, and first-article CMM inspection report.

### Production Volume (101 to 500+ parts)
- Standard Lead Time: **15 to 25 business days**.
- Requires full fixture validation and scheduled production slot.

---

## Secondary Operations Added Lead Time
Surface finishing operations run through certified external and internal process partners. The following business days **MUST be added** to the machining lead time:
- **Bead Blasting**: +1 to 2 business days.
- **Type II Anodizing**: +3 to 5 business days.
- **Type III Hardcoat Anodizing**: +4 to 6 business days.
- **Passivation / Chemical Cleaning**: +2 business days.
- **Powder Coating**: +5 business days.
- **Electroless Nickel Plating**: +4 to 6 business days.

*Example Total Lead Time Calculation*:
A moderate complexity aluminium bracket (quantity 5) with Type II black anodizing requires:
7 business days (machining) + 4 business days (anodizing) = **11 business days total**.

---

## Rush and Expedited Policy
- Any order requesting delivery in **less than 3 business days** is considered an **Impossible Rush** and cannot be guaranteed without direct approval from the shop floor manager.
- Orders requesting **less than 5 business days with secondary finishing (anodizing, plating)** are **not feasible** because the chemical finishing cycle alone requires 3 to 5 business days.
