"""Generate synthetic online retail datasets with controlled data-quality issues.

Creates three raw CSV files in ``data/raw/`` using a fixed random seed (42):
- customers.csv: 1,200 customer master records
- products.csv: 150 retail SKU catalog records
- transactions.csv: ~15,000 order line-item records with intentional defects:
  * exact duplicate rows
  * null CustomerIDs
  * cancelled/refund invoices starting with 'C' and negative quantities
  * zero and negative unit prices
  * single-order customers
  * exact ties in Recency, Frequency, and Monetary metrics
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
NUM_CUSTOMERS = 1200
TARGET_CLEAN_LINES_APPROX = 13700

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Ananya", "Diya", "Myra", "Aadhya", "Saanvi", "Pari",
    "Kavya", "Riya", "Meera", "Nisha", "Liam", "Noah", "Oliver", "Elijah",
    "Lucas", "Mason", "Ethan", "Logan", "Emma", "Olivia", "Ava", "Sophia",
    "Isabella", "Mia", "Charlotte", "Amelia", "Harper", "Evelyn", "Daniel",
    "Matthew", "Grace", "Chloe", "Zoe", "Hannah", "Rohan", "Kabir", "Neha",
    "Priya", "Siddharth", "Vikram",
]

LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Mehta", "Gupta", "Kapoor",
    "Iyer", "Joshi", "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia",
    "Miller", "Davis", "Wilson", "Taylor", "Anderson", "Thomas", "Moore",
    "Jackson", "Martin", "Lee", "Thompson", "White", "Harris", "Clark",
    "Kulkarni", "Deshmukh", "Bhat", "Rao", "Malhotra", "Bose", "Sen", "Das",
]

COUNTRIES = [
    "United Kingdom", "India", "Germany", "France", "United States",
    "Netherlands", "Australia", "Canada", "Spain", "Singapore",
]
COUNTRY_WEIGHTS = [0.34, 0.20, 0.10, 0.08, 0.10, 0.04, 0.04, 0.04, 0.03, 0.03]

CHANNELS = [
    "Organic Search", "Paid Social", "Email Marketing", "Referral", "Direct",
]
CHANNEL_WEIGHTS = [0.32, 0.24, 0.18, 0.14, 0.12]

PRODUCT_TEMPLATES = {
    "Home & Kitchen": [
        ("Ceramic Coffee Mug Set", 14.50, 28.00),
        ("Stainless Steel Water Bottle", 16.00, 32.00),
        ("Bamboo Cutting Board", 18.50, 35.00),
        ("Glass Spice Jar Pack", 12.00, 26.00),
        ("Non-Stick Frying Pan", 29.00, 64.00),
        ("Cotton Kitchen Towel Set", 11.00, 22.00),
        ("French Press Coffee Maker", 24.00, 48.00),
        ("Silicone Baking Mat", 9.50, 19.00),
        ("Airtight Food Container Set", 22.00, 45.00),
        ("Cast Iron Skillet", 34.00, 75.00),
        ("Digital Kitchen Scale", 15.00, 34.00),
        ("Insulated Lunch Box", 17.50, 36.00),
        ("Porcelain Dinner Plate Set", 38.00, 82.00),
        ("Tea Infuser Strainer", 7.50, 15.00),
        ("Wooden Salad Bowl", 21.00, 42.00),
        ("Aroma Scented Soy Candle", 13.00, 27.00),
        ("Linen Table Runner", 16.50, 33.00),
        ("Herb Scissors Kitchen Tool", 8.50, 16.00),
        ("Microfiber Dish Drying Mat", 9.00, 18.00),
        ("Electric Milk Frother", 14.00, 29.00),
        ("Copper Measuring Cups", 15.50, 31.00),
        ("Stackable Fridge Organizer", 19.00, 38.00),
        ("Oven Mitt Heat Resistant", 10.50, 21.00),
        ("Glass Teapot with Warmer", 26.00, 52.00),
        ("Marble Coaster Set", 12.50, 25.00),
    ],
    "Electronics & Accessories": [
        ("Braided USB-C Fast Cable", 8.50, 18.00),
        ("Wireless Optical Mouse", 19.00, 42.00),
        ("Aluminum Laptop Stand", 27.00, 58.00),
        ("Bluetooth Portable Speaker", 32.00, 79.00),
        ("65W GaN Wall Charger", 28.00, 55.00),
        ("Noise Isolating Earbuds", 15.00, 39.00),
        ("Magnetic Phone Car Mount", 12.00, 24.00),
        ("USB 3.0 Multiport Hub", 24.00, 49.00),
        ("Webcam Privacy Cover Pack", 5.50, 11.00),
        ("Mechanical Keycap Puller Kit", 9.00, 19.00),
        ("LED Desk Clip Light", 18.00, 38.00),
        ("Smart Plug Wi-Fi Socket", 14.50, 29.00),
        ("Cable Management Sleeve", 10.00, 20.00),
        ("Screen Cleaning Spray Kit", 7.50, 15.00),
        ("Neoprene 14-Inch Laptop Sleeve", 16.00, 34.00),
        ("Compact Power Bank 10000mAh", 25.00, 52.00),
        ("Ergonomic Gel Mouse Pad", 11.00, 22.00),
        ("HD HDMI Braided Cable", 9.50, 21.00),
        ("Foldable Tablet Holder", 14.00, 30.00),
        ("Bluetooth Trackable Key Tag", 17.00, 35.00),
        ("Ring Light Desk Tripod", 23.00, 48.00),
        ("MicroSD Card Reader Adapter", 8.00, 17.00),
        ("Anti-Static Wrist Strap", 6.50, 13.00),
        ("Travel Universal Adapter", 21.00, 44.00),
        ("Silicone Keyboard Protector", 7.00, 14.00),
    ],
    "Fashion & Apparel": [
        ("Classic Cotton Crew Socks", 8.00, 16.00),
        ("Canvas Tote Shopping Bag", 12.00, 25.00),
        ("Polarized UV Sunglasses", 22.00, 49.00),
        ("Merino Wool Knit Beanie", 16.00, 34.00),
        ("Minimalist Leather Cardholder", 19.00, 42.00),
        ("Waterproof Travel Backpack", 42.00, 95.00),
        ("Cotton Baseball Cap", 14.00, 28.00),
        ("Silk Printed Neck Scarf", 18.00, 39.00),
        ("Adjustable Woven Belt", 15.00, 32.00),
        ("Soft Fleece Lounge Throw", 24.00, 52.00),
        ("Compact Folding Umbrella", 17.00, 35.00),
        ("Sports Sweatband Wrist Pair", 7.00, 14.00),
        ("Drawstring Gym Sack", 11.00, 22.00),
        ("Thermal Touch Screen Gloves", 15.50, 31.00),
        ("Travel Toiletry Wash Bag", 16.50, 33.00),
        ("Unisex Cotton Polo Shirt", 26.00, 54.00),
        ("Lightweight Rain Poncho", 13.00, 26.00),
        ("Shoe Cedar Deodorizer Inserts", 12.50, 24.00),
        ("Stainless Steel Tie Clip", 14.50, 28.00),
        ("Luggage Identification Tag Pair", 8.50, 17.00),
        ("Cotton Bucket Sun Hat", 15.00, 30.00),
        ("Microfiber Eyeglass Cloth Pack", 6.00, 12.00),
        ("Zippered Coin Key Pouch", 9.50, 19.00),
        ("Relaxed Linen Apron", 21.00, 43.00),
        ("Memory Foam Travel Pillow", 18.50, 37.00),
    ],
    "Stationery & Gifts": [
        ("Hardcover Dotted A5 Journal", 11.50, 24.00),
        ("Gel Ink Fine Pen 12-Pack", 9.00, 18.00),
        ("Pastel Sticky Note Cube", 5.50, 12.00),
        ("Wooden Desk Pen Organizer", 16.00, 33.00),
        ("Vintage Wax Seal Stamp Kit", 18.00, 38.00),
        ("Acrylic Weekly Desk Planner", 15.00, 31.00),
        ("Assorted Greeting Card Box", 12.00, 25.00),
        ("Brass Paperclip Tin Set", 7.50, 15.00),
        ("Watercolor Brush Pen Set", 19.50, 41.00),
        ("Kraft Gift Wrap Roll Pack", 10.00, 21.00),
        ("Magnetic Bookmark 6-Pack", 6.50, 13.00),
        ("Refillable Fountain Pen", 22.00, 46.00),
        ("Origami Craft Paper Pack", 8.50, 17.00),
        ("Minimalist Desk Calendar", 11.00, 23.00),
        ("Cork Bulletin Board Strip", 14.00, 29.00),
        ("Calligraphy Nib Starter Set", 17.00, 35.00),
        ("Washi Decorative Tape Set", 9.50, 19.00),
        ("Leatherette Pencil Case", 12.50, 26.00),
        ("Photo Album Scrapbook", 20.00, 42.00),
        ("Motivational Desk Plaque", 13.50, 27.00),
        ("Index Tab Divider Pack", 6.00, 12.50),
        ("Mini Tabletop Easel Stand", 14.50, 29.00),
        ("Enamel Lapel Pin Trio", 11.00, 22.00),
        ("Cotton Canvas Sketchbook", 15.50, 32.00),
        ("Ceramic Succulent Gift Pot", 13.00, 27.00),
    ],
    "Beauty & Personal Care": [
        ("Vitamin C Facial Serum", 18.00, 39.00),
        ("Bamboo Charcoal Soap Bar", 7.50, 16.00),
        ("Shea Butter Hand Cream", 9.50, 20.00),
        ("Detangling Wet Hair Brush", 11.00, 23.00),
        ("Organic Lip Balm Trio", 8.00, 16.00),
        ("Jade Facial Roller Tool", 14.50, 30.00),
        ("Lavender Bath Salt Jar", 13.00, 27.00),
        ("Microfiber Hair Towel Wrap", 12.00, 25.00),
        ("Stainless Nail Grooming Kit", 15.00, 32.00),
        ("Tea Tree Essential Oil", 10.50, 22.00),
        ("Exfoliating Loofah Sponge", 6.50, 13.00),
        ("Silk Sleep Eye Mask", 14.00, 29.00),
        ("Aloe Vera Soothing Gel", 11.50, 24.00),
        ("Refillable Perfume Atomizer", 9.00, 18.00),
        ("Makeup Brush Cleaning Mat", 8.50, 17.00),
        ("Cedarwood Beard Balm", 13.50, 28.00),
        ("Reusable Cotton Rounds Pack", 10.00, 21.00),
        ("Pumice Foot Scrubber Stone", 7.00, 14.00),
        ("Argan Hair Repair Mask", 16.50, 34.00),
        ("Compact Pocket Vanity Mirror", 8.00, 17.00),
        ("Peppermint Foot Soak Salts", 12.50, 26.00),
        ("Wooden Wide Tooth Comb", 9.50, 19.00),
        ("SPF 50 Daily Sun Gel", 17.00, 36.00),
        ("Eucalyptus Shower Steamers", 14.00, 28.00),
        ("Cuticle Nourishing Oil Pen", 7.50, 15.50),
    ],
    "Sports & Outdoors": [
        ("Non-Slip TPE Yoga Mat", 24.00, 52.00),
        ("Fabric Resistance Band Set", 15.00, 32.00),
        ("Speed Jump Rope Cable", 11.00, 23.00),
        ("Foam Muscle Roller 30cm", 18.00, 38.00),
        ("Cooling Microfiber Gym Towel", 10.00, 21.00),
        ("Stainless Camping Mug", 13.00, 27.00),
        ("LED Headlamp Flashlight", 16.50, 35.00),
        ("Hydration Waist Running Belt", 17.00, 36.00),
        ("Grip Strengthener Hand Trainer", 9.50, 20.00),
        ("Foldable Hiking Trek Pole", 28.00, 59.00),
        ("Waterproof Dry Bag 10L", 14.50, 30.00),
        ("Cork Yoga Alignment Block", 12.00, 25.00),
        ("Bicycle Phone Handle Mount", 13.50, 28.00),
        ("Shaker Protein Bottle 700ml", 11.50, 24.00),
        ("Reflective Safety Armband", 7.50, 15.00),
        ("Picnic Pocket Blanket", 19.00, 40.00),
        ("Paracord Survival Bracelet", 8.50, 17.00),
        ("Tennis Overgrip Tape Pack", 9.00, 18.00),
        ("Compression Knee Sleeve", 15.50, 32.00),
        ("Compact Binoculars 8x21", 29.00, 62.00),
        ("Carabiner Heavy Duty Clip Pack", 8.00, 16.00),
        ("Insulated Bike Water Bottle", 12.50, 26.00),
        ("Ankle Support Wrap Pair", 14.00, 28.00),
        ("Emergency Whistle Compass", 6.50, 13.00),
        ("Digital Stopwatch Timer", 11.00, 22.00),
    ],
}


def generate_customers(rng: np.random.Generator) -> pd.DataFrame:
    """Generate 1,200 realistic customer master records."""
    start_signup = pd.Timestamp("2024-01-01")
    end_signup = pd.Timestamp("2026-09-15")
    signup_span_days = (end_signup - start_signup).days

    rows = []
    for idx in range(NUM_CUSTOMERS):
        cid = 10001 + idx
        first = FIRST_NAMES[int(rng.integers(0, len(FIRST_NAMES)))]
        last = LAST_NAMES[int(rng.integers(0, len(LAST_NAMES)))]
        full_name = f"{first} {last}"
        email = f"{first.lower()}.{last.lower()}.{cid}@example.com"
        country = str(rng.choice(COUNTRIES, p=COUNTRY_WEIGHTS))
        channel = str(rng.choice(CHANNELS, p=CHANNEL_WEIGHTS))
        signup_date = (start_signup + pd.Timedelta(days=int(rng.integers(0, signup_span_days + 1)))).strftime("%Y-%m-%d")
        rows.append(
            {
                "CustomerID": cid,
                "CustomerName": full_name,
                "Email": email,
                "Country": country,
                "SignupDate": signup_date,
                "AcquisitionChannel": channel,
            }
        )
    return pd.DataFrame(rows)


def generate_products(rng: np.random.Generator) -> pd.DataFrame:
    """Generate 150 product SKUs across 6 retail categories."""
    rows = []
    sku_counter = 1001
    for category, items in PRODUCT_TEMPLATES.items():
        for desc, low_p, high_p in items:
            price = round(float(rng.uniform(low_p, high_p)), 2)
            rows.append(
                {
                    "StockCode": f"SKU{sku_counter}",
                    "Description": desc,
                    "Category": category,
                    "UnitPrice": price,
                }
            )
            sku_counter += 1
    return pd.DataFrame(rows)


def _pick_invoice_dates(
    rng: np.random.Generator,
    min_date: pd.Timestamp,
    max_date: pd.Timestamp,
    n_orders: int,
    recency_days_range: tuple[int, int],
) -> list[pd.Timestamp]:
    """Generate sorted invoice timestamps ending within a target recency band."""
    last_days_ago = int(rng.integers(recency_days_range[0], recency_days_range[1] + 1))
    last_date = max(min_date, max_date - pd.Timedelta(days=last_days_ago))
    last_ts = last_date + pd.Timedelta(
        hours=int(rng.integers(8, 21)),
        minutes=int(rng.integers(0, 60)),
    )

    if n_orders == 1:
        return [last_ts]

    span = max(1, (last_date - min_date).days)
    earlier_offsets = sorted(
        int(rng.integers(0, span)) for _ in range(n_orders - 1)
    )
    dates = []
    for off in earlier_offsets:
        d = min_date + pd.Timedelta(days=off)
        ts = d + pd.Timedelta(
            hours=int(rng.integers(8, 21)),
            minutes=int(rng.integers(0, 60)),
        )
        dates.append(ts)
    dates.append(last_ts)
    return sorted(dates)


def generate_transactions(
    rng: np.random.Generator,
    customers_df: pd.DataFrame,
    products_df: pd.DataFrame,
) -> pd.DataFrame:
    """Generate ~15,000 raw transaction rows with controlled anomalies and ties."""
    window_start = pd.Timestamp("2025-11-01")
    window_end = pd.Timestamp("2026-10-31")

    customer_ids = customers_df["CustomerID"].to_numpy()
    cust_country = dict(zip(customers_df["CustomerID"], customers_df["Country"]))
    cust_signup = {
        cid: pd.Timestamp(dt)
        for cid, dt in zip(customers_df["CustomerID"], customers_df["SignupDate"])
    }

    # Assign behavioral profiles across all 1,200 customers
    shuffled_cids = customer_ids.copy()
    rng.shuffle(shuffled_cids)

    n_champ = 180      # 15%
    n_loyal = 264      # 22%
    n_potential = 216  # 18%
    n_at_risk = 180    # 15%
    n_hibern = 144     # 12%
    # remaining 216 (18%) -> strictly single-order customers

    splits = np.cumsum([n_champ, n_loyal, n_potential, n_at_risk, n_hibern])
    champ_cids = shuffled_cids[: splits[0]]
    loyal_cids = shuffled_cids[splits[0] : splits[1]]
    potential_cids = shuffled_cids[splits[1] : splits[2]]
    at_risk_cids = shuffled_cids[splits[2] : splits[3]]
    hibern_cids = shuffled_cids[splits[3] : splits[4]]
    single_cids = shuffled_cids[splits[4] :]

    prod_records = products_df.to_dict("records")
    # Pick 5 fixed anchor products for creating intentional exact Monetary ties
    tie_products = [prod_records[i] for i in [0, 25, 50, 75, 100]]

    rows: list[dict] = []
    invoice_seq = 500001
    valid_order_refs: list[dict] = []

    def add_order(
        cid: int,
        inv_ts: pd.Timestamp,
        n_lines: int,
        qty_range: tuple[int, int],
        fixed_bundle: tuple[dict, int] | None = None,
    ) -> None:
        nonlocal invoice_seq
        inv_no = str(invoice_seq)
        invoice_seq += 1
        country = cust_country[cid]

        if fixed_bundle is not None:
            prod, qty = fixed_bundle
            rows.append(
                {
                    "InvoiceNo": inv_no,
                    "StockCode": prod["StockCode"],
                    "Description": prod["Description"],
                    "Quantity": qty,
                    "InvoiceDate": inv_ts.strftime("%Y-%m-%d %H:%M:%S"),
                    "UnitPrice": prod["UnitPrice"],
                    "CustomerID": cid,
                    "Country": country,
                }
            )
            valid_order_refs.append(
                {
                    "CustomerID": cid,
                    "Country": country,
                    "InvoiceDate": inv_ts,
                    "Product": prod,
                    "Quantity": qty,
                }
            )
            return

        chosen_indices = rng.choice(len(prod_records), size=n_lines, replace=False)
        for p_idx in chosen_indices:
            prod = prod_records[int(p_idx)]
            qty = int(rng.integers(qty_range[0], qty_range[1] + 1))
            rows.append(
                {
                    "InvoiceNo": inv_no,
                    "StockCode": prod["StockCode"],
                    "Description": prod["Description"],
                    "Quantity": qty,
                    "InvoiceDate": inv_ts.strftime("%Y-%m-%d %H:%M:%S"),
                    "UnitPrice": prod["UnitPrice"],
                    "CustomerID": cid,
                    "Country": country,
                }
            )
            valid_order_refs.append(
                {
                    "CustomerID": cid,
                    "Country": country,
                    "InvoiceDate": inv_ts,
                    "Product": prod,
                    "Quantity": qty,
                }
            )

    def min_valid_date(cid: int) -> pd.Timestamp:
        return max(window_start, cust_signup[cid] + pd.Timedelta(days=1))

    # 1. Champions (high F, low R, high M)
    for cid in champ_cids:
        n_orders = int(rng.integers(7, 13))
        dates = _pick_invoice_dates(rng, min_valid_date(cid), window_end, n_orders, (0, 35))
        for d in dates:
            add_order(int(cid), d, int(rng.integers(2, 6)), (2, 10))

    # 2. Loyal customers (moderate-high F, moderate R, moderate-high M)
    for cid in loyal_cids:
        n_orders = int(rng.integers(4, 8))
        dates = _pick_invoice_dates(rng, min_valid_date(cid), window_end, n_orders, (15, 95))
        for d in dates:
            add_order(int(cid), d, int(rng.integers(2, 5)), (1, 6))

    # 3. Potential Loyalists (low-moderate F, very recent R)
    for cid in potential_cids:
        n_orders = int(rng.integers(2, 4))
        dates = _pick_invoice_dates(rng, min_valid_date(cid), window_end, n_orders, (1, 55))
        for d in dates:
            add_order(int(cid), d, int(rng.integers(1, 4)), (1, 4))

    # 4. At Risk (prior multi-order buyers now stale)
    for cid in at_risk_cids:
        n_orders = int(rng.integers(3, 6))
        dates = _pick_invoice_dates(rng, min_valid_date(cid), window_end, n_orders, (130, 260))
        for d in dates:
            add_order(int(cid), d, int(rng.integers(1, 4)), (1, 5))

    # 5. Hibernating (low F, very old purchases)
    for cid in hibern_cids:
        n_orders = int(rng.integers(2, 3))
        dates = _pick_invoice_dates(rng, min_valid_date(cid), window_end, n_orders, (220, 345))
        for d in dates:
            add_order(int(cid), d, int(rng.integers(1, 3)), (1, 3))

    # 6. Single-order customers (strictly 1 valid order), including intentional exact ties
    # First 40 single-order customers share exact Recency, Frequency=1, and Monetary bundles
    tie_dates = [
        pd.Timestamp("2026-10-16 14:30:00"),
        pd.Timestamp("2026-09-10 11:15:00"),
        pd.Timestamp("2026-06-15 16:45:00"),
        pd.Timestamp("2026-03-05 10:20:00"),
    ]
    for i, cid in enumerate(single_cids):
        if i < 40:
            # 4 groups of 10 customers with identical R, F=1, and M
            grp = i // 10
            ts = tie_dates[grp]
            if ts < min_valid_date(int(cid)):
                ts = min_valid_date(int(cid)) + pd.Timedelta(hours=12)
            bundle = (tie_products[grp], grp + 1)
            add_order(int(cid), ts, 1, (1, 1), fixed_bundle=bundle)
        else:
            rec_band = (2, 85) if i % 2 == 0 else (150, 330)
            dates = _pick_invoice_dates(rng, min_valid_date(int(cid)), window_end, 1, rec_band)
            add_order(int(cid), dates[0], int(rng.integers(1, 4)), (1, 4))

    # --- Inject Controlled Data Quality Issues ---

    # A. Cancelled / refund invoices ('C' prefix + negative Quantity): ~450 rows
    n_cancellations = 450
    cancel_indices = rng.choice(len(valid_order_refs), size=n_cancellations, replace=False)
    for c_idx in cancel_indices:
        ref = valid_order_refs[int(c_idx)]
        cancel_ts = min(
            window_end + pd.Timedelta(hours=20),
            ref["InvoiceDate"] + pd.Timedelta(days=int(rng.integers(1, 10)), hours=2),
        )
        neg_qty = -int(rng.integers(1, max(2, ref["Quantity"] + 1)))
        rows.append(
            {
                "InvoiceNo": f"C{invoice_seq}",
                "StockCode": ref["Product"]["StockCode"],
                "Description": ref["Product"]["Description"],
                "Quantity": neg_qty,
                "InvoiceDate": cancel_ts.strftime("%Y-%m-%d %H:%M:%S"),
                "UnitPrice": ref["Product"]["UnitPrice"],
                "CustomerID": ref["CustomerID"],
                "Country": ref["Country"],
            }
        )
        invoice_seq += 1

    # B. Null CustomerID rows (guest checkouts / broken ETL keys): ~460 rows
    n_null_cust = 460
    for _ in range(n_null_cust):
        prod = prod_records[int(rng.integers(0, len(prod_records)))]
        d = window_start + pd.Timedelta(
            days=int(rng.integers(0, (window_end - window_start).days + 1)),
            hours=int(rng.integers(8, 22)),
            minutes=int(rng.integers(0, 60)),
        )
        rows.append(
            {
                "InvoiceNo": str(invoice_seq),
                "StockCode": prod["StockCode"],
                "Description": prod["Description"],
                "Quantity": int(rng.integers(1, 5)),
                "InvoiceDate": d.strftime("%Y-%m-%d %H:%M:%S"),
                "UnitPrice": prod["UnitPrice"],
                "CustomerID": pd.NA,
                "Country": str(rng.choice(COUNTRIES, p=COUNTRY_WEIGHTS)),
            }
        )
        invoice_seq += 1

    # C. Zero and negative UnitPrice anomalies: ~120 rows (70 zero, 50 negative)
    n_bad_price = 120
    for j in range(n_bad_price):
        prod = prod_records[int(rng.integers(0, len(prod_records)))]
        cid = int(customer_ids[int(rng.integers(0, len(customer_ids)))])
        d = min_valid_date(cid) + pd.Timedelta(
            days=int(rng.integers(0, max(1, (window_end - min_valid_date(cid)).days))),
            hours=int(rng.integers(9, 20)),
        )
        bad_price = 0.0 if j < 70 else -round(float(rng.uniform(2.0, 35.0)), 2)
        rows.append(
            {
                "InvoiceNo": str(invoice_seq),
                "StockCode": prod["StockCode"],
                "Description": prod["Description"],
                "Quantity": int(rng.integers(1, 4)),
                "InvoiceDate": d.strftime("%Y-%m-%d %H:%M:%S"),
                "UnitPrice": bad_price,
                "CustomerID": cid,
                "Country": cust_country[cid],
            }
        )
        invoice_seq += 1

    df_tx = pd.DataFrame(rows)

    # D. Exact duplicate rows: ~310 rows sampled from valid & anomalous rows
    n_dups = 310
    dup_sample = df_tx.sample(n=n_dups, random_state=SEED)
    df_tx = pd.concat([df_tx, dup_sample], ignore_index=True)

    # Deterministically shuffle so anomalies & duplicates appear throughout the ledger
    df_tx = df_tx.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    df_tx["CustomerID"] = df_tx["CustomerID"].astype("Int64")
    return df_tx


def main() -> None:
    """Create raw CSV files in data/raw/ and print a summary."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    customers_df = generate_customers(rng)
    products_df = generate_products(rng)
    transactions_df = generate_transactions(rng, customers_df, products_df)

    customers_path = RAW_DIR / "customers.csv"
    products_path = RAW_DIR / "products.csv"
    transactions_path = RAW_DIR / "transactions.csv"

    customers_df.to_csv(customers_path, index=False)
    products_df.to_csv(products_path, index=False)
    transactions_df.to_csv(transactions_path, index=False)

    # Quick audit summary of generated raw files
    n_total = len(transactions_df)
    n_dups = int(transactions_df.duplicated().sum())
    n_nulls = int(transactions_df["CustomerID"].isna().sum())
    n_cancels = int(transactions_df["InvoiceNo"].astype(str).str.startswith("C").sum())
    n_bad_price = int((transactions_df["UnitPrice"] <= 0).sum())
    n_neg_qty = int((transactions_df["Quantity"] <= 0).sum())

    valid_preview = transactions_df[
        transactions_df["CustomerID"].notna()
        & ~transactions_df["InvoiceNo"].astype(str).str.startswith("C")
        & (transactions_df["Quantity"] > 0)
        & (transactions_df["UnitPrice"] > 0)
    ].drop_duplicates()
    freq_counts = valid_preview.groupby("CustomerID")["InvoiceNo"].nunique()
    n_single_order = int((freq_counts == 1).sum())

    print("=== Raw Dataset Generation Complete (seed=42) ===")
    print(f"customers.csv    : {len(customers_df):,} rows -> {customers_path}")
    print(f"products.csv     : {len(products_df):,} rows -> {products_path}")
    print(f"transactions.csv : {n_total:,} rows -> {transactions_path}")
    print("--- Injected Data-Quality Summary ---")
    print(f"Exact duplicate rows     : {n_dups:,}")
    print(f"Null CustomerID rows     : {n_nulls:,}")
    print(f"Cancelled ('C') invoices : {n_cancels:,}")
    print(f"Negative Quantity rows   : {n_neg_qty:,}")
    print(f"UnitPrice <= 0 rows      : {n_bad_price:,}")
    print(f"Valid unique customers   : {len(freq_counts):,}")
    print(f"Single-order customers   : {n_single_order:,}")


if __name__ == "__main__":
    main()
