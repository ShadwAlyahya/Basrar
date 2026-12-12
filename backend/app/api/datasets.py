import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from app.core import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.dataset import Dataset
from app.analytics.profiling import DataProfiler

router = APIRouter(prefix="/datasets", tags=["Datasets"])

def _upload_dir():
    d = os.path.join(os.path.dirname(settings.SESSION_STORE_DIR.rstrip("/\\")) or ".", "datasets")      # next to the session store, never the working directory
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d

@router.post("/upload")
def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not (file.filename or '').lower().endswith(('.csv', '.xlsx', '.xls')):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV and Excel files are allowed."
        )

    cap = settings.USER_MAX_UPLOAD_MB * 1024 * 1024
    raw = file.file.read(cap + 1)                      # bounded read: an oversized upload is refused instead of exhausting memory
    if len(raw) > cap:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail=f"The file is larger than {settings.USER_MAX_UPLOAD_MB}MB.")
    ext = os.path.splitext(file.filename)[1].lower()
    file_path = os.path.join(_upload_dir(), f"{current_user.id}_{uuid.uuid4().hex}{ext}")      # unique name: no overwrites, no path tricks from the client's file name
    with open(file_path, "wb") as f:
        f.write(raw)

    try:
        profiler = DataProfiler(file_path)
        overview = profiler.get_overview()
    except Exception:
        os.remove(file_path)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The file could not be read. Check that it is a valid CSV or Excel file.")

    dataset = Dataset(
        user_id=current_user.id,
        filename=file.filename,
        file_path=file_path,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    return {
        "id": dataset.id,
        "file_name": dataset.filename,
        "row_count": overview["total_rows"],
        "column_count": overview["total_columns"]
    }

@router.get("/{dataset_id}/profile")
def get_dataset_profile(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    dataset = db.query(Dataset).filter(
        Dataset.id == dataset_id,
        Dataset.user_id == current_user.id
    ).first()

    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found or unauthorized access."
        )

    if not os.path.exists(dataset.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Physical file not found on server."
        )

    profiler = DataProfiler(dataset.file_path)
    return profiler.generate_full_profile()

@router.delete("/{dataset_id}")
def delete_dataset(dataset_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.user_id == current_user.id).first()
    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found or unauthorized access.")
    if os.path.exists(dataset.file_path):
        os.remove(dataset.file_path)                   # the stored file goes with the record
    db.delete(dataset)
    db.commit()
    return {"deleted": True}
