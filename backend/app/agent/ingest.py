"""One place that turns an uploaded file into a clean dataframe (used by upload and by session rehydration)."""
import io
import pandas as pd


class IngestError(ValueError):
    pass


def _reject_duplicate_headers(raw, name):
    """pandas silently renames duplicate headers (a, a.1), which would hide a real problem and change the user's column names."""
    try:
        first = (pd.read_csv(io.BytesIO(raw), header=None, nrows=1, dtype=str) if name.endswith(".csv")
                 else pd.read_excel(io.BytesIO(raw), header=None, nrows=1, dtype=str)).iloc[0]
    except Exception:
        return
    names = [str(x).strip() for x in first if pd.notna(x)]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup: raise IngestError(f"The file has duplicate column names ({', '.join(dup[:3])}). Please rename them and upload again.")


def parse_upload(raw: bytes, filename: str) -> pd.DataFrame:
    name = (filename or "").lower()
    try:
        if name.endswith(".csv"):
            try: df = pd.read_csv(io.BytesIO(raw))
            except UnicodeDecodeError: df = pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig" if raw[:3] == b"\xef\xbb\xbf" else "latin-1")
        elif name.endswith((".xlsx", ".xls")): df = pd.read_excel(io.BytesIO(raw))
        else: raise IngestError("Only CSV and XLSX files are supported.")
    except IngestError: raise
    except Exception as e:
        raise IngestError(f"The file could not be read ({type(e).__name__}). Check that it is a valid CSV or Excel file.")
    _reject_duplicate_headers(raw, name)
    df = df.dropna(how="all").dropna(axis=1, how="all")
    df.columns = [str(c).strip() for c in df.columns]
    if df.empty or df.shape[1] < 2: raise IngestError("The file is empty or has fewer than two columns.")
    if df.columns.duplicated().any(): raise IngestError("The file has duplicate column names. Please rename them and upload again.")
    if len(df) > 2_000_000: raise IngestError("The file has more than 2,000,000 rows.")
    return df
