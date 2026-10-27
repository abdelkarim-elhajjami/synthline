from typing import Dict, Any
from fastapi import APIRouter, HTTPException, Depends, Request

from dependencies import get_dependencies, Dependencies
from utils.upload import parse_upload

router = APIRouter()

@router.get("/feature-model")
async def get_feature_model(
    deps: Dependencies = Depends(get_dependencies)
) -> Dict[str, Any]:
    """Return the active feature model: its tree, index, and cross-tree constraints."""
    try:
        fm_document = deps.fm_document
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    if not fm_document:
        raise HTTPException(status_code=503, detail="Feature model not initialized")
    return fm_document


@router.post("/feature-model/upload")
async def upload_feature_model(
    request: Request,
    deps: Dependencies = Depends(get_dependencies),
) -> Dict[str, Any]:
    """Upload and activate a new feature model XML at runtime."""
    filename, payload = await parse_upload(request)

    if not filename.lower().endswith(".xml"):
        raise HTTPException(status_code=400, detail="Only .xml files are supported.")

    try:
        fm_document = deps.update_feature_model(payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid FM XML: {exc}")

    return {
        "status": "uploaded",
        "filename": filename,
        "data_type": fm_document.get("data_type"),
        "source_path": fm_document.get("source_path"),
    }
