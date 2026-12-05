# SAMPLE - not real factory data
# Part Shape and Wall Thickness Rules

Adhering to these CNC machining design rules prevents part deflection, reduces tooling breakage, eliminates setup complexity, and prevents costly manufacturing rejections.
*Notice: This is SAMPLE data for OrderLens testing and demonstration purposes.*

## Rule 1: Minimum Wall Thickness
- **Aluminium Alloys (6061, 7075)**:
  - Recommended minimum wall thickness: **1.5 mm (0.060 in)**.
  - Absolute minimum for short unsupported ribs (under 25 mm height): **0.8 mm (0.032 in)**.
  - Walls below 0.8 mm are high risk for chatter, vibration lines, cutting deflection, and warping during unclamping.
- **Steels and Stainless Steels (1018, 304, 316)**:
  - Recommended minimum wall thickness: **2.0 mm (0.080 in)**.
  - Absolute minimum: **1.0 mm (0.040 in)**.
- **Titanium**:
  - Recommended minimum: **2.5 mm**. Absolute minimum: **1.5 mm**.
- **Fix / Recommendation**: Increase wall thickness or add exterior stiffening ribs and gussets to support thin tall features.

---

## Rule 2: Minimum Internal Corner Radii (Cavity Pockets)
- CNC milling uses cylindrical rotating endmills. Therefore, an inside vertical 90° sharp corner CANNOT be cut directly by milling.
- **Minimum Corner Radius**:
  - The inside vertical corner radius must be at least **1.0 mm (0.040 in)**, preferably **3.0 mm (0.120 in)** or larger.
  - The pocket depth should not exceed **4x to 6x the corner radius**. For example, for a 20 mm deep pocket, the inside corner radius should be at least 3 mm (requiring a 6 mm endmill with standard flute reach).
  - Designing a corner radius equal to the cutter radius induces corner chatter. Best practice: design radius at least **10% to 15% larger than the cutter radius** (e.g., 3.2 mm radius for a 6 mm cutter) so the tool sweeps smoothly through the turn without dwelling.
- **Fix / Recommendation**: Increase internal corner radii to 3.0 mm or greater, or specify an "undercut" (dogbone or T-bone corner relief) if a square mating component must insert into the pocket.

---

## Rule 3: Hole Depth-to-Diameter Ratio
- Deep holes suffer from drill bit wandering, poor chip evacuation, and drill breakage.
- **Standard Drilled Holes**:
  - Maximum recommended depth-to-diameter ratio: **6:1**.
  - Absolute maximum depth-to-diameter ratio: **10:1** (requires specialized parabolic fluted gun drills, pecking cycle, and reduced feeds).
  - Ratios exceeding 10:1 cannot be reliably drilled in-house and require custom deep-hole gun-drilling tooling or electrical discharge machining (EDM).
- **Threaded Tapped Holes**:
  - Recommended thread depth: **1.5x to 3x the nominal tap diameter** (e.g., for M6 thread, tap depth between 9 mm and 18 mm). Full strength is typically achieved within 2.5x thread diameter. Deeper threads provide negligible tensile advantage while dramatically increasing tap breakage risk.
- **Fix / Recommendation**: Reduce hole depth, enlarge hole diameter, or reduce blind tap depth.

---

## Rule 4: Threads and Tapping Standards
- **Supported Thread Types**: Metric coarse (M2 to M24), Metric fine (M8 to M20), Unified coarse UNC (#2-56 to 1"-8), Unified fine UNF (#4-40 to 3/4"-16), and NPT pipe threads (1/8" to 1").
- **Blind Hole Relief**: Always allow at least **3 to 4 threads pitch length of unthreaded relief / drill point depth** at the bottom of a blind tapped hole for chip collection and tap lead chamfer.
- **Small Threads (< M2 or < #2-56)**: Extremely fragile in stainless steel or titanium; prone to tap shear.

---

## Rule 5: Undercuts and 5-Axis Reach
- Undercuts (features that cannot be reached directly along the Z-axis of tool approach) require keyseat woodruff cutters, dovetail cutters, or 5-axis continuous multi-angle setup.
- Any undercut feature must have sufficient clearance around it for arbor neck clearance.
