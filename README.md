# OrderLens

I built OrderLens to make ordering custom CNC metal parts simple and fast, without days of back-and-forth emails.

> *Note: The factory rules, materials, and delivery times inside `data/seed/` are sample data for demo purposes, not real factory data.*

---

## Why I Built This

When someone wants a custom metal part machined, they usually write a short message with their size, material, finish, and deadline.

If even one small detail is missing or hard to machine — like a wall that is too thin, a tolerance that is too tight, or a finish that takes extra days — the factory engineer has to write back and ask questions. Then everyone waits, sometimes for days.

So I built **OrderLens**. You paste your order notes before sending them to the factory, and OrderLens checks them against the factory's rules right away. It tells you what is missing or risky in plain words, and gives the engineer a clean one-page summary to review.

---

## What It Does

### 1. Reads messy order notes (`Check My Order`)
You don't have to write perfect engineering text. OrderLens understands real-world notes:
- **Inches and mm:** If you write `4 x 3 x 1.5 inches` or `0.04 inch`, it converts them to `mm` automatically and shows both (`1.02 mm (0.04 inch)`).
- **Small typos and variants:** Words like `anodize`, `anodised`, `bead blast`, `powder coat`, `no finish`, or `alluminium` are understood or flagged with `"Did you mean...?"` instead of just saying missing.
- **What we understood:** Shows every detail it picked up from your message (or `Not mentioned`).
- **Clear traffic lights:** Shows red (must fix), yellow (should check), or green (looks good), plus the exact factory rule each check used.

![Order Pre-Check with Inch Conversion](docs/screenshots/check_order_inch.png)

### 2. Helps fix problems only if you agree (`Fix it for me`)
If there is a number you can adjust (like a thin wall or tight tolerance), the **Fix it for me** button shows each suggestion as its own card. You can click **Accept**, **Accept all**, or **Ignore**. It never touches your deadline or guesses missing material, and shows a clear Before/After list when you accept.

![Fix It For Me Confirmation Cards](docs/screenshots/fix_it_for_me.png)

### 3. Gives the engineer a 1-page brief (`Job Review Brief`)
Creates a printable one-page summary for the factory engineer showing `GO`, `HOLD`, or `CALL NEEDED`, all part details, risks, and open questions.

![Job Review Brief](docs/screenshots/job_review_brief.png)

---

## What It Uses Under the Hood

I kept the tech simple and lightweight so it runs anywhere without heavy setup:
- **Python 3.11 + FastAPI** for the backend and web server
- **SQLite** to store documents, checks, and orders
- **HTML, CSS, and plain JavaScript** for the UI
- **Works 100% offline** out of the box, and also supports the **Gemini API** if you add a `GEMINI_API_KEY`
- **50 automated tests** (`pytest`), `ruff`, and `mypy` to keep everything working

---

## How to Run It

You need **Python 3.11+** and **[uv](https://docs.astral.sh/uv/)**.

```bash
git clone https://github.com/gbyGaurav/orderlens.git
cd orderlens

uv sync --extra dev
uv run uvicorn orderlens.main:app --host 127.0.0.1 --port 8000
```

Then open **`http://localhost:8000`** in your browser.

### Optional: Use a Gemini API key
```bash
cp .env.example .env
# Put your GEMINI_API_KEY inside .env, then start the server again
```

### Run the tests
```bash
uv run pytest
```

---

## Current Limits

- OrderLens only checks written text notes and factory rule files right now — it does not read 2D drawings or 3D CAD files yet.
