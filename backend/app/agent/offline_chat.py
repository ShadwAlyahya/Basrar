"""Ask-your-data without an LLM.

The question is interpreted with keyword intents (English + Arabic), executed with the SAME evidence tools the AI agent uses, and
the answer is written from the tool results only. The answer is then run through the numeric guard, exactly like an AI answer.
When a question cannot be understood the user still gets something useful (the relevant saved findings and what can be asked),
never a technical error.
"""
import re
import pandas as pd

from . import tools as T
from . import semantics as S
from .guard import unverified, fact_pool

AR = re.compile(r"[\u0600-\u06FF]")
_EID = re.compile(r"\bE\d+\b")

INTENTS = [   # order matters: more specific first
    ("forecast",  r"forecast|predict|projection|next (month|quarter|year)|توقع|تنبؤ|التوقعات|القادم"),
    ("seasonal",  r"season|موسم"),
    ("margin",    r"margin|profitab|هامش|ربحية"),
    ("marketing", r"marketing|roi|efficien|ad spend|campaign|تسويق|كفاءة|حملات"),
    ("outliers",  r"outlier|anomal|unusual|extreme|strange|شاذ|غريب|متطرف|غير معتاد"),
    ("quality",   r"missing|duplicate|quality|clean|dirty|مفقود|مكرر|جودة|تنظيف"),
    ("correlate", r"correlat|relationship|related|relate|affect|impact|drive|ارتباط|علاقة|يؤثر|تأثير"),
    ("trend",     r"trend|growth|grow|change|over time|monthly|month|decline|increase|decrease|نمو|اتجاه|تغير|شهري|انخفاض|ارتفاع|عبر الزمن"),
    ("worst",     r"worst|lowest|least|weakest|bottom|poor|أقل|أضعف|الأدنى|أسوأ"),
    ("best",      r"best|top|highest|most|leading|largest|biggest|strongest|أعلى|أفضل|الأكثر|أكبر|الأول"),
    ("count",     r"how many|count|number of|كم عدد|عدد"),
    ("average",   r"average|mean|avg|typical|متوسط"),
    ("total",     r"total|sum|overall|altogether|إجمالي|مجموع|كم بلغ"),
    ("recommend", r"recommend|should (i|we)|what to do|action|next step|advice|توصي|ماذا (يجب|أفعل)|نصيحة|إجراء"),
    ("overview",  r"summar|overview|tell me about|main finding|key finding|insight|ملخص|نظرة|أهم النتائج|نتائج"),
    ("why",       r"\bwhy\b|reason|cause|explain|لماذا|سبب|فسر"),
]

HELP = {
    "EN": "I can answer questions such as: which {dim} has the highest {metric}? what is the total {metric}? how did {metric} change over time? which {dim} has the lowest margin? is {metric} related to other columns? are there outliers or missing values? what should I do first?",
    "AR": "يمكنني الإجابة عن أسئلة مثل: أي {dim} لديه أعلى {metric}؟ ما إجمالي {metric}؟ كيف تغير {metric} عبر الزمن؟ أي {dim} لديه أقل هامش؟ هل {metric} مرتبط بأعمدة أخرى؟ هل توجد قيم شاذة أو مفقودة؟ ماذا أفعل أولًا؟",
}


def _n(v, d=2): return f"{v:,.{d}f}"


def _intent(q):
    ql = q.lower()
    for name, pat in INTENTS:
        if re.search(pat, ql): return name
    return None


class _Ctx:
    def __init__(self, s, q, lang):
        self.s, self.q, self.lang = s, q, lang
        self.df = s.work
        self.roles = S.detect_roles(self.df)
        facts = (s.view()["findings"] or {}).get("facts") or {}
        self.metric = (S.resolve_column(self.df, q, "numeric") or facts.get("metric") or self.roles["metrics"].get("revenue")
                       or next(iter(S.numeric_columns(self.df)), None))
        self.dim = S.resolve_column(self.df, q, "dimension") or (self.roles["dimensions"][0][0] if self.roles["dimensions"] else None)
        self.date = self.roles["date"]
        self.sources = []
        m = re.search(r"\b(?:top|bottom|first|last|أعلى|أقل)\s*(\d{1,2})\b", q.lower()) or re.search(r"\b(\d{1,2})\s+(?:best|top|worst|highest|lowest)", q.lower())
        self.top_n = max(1, min(int(m.group(1)), 10)) if m else 3

    def L(self, en, ar): return ar if self.lang == "AR" else en
    def src(self, ev): self.sources.append(ev["evidence_id"]); return ev


# ------------------------------------------------------------------------------------------------------ intents
def _ranked(c, worst=False, margin=False):
    if not c.dim: return c.L("I could not find a category column to rank by in this file.", "لم أجد عمود فئات يمكن الترتيب بحسبه في هذا الملف.")
    if margin:
        prof, rev = c.roles["metrics"].get("profit"), c.roles["metrics"].get("revenue")
        if not (prof and rev): return c.L("Margin needs both a profit and a revenue column; I could not find both.", "الهامش يحتاج عمودي ربح وإيراد ولم أجدهما معًا.")
        ev = c.src(T.ratio_by_group(c.s, c.dim, prof, rev, 12, 3))
        rows = ev["rows"] if worst is False else list(reversed(ev["rows"]))
        rows = rows[:c.top_n]
        lines = "\n".join(f"{i}. {r['name']}: {r['value']:.1f}%" for i, r in enumerate(rows, 1))
        head = c.L(f"{'Highest' if not worst else 'Lowest'} {prof}/{rev} margin by {c.dim} (overall {ev['overall_ratio_pct']:.1f}%):", f"{'أعلى' if not worst else 'أدنى'} هامش {prof}/{rev} بحسب {c.dim} (الإجمالي {ev['overall_ratio_pct']:.1f}%):")
        return f"{head}\n{lines}"
    if not c.metric: return c.L("I could not find a numeric column to rank.", "لم أجد عمودًا رقميًا يمكن ترتيبه.")
    ev = c.src(T.aggregate(c.s, c.dim, c.metric, "sum", 50))
    rows = ev["rows"]; rows = list(reversed(rows)) if worst else rows
    shown = rows[:c.top_n]
    lines = "\n".join(f"{i}. {r['name']}: {_n(r['value'])}" for i, r in enumerate(shown, 1))
    tot = c.src(T.kpi(c.s, c.metric, "sum"))
    share = T.calc(c.s, "share_pct", shown[0]["value"], tot["value"], ev["evidence_id"], tot["evidence_id"], "share of total"); c.sources.append(share["evidence_id"])
    head = c.L(f"{'Lowest' if worst else 'Highest'} {c.metric} by {c.dim}:", f"{'الأدنى' if worst else 'الأعلى'} في {c.metric} بحسب {c.dim}:")
    tail = c.L(f"{shown[0]['name']} represents {share['result']:.1f}% of total {c.metric}.", f"{shown[0]['name']} يمثل {share['result']:.1f}% من إجمالي {c.metric}.")
    return f"{head}\n{lines}\n{tail}"


def _scalar(c, agg):
    if not c.metric: return c.L("I could not find a numeric column for that.", "لم أجد عمودًا رقميًا لذلك.")
    if agg == "count":
        ev = c.src(T.kpi(c.s, None, "count")); return c.L(f"The dataset currently has {ev['value']:,} records.", f"تحتوي البيانات حاليًا على {ev['value']:,} سجل.")
    ev = c.src(T.kpi(c.s, c.metric, agg))
    word = {"sum": c.L("Total", "إجمالي"), "mean": c.L("Average", "متوسط")}[agg]
    return c.L(f"{word} {c.metric}: {_n(ev['value'])} (based on {ev['non_null']:,} non-empty values).", f"{word} {c.metric}: {_n(ev['value'])} (بناءً على {ev['non_null']:,} قيمة غير فارغة).")


def _trend(c):
    if not (c.date and c.metric): return c.L("This file has no date column, so I cannot describe change over time.", "لا يحتوي الملف على عمود تاريخ، لذا لا يمكنني وصف التغير عبر الزمن.")
    cp = c.src(T.compare_periods(c.s, c.date, c.metric, "M", "sum"))
    d = cp["last_vs_previous_pct"]
    lines = [c.L(f"{c.metric} by month ran from {_n(cp['first_value'])} in {cp['first_period']} to {_n(cp['last_value'])} in {cp['last_period']}.",
                 f"تراوح {c.metric} الشهري من {_n(cp['first_value'])} في {cp['first_period']} إلى {_n(cp['last_value'])} في {cp['last_period']}.")]
    if d is not None:
        lines.append(c.L(f"The latest month ({cp['last_period']}) {'rose' if d >= 0 else 'fell'} {abs(d):.1f}% versus {cp['previous_period']}.", f"الشهر الأخير ({cp['last_period']}) {'ارتفع' if d >= 0 else 'انخفض'} بنسبة {abs(d):.1f}% مقارنةً بـ {cp['previous_period']}."))
    lines.append(c.L(f"Best month: {cp['best_period']} ({_n(cp['best_value'])}); weakest: {cp['worst_period']} ({_n(cp['worst_value'])}).", f"أفضل شهر: {cp['best_period']} ({_n(cp['best_value'])})؛ وأضعف شهر: {cp['worst_period']} ({_n(cp['worst_value'])})."))
    if cp["last_period_is_partial"]: lines.append(c.L("Note: the last month looks incomplete, so its change is probably understated.", "ملاحظة: الشهر الأخير يبدو غير مكتمل، لذا يُرجّح أن التغير مقلَّل."))
    return "\n".join(lines)


def _forecast(c):
    if not (c.date and c.metric): return c.L("A forecast needs a date column and a numeric metric.", "التنبؤ يحتاج عمود تاريخ وعمودًا رقميًا.")
    try: fc = c.src(T.forecast(c.s, c.date, c.metric, 3, "M"))
    except ValueError as e: return c.L(f"I cannot forecast this reliably: {e}.", f"لا يمكنني التنبؤ بموثوقية: {e}.")
    nxt = fc["forecast_only"]
    lines = "\n".join(f"- {r['name'].replace(' (fc)', '')}: {_n(r['value'])}" for r in nxt)
    return c.L(f"Projected {c.metric} for the next {len(nxt)} months ({fc['method']}):\n{lines}\nBacktest error is {fc['backtest_mape_pct']:.1f}%, so reliability is {fc['reliability']}; treat this as a rough guide, not a target.",
               f"{c.metric} المتوقع للأشهر {len(nxt)} القادمة ({fc['method']}):\n{lines}\nخطأ الاختبار الرجعي {fc['backtest_mape_pct']:.1f}% والموثوقية {fc['reliability']}؛ اعتبره إرشادًا تقريبيًا لا هدفًا.")


def _seasonal(c):
    if not (c.date and c.metric): return c.L("Seasonality needs a date column and a numeric metric.", "الموسمية تحتاج عمود تاريخ وعمودًا رقميًا.")
    try: se = c.src(T.seasonality(c.s, c.date, c.metric))
    except ValueError as e: return c.L(f"I cannot judge seasonality: {e}.", f"لا يمكنني الحكم على الموسمية: {e}.")
    if se["repeats"]:
        return c.L(f"{c.metric} peaks in {se['peak_month']} in every one of the {se['complete_years']} complete years (index {se['peak_index']:.0f} vs 100 for an average month); the weakest month is {se['trough_month']} ({se['trough_index']:.0f}).",
                   f"يبلغ {c.metric} ذروته في {se['peak_month']} في كل سنة من السنوات الكاملة وعددها {se['complete_years']} (المؤشر {se['peak_index']:.0f} مقابل 100)؛ وأضعف شهر {se['trough_month']} ({se['trough_index']:.0f}).")
    return c.L(f"There is no stable seasonal pattern: the same month led in {se['years_with_same_peak']} of {se['complete_years']} complete years. The highest average month is {se['peak_month']} (index {se['peak_index']:.0f}).",
               f"لا يوجد نمط موسمي مستقر: تكرر الشهر نفسه في {se['years_with_same_peak']} من {se['complete_years']} سنوات كاملة. أعلى شهر في المتوسط {se['peak_month']} (المؤشر {se['peak_index']:.0f}).")


def _marketing(c):
    rev, mk = c.roles["metrics"].get("revenue"), c.roles["metrics"].get("marketing")
    if not (rev and mk): return c.L("I could not find both a revenue and a marketing-spend column.", "لم أجد عمودي إيراد وإنفاق تسويقي معًا.")
    a, b = c.src(T.kpi(c.s, rev, "sum")), c.src(T.kpi(c.s, mk, "sum"))
    eff = T.calc(c.s, "ratio", a["value"], b["value"], a["evidence_id"], b["evidence_id"], "revenue per spend"); c.sources.append(eff["evidence_id"])
    out = [c.L(f"Overall, each unit of {mk} is associated with {eff['result']:.2f} units of {rev} (an association, not proof of cause).", f"إجمالًا ترتبط كل وحدة من {mk} بـ {eff['result']:.2f} وحدة من {rev} (علاقة لا إثبات سببية).")]
    if c.dim:
        rg = c.src(T.ratio_by_group(c.s, c.dim, rev, mk, 12, 3, as_pct=False))
        out.append(c.L(f"By {c.dim}: best {rg['highest']} ({rg['highest_value']:.2f}), weakest {rg['lowest']} ({rg['lowest_value']:.2f}).", f"بحسب {c.dim}: الأفضل {rg['highest']} ({rg['highest_value']:.2f}) والأضعف {rg['lowest']} ({rg['lowest_value']:.2f})."))
    return "\n".join(out)


def _correlate(c):
    nums = S.numeric_columns(c.df)
    named = [col for col in nums if str(col).lower() in c.q.lower() or str(col).lower().replace("_", " ") in c.q.lower()]
    if len(named) >= 2:
        a, b = named[0], named[1]
        sub = c.df[[a, b]].dropna()
        if len(sub) < 5: return c.L("There are too few rows with both values to measure that relationship.", "عدد الصفوف التي تحتوي القيمتين قليل جدًا لقياس العلاقة.")
        ev = c.src(T._ev(c.s, "correlations", {"pair": [a, b]}, {"pairs": [{"a": a, "b": b, "r": float(sub[a].corr(sub[b]))}], "n_rows": len(sub), "note": "Pearson; correlation is not causation"}))
        r = ev["pairs"][0]["r"]
    else:
        co = c.src(T.correlations(c.s, min_abs=0.3))
        pairs = [p for p in co["pairs"] if not c.metric or c.metric in (p["a"], p["b"])] or co["pairs"]
        if not pairs: return c.L("I found no meaningful linear relationships between the numeric columns.", "لم أجد علاقات خطية ذات معنى بين الأعمدة الرقمية.")
        lines = "\n".join(f"- {p['a']} / {p['b']}: r = {p['r']:.2f}" for p in pairs[:4])
        return c.L(f"Strongest linear relationships:\n{lines}\nThese show association only, not cause and effect.", f"أقوى العلاقات الخطية:\n{lines}\nهذه ارتباطات فقط وليست سببًا ونتيجة.")
    strength = c.L("strong", "قوية") if abs(r) >= 0.7 else c.L("moderate", "متوسطة") if abs(r) >= 0.4 else c.L("weak", "ضعيفة")
    return c.L(f"{a} and {b}: r = {r:.2f}, a {strength} {'positive' if r > 0 else 'negative'} linear relationship across {ev['n_rows']:,} rows. This shows association, not cause and effect.",
               f"{a} و{b}: r = {r:.2f}، علاقة خطية {strength} {'موجبة' if r > 0 else 'سالبة'} عبر {ev['n_rows']:,} صفًا. هذا يدل على ارتباط لا على سبب ونتيجة.")


def _outliers(c):
    det = c.src(T.detect_issues(c.s)); out = []
    for i in det["issues"]:
        if i["type"] == "extreme_outliers":
            ins = T.inspect_rows(c.s, "extreme_outlier", column=i["column"], limit=5); c.sources.append(ins["evidence_id"])
            hint = c.L("The values fit the normal range if a digit is removed, which suggests an entry error; verify at source.", "تعود القيم إلى النطاق الطبيعي بحذف خانة، مما يوحي بخطأ إدخال؛ تحقق من المصدر.") if ins.get("likely_entry_error") else c.L("They do not match an obvious entry-error pattern and may be legitimate large records.", "لا تطابق نمط خطأ إدخال واضح وقد تكون سجلات كبيرة صحيحة.")
            out.append(c.L(f"{ins['count']} extreme {i['column']} values (range {ins['flagged_value_range']['min']:,.2f} to {ins['flagged_value_range']['max']:,.2f}). {hint}", f"{ins['count']} قيمة متطرفة في {i['column']} (النطاق {ins['flagged_value_range']['min']:,.2f} إلى {ins['flagged_value_range']['max']:,.2f}). {hint}"))
        elif i["type"] == "outliers_iqr" and not any(x["type"] == "extreme_outliers" and x["column"] == i["column"] for x in det["issues"]):
            out.append(c.L(f"{i['column']}: {i['count']} values fall outside the usual IQR range (flagged for review, not errors by default).", f"{i['column']}: {i['count']} قيمة خارج نطاق IQR المعتاد (للمراجعة وليست أخطاء افتراضيًا)."))
        elif i["type"] == "negative_values":
            out.append(c.L(f"{i['column']}: {i['count']} negative values (may be genuine losses or refunds).", f"{i['column']}: {i['count']} قيمة سالبة (قد تكون خسائر أو مرتجعات فعلية)."))
    return "\n".join(out) or c.L("I found no unusual or extreme values in the numeric columns.", "لم أجد قيمًا غير معتادة أو متطرفة في الأعمدة الرقمية.")


def _quality(c):
    det = c.src(T.detect_issues(c.s)); v = c.s.quality_before; out = []
    now = {i["column"]: i for i in det["issues"] if i["type"] == "missing"}
    dup = next((i for i in det["issues"] if i["type"] == "duplicates"), None)
    out.append(c.L(f"Originally the file had {v['rows']:,} rows; now {len(c.s.work):,}.", f"كان الملف يحتوي أصلًا على {v['rows']:,} صفًا؛ وهو الآن {len(c.s.work):,}."))
    out.append(c.L(f"Duplicate rows: {v['duplicates']} before cleaning, {dup['count'] if dup else 0} now.", f"الصفوف المكررة: {v['duplicates']} قبل التنظيف و{dup['count'] if dup else 0} الآن."))
    for col, n0 in list(v["missing_by_column"].items())[:6]:
        out.append(c.L(f"Missing {col}: {n0} before, {now[col]['count'] if col in now else 0} now.", f"المفقود في {col}: {n0} قبل و{now[col]['count'] if col in now else 0} الآن."))
    return "\n".join(out)


def _from_findings(c, intent):
    f = c.s.view()["findings"] or {}
    if not f: return None
    if intent == "recommend":
        recs = f.get("recommendations", [])
        if not recs: return None
        return "\n".join(f"{i}. {r['title']}: {r['reasoning']}" for i, r in enumerate(recs[:5], 1))
    if intent == "overview":
        ins = f.get("insights", [])[:5]
        head = f.get("summary", "")
        body = "\n".join(f"- {i['text']}" for i in ins)
        return f"{head}\n{body}".strip()
    return None


def _search_findings(c):
    f = c.s.view()["findings"] or {}
    toks = {w for w in re.split(r"\W+", c.q.lower()) if len(w) > 3}
    scored = []
    for i in f.get("insights", []):
        words = {w for w in re.split(r"\W+", (i.get("text", "") + " " + i.get("interpretation", "")).lower()) if len(w) > 3}
        sc = len(toks & words)
        if sc: scored.append((sc, i))
    scored.sort(key=lambda x: -x[0])
    return [i for _, i in scored[:3]]


def answer(s, question, lang=None):
    """Always returns a user-presentable answer; never raises for an un-understood question."""
    lang = lang or ("AR" if AR.search(question or "") else "EN")
    c = _Ctx(s, question or "", lang)
    intent = _intent(question or "")
    text = None
    try:
        if intent in ("best", "worst"): text = _ranked(c, worst=intent == "worst")
        elif intent == "margin":
            worst = bool(re.search(INTENTS[[n for n, _ in INTENTS].index("worst")][1], question.lower()))
            text = _ranked(c, worst=worst, margin=True)
        elif intent == "total": text = _scalar(c, "sum")
        elif intent == "average": text = _scalar(c, "mean")
        elif intent == "count": text = _scalar(c, "count")
        elif intent == "trend": text = _trend(c)
        elif intent == "forecast": text = _forecast(c)
        elif intent == "seasonal": text = _seasonal(c)
        elif intent == "marketing": text = _marketing(c)
        elif intent == "correlate": text = _correlate(c)
        elif intent == "outliers": text = _outliers(c)
        elif intent == "quality": text = _quality(c)
        elif intent in ("recommend", "overview"): text = _from_findings(c, intent)
        elif intent == "why":
            hits = _search_findings(c)
            if hits:
                text = c.L("The data cannot prove why, but these findings are the most relevant:\n", "لا تستطيع البيانات إثبات السبب، لكن هذه أقرب النتائج صلة:\n") + "\n".join(f"- {h['text']}" + (f" {h['interpretation']}" if h.get("interpretation") else "") for h in hits)
                for h in hits: c.sources += h.get("evidence_ids", [])
    except Exception as e:                     # an analysis that cannot run is explained in plain words, never as a stack trace
        text = c.L(f"I could not compute that from this file ({type(e).__name__}). Try naming the column you mean.", f"تعذّر حساب ذلك من هذا الملف. جرّب ذكر اسم العمود المقصود.")
    if not text:
        hits = _search_findings(c)
        if hits:
            text = c.L("Here is what the analysis found that relates to your question:\n", "هذه نتائج التحليل المرتبطة بسؤالك:\n") + "\n".join(f"- {h['text']}" for h in hits)
            for h in hits: c.sources += h.get("evidence_ids", [])
        else:
            text = c.L("I could not match that question to this dataset. ", "لم أتمكن من ربط سؤالك بهذه البيانات. ") + HELP[lang].format(dim=c.dim or c.L("category", "فئة"), metric=c.metric or c.L("metric", "مؤشر"))
    bad = unverified(text, fact_pool(s))
    src = sorted({e for e in c.sources if e in s.evidence} | {e for e in _EID.findall(text) if e in s.evidence}, key=lambda x: int(x[1:]))
    return {"status": "done", "message": text, "verification": {"ok": not bad, "unverified_numbers": bad}, "sources": src, "engine": "offline", "intent": intent}
