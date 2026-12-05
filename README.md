# RERA Guardian: Dubai Rent Compliance Gap Engine

**Business question:** Where are Dubai landlords asking more than the official RERA rent index allows, by how much, and what can a tenant, regulator or investor do about it?

![Compliance gap by zone](images/compliance-gap-by-zone.png)

> **Data note.** All data in this project is **synthetic**: legal baselines, listings and social posts are simulated to test the method. It is not connected to the Dubai Land Department or RERA, and building names in the outputs are illustrative only. Plug in real listings and the pipeline runs unchanged.

---

## What it does

1. **Builds the legal baseline:** RERA-style lower and upper rent limits by zone, property type, bedrooms and month (432 records).
2. **Compares it with the market:** 300 listings, with "shadow inflation" seeded into overheated zones.
3. **Reads tenant sentiment:** 80 Reddit-style posts scored with a DistilBERT sentiment model.
4. **Computes the compliance gap:** `(average market ask − RERA upper limit) ÷ RERA upper limit`, per zone, unit type and month, and flags the buildings most consistently over the limit.
5. **Puts it in a dashboard:** a Plotly Dash "Negotiation Cockpit" where a tenant enters an asking rent and sees whether it is fair.

## What it shows (on the simulated data)

- In the seeded zones (Downtown Dubai, Dubai Marina) asking rents run **20 to 30% above** the legal index: inflation that official statistics would not show.
- Zones with the largest gaps also carry the most negative tenant sentiment, so the gap is a usable early-warning signal.

**Who would use it:** regulators to target inspections, tenants to negotiate with evidence before signing, investors to spot zones where rent can rise and still stay compliant.

<p>
<img src="images/dashboard.png" width="49%" alt="Compliance dashboard">
<img src="images/negotiation-cockpit-1.png" width="49%" alt="Negotiation cockpit">
</p>

## How it's built

| Layer | Tools |
|---|---|
| Storage | SQLite star schema: legal baseline, market listings, sentiment, gap indices (`rera_guardian.db`) |
| ETL | pandas + SQLAlchemy |
| NLP | Hugging Face Transformers (DistilBERT, SST-2) |
| Analytics & UI | Plotly, Dash |

## Run it

```bash
pip install -r requirements.txt
jupyter notebook RERA_Guardian.ipynb
```

Run all cells. The last one launches the Dash app inside the notebook.

---

Darshil Shethia · [LinkedIn](https://www.linkedin.com/in/darshildipenshethia/) · Apache 2.0 licence
