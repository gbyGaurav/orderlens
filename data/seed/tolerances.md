# SAMPLE - not real factory data
# Tolerances and Precision Standards

This guide specifies the achievable machining tolerances, cost implications, and inspection requirements at PrecisionWorks.
*Notice: This is SAMPLE data for OrderLens testing and demonstration purposes.*

## Standard vs Precision Tolerances

### Standard Commercial Tolerance (ISO 2768-m)
- **Linear Dimensions**: ±0.125 mm (±0.005 in).
- **Hole Diameters**: ±0.05 mm (±0.002 in).
- **Angular Tolerances**: ±0.5°.
- **Cost Impact**: Baseline (1.0x). No extra inspection fees.
- **Lead Time Impact**: Standard lead time.
- **Recommendation**: Specify standard tolerances wherever functional requirements allow. Over-tolerancing increases scrap risk and machine cycle time.

### Tight Precision Tolerance
- **Achievable Linear Limits**: Down to ±0.025 mm (±0.001 in).
- **Achievable Bore/Hole Diameter Limits**: Down to ±0.010 mm (±0.0004 in) using precision boring bars or reaming operations.
- **Cost Impact**: +20% to +40% unit price increase due to slower feed rates, intermediate roughing/finishing passes, and frequent tool-wear compensation.
- **Inspection**: Inspected using our Mitutoyo CMM (Coordinate Measuring Machine) and calibrated optical comparators.

### Ultra-Precision Tolerance (< ±0.010 mm / < ±0.0004 in)
- **Achievable Limits**: Down to ±0.005 mm (±0.0002 in) in temperature-controlled conditions on 6061 aluminium or brass only.
- **Restrictions**:
  - Requires explicit engineering sign-off prior to order confirmation.
  - Not feasible on thin-walled sections (< 2.0 mm) due to cutting tool deflection and internal residual stress release.
  - Requires custom dedicated hard gauging or dedicated CMM inspection cycle.
- **Cost Impact**: +75% to +150% surcharge.
- **Lead Time Impact**: Adds 3 to 5 business days for dedicated setup, trial cuts, and thermal stabilization.

### Impossible Tolerances (> ±0.002 mm / 2 microns)
- Tolerances tighter than ±0.003 mm (0.00012 in) are **NOT achievable** by standard CNC milling. Such requirements require secondary precision cylindrical grinding, jig grinding, or wire EDM, which PrecisionWorks does not perform in-house. Orders demanding tolerances below ±0.005 mm without prior engineering review will be blocked.

---

## Thermal Expansion Considerations
- Parts made of aluminium have a thermal expansion coefficient of approx 23 µm/(m·°C). A 100 mm aluminium part expands 2.3 microns per degree Celsius. Any drawing specifying tolerances under ±0.01 mm must stipulate the measurement temperature (typically 20°C).
