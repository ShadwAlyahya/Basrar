"""Column semantics: infer what each column MEANS (revenue, profit, cost, marketing spend, discount, quantity, rating, date,
region/product/category dimensions...) from names and data, in English and Arabic. Deterministic and explainable: every
role carries the reason it was chosen, so the engine never pretends to know more than the file shows."""
import re
import pandas as pd

from . import tools as T

_SPLIT = re.compile(r"[^a-z0-9\u0600-\u06FF]+")

def _tokens(name):
    n = re.sub(r"([a-z])([A-Z])", r"\1_\2", str(name)).lower()
    return {x for x in _SPLIT.split(n) if x}

# role -> (strong tokens, weak tokens). A column matches when any token is present (substring match for Arabic stems).
NUMERIC_ROLES = {
    "profit":    ({"profit", "earnings", "ربح", "الربح", "أرباح", "ارباح"}, {"net", "gain"}),
    "revenue":   ({"sales", "revenue", "turnover", "income", "مبيعات", "المبيعات", "إيرادات", "ايرادات", "الإيرادات"}, {"amount", "total", "value", "gmv"}),
    "marketing": ({"marketing", "advertising", "ads", "adspend", "campaign", "promo", "promotion", "تسويق", "التسويق", "إعلان", "اعلان"}, {"spend"}),
    "cost":      ({"cost", "cogs", "expense", "expenses", "تكلفة", "التكلفة", "مصاريف", "مصروفات"}, {"overhead"}),
    "discount":  ({"discount", "discounts", "خصم", "الخصم"}, set()),
    "quantity":  ({"quantity", "qty", "units", "volume", "orders", "كمية", "الكمية", "وحدات"}, {"count"}),
    "price":     ({"price", "unitprice", "سعر", "السعر"}, set()),
    "rating":    ({"rating", "score", "satisfaction", "nps", "stars", "تقييم", "التقييم", "رضا"}, {"review"}),
}
DIM_ROLES = {
    "region":   {"region", "country", "city", "area", "state", "territory", "branch", "location", "منطقة", "المنطقة", "دولة", "مدينة", "فرع"},
    "product":  {"product", "item", "sku", "brand", "منتج", "المنتج", "صنف"},
    "category": {"category", "segment", "type", "class", "group", "department", "فئة", "الفئة", "قسم", "شريحة"},
    "channel":  {"channel", "source", "medium", "platform", "store", "قناة", "القناة", "متجر"},
    "customer": {"customer", "client", "gender", "tier", "membership", "عميل", "العميل"},
}
DATE_TOKENS = {"date", "day", "month", "time", "period", "year", "تاريخ", "التاريخ", "شهر"}


def _match(tokens, vocab):
    return bool(tokens & vocab) or any(len(v) > 3 and v in tk for tk in tokens for v in vocab if not v.isascii())


def numeric_columns(df):
    return [c for c in df.select_dtypes("number").columns if not T._is_identifier_column(df, c) and df[c].notna().sum() >= 3]


def detect_roles(df):
    """Return {"metrics": {role: column}, "dimensions": [(column, role)], "date": column|None, "reasons": {column: why}}."""
    metrics, reasons = {}, {}
    nums = numeric_columns(df)
    for role in ("profit", "revenue", "marketing", "cost", "discount", "quantity", "price", "rating"):
        strong, weak = NUMERIC_ROLES[role]
        cands = [c for c in nums if c not in metrics.values() and _match(_tokens(c), strong)]
        if role == "revenue":                       # "Total Profit" must not be read as revenue
            cands = [c for c in cands if not _match(_tokens(c), NUMERIC_ROLES["profit"][0] | NUMERIC_ROLES["cost"][0])]
        if not cands and weak:
            cands = [c for c in nums if c not in metrics.values() and _match(_tokens(c), weak)
                     and not any(_match(_tokens(c), NUMERIC_ROLES[r][0]) for r in NUMERIC_ROLES if r != role)]
        if cands:
            # prefer the column with the most data
            col = max(cands, key=lambda c: int(df[c].notna().sum()))
            metrics[role] = col; reasons[col] = f"name matches '{role}'"
    date = next((c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])), None)
    dims = []
    for c in df.columns:
        if c == date or pd.api.types.is_numeric_dtype(df[c]) or T._is_identifier_column(df, c): continue
        nun = df[c].nunique(dropna=True)
        if not (2 <= nun <= 30) or df[c].isna().mean() > 0.4: continue
        toks = _tokens(c); role = next((r for r, v in DIM_ROLES.items() if _match(toks, v)), "other")
        dims.append((c, role)); reasons[c] = f"categorical with {nun} groups ({role})"
    order = {"region": 0, "category": 1, "product": 2, "channel": 3, "customer": 4, "other": 5}
    dims.sort(key=lambda x: (order[x[1]], df[x[0]].isna().mean(), -df[x[0]].nunique()))
    return {"metrics": metrics, "dimensions": dims, "date": date, "reasons": reasons}


def resolve_column(df, text, kind="any"):
    """Find the column a user's phrase refers to: exact/partial name, then role vocabulary. kind: numeric|dimension|any."""
    q = str(text).lower()
    cols = list(df.columns)
    def ok(c):
        if kind == "numeric": return pd.api.types.is_numeric_dtype(df[c])
        if kind == "dimension": return not pd.api.types.is_numeric_dtype(df[c])
        return True
    hits = [c for c in cols if ok(c) and (str(c).lower() in q or str(c).lower().replace("_", " ") in q)]
    if hits: return max(hits, key=lambda c: len(str(c)))
    qtok = _tokens(q)
    hits = [c for c in cols if ok(c) and _tokens(c) and _tokens(c) <= qtok]
    if hits: return max(hits, key=lambda c: len(_tokens(c)))
    roles = detect_roles(df)
    if kind in ("numeric", "any"):
        for role, (strong, weak) in NUMERIC_ROLES.items():
            if role in roles["metrics"] and (qtok & strong or any(len(v) > 3 and v in q for v in strong if not v.isascii())): return roles["metrics"][role]
    if kind in ("dimension", "any"):
        for col, role in roles["dimensions"]:
            if qtok & DIM_ROLES.get(role, set()) or any(len(v) > 3 and v in q for v in DIM_ROLES.get(role, set()) if not v.isascii()): return col
    return None
