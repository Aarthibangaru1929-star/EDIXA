from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

app = FastAPI(title="EDIXA")

BASE_DIR = Path(__file__).resolve().parent


@app.get("/")
def home():
    file_path = BASE_DIR / "index.html"

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="index.html not found"
        )

    return FileResponse(
        file_path,
        media_type="text/html"
    )


@app.get("/camera")
def camera():
    file_path = BASE_DIR / "camera.html"

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="camera.html not found"
        )

    return FileResponse(
        file_path,
        media_type="text/html"
    )