"""End-to-end live server verification script."""

import httpx

base = "http://127.0.0.1:8000"

# 1. Root UI HTML
r_ui = httpx.get(f"{base}/")
assert r_ui.status_code == 200
assert "OrderLens" in r_ui.text
assert "SAMPLE DATA" in r_ui.text
assert "Check My Order" in r_ui.text
assert "Engineer Summary" in r_ui.text
assert "Ask the Knowledge Base" in r_ui.text
print("[PASS] UI HTML: 200 OK with all 3 tabs and sample data banner")

# 2. Static CSS & JS
r_css = httpx.get(f"{base}/static/style.css")
assert r_css.status_code == 200
assert "--status-blocker" in r_css.text
print("[PASS] CSS Asset: 200 OK")

r_js = httpx.get(f"{base}/static/app.js")
assert r_js.status_code == 200
assert "renderCustomerView" in r_js.text
print("[PASS] JS Asset: 200 OK")

# 3. Healthz
r_health = httpx.get(f"{base}/healthz")
assert r_health.status_code == 200
h_data = r_health.json()
assert h_data["documents_count"] == 7
print(
    f"[PASS] Healthz: 200 OK ({h_data['documents_count']} docs, {h_data['chunks_count']} chunks, mode={h_data['llm_mode']})"
)

# 4. Order Pre-Check on thin-wall, tight-tolerance, missing material order
combo_order = (
    "Please manufacture 10 pieces of a precision enclosure body, dimensions 120mm x 80mm x 40mm. "
    "The design features pocket wall thickness of 0.6mm and specifies a very tight linear tolerance "
    "of ±0.005mm across the pocket walls. Finish: Bead blasting. Needed within 15 business days. "
    "(Note: material type is not specified)."
)
r_check = httpx.post(f"{base}/api/orders/check", json={"description": combo_order})
assert r_check.status_code == 200
c_data = r_check.json()
assert c_data["overall_status"] == "blocker"
statuses = {c["check_type"]: c["status"] for c in c_data["checks"]}
assert statuses["missing_fields"] == "missing"
assert statuses["tolerance_capability"] == "blocker"
assert statuses["dfm_rules"] == "warning"
assert len(c_data["citations"]) > 0
print(
    f"[PASS] Order Pre-Check: 200 OK - 'thin-wall, tight-tolerance, missing material' correctly flagged as blocker with {len(c_data['citations'])} citations!"
)

# 5. Ask Grounded Knowledge Base
r_ask = httpx.post(
    f"{base}/api/ask", json={"question": "What is the tightest tolerance your mills can hold?"}
)
assert r_ask.status_code == 200
a_data = r_ask.json()
assert "tolerance" in a_data["answer"].lower()
assert len(a_data["citations"]) > 0
print(f"[PASS] Knowledge Base Grounded Q&A: 200 OK ({len(a_data['citations'])} citations returned)")

# 6. Unfindable Question Grounding
r_unk = httpx.post(
    f"{base}/api/ask", json={"question": "What is your secret recipe for chocolate chip cookies?"}
)
assert r_unk.status_code == 200
u_data = r_unk.json()
assert "could not find this in the knowledge base" in u_data["answer"].lower()
assert u_data["confidence"] == "low"
print(
    "[PASS] Unfindable Question: Correctly rejected hallucination and flagged for engineer review"
)

print("\n>>> ALL END-TO-END VERIFICATION CHECKS PASSED SUCCESSFULLY! <<<")
