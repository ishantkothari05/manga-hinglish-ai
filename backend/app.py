
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import fitz

app = FastAPI(title="Manga Hinglish AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://ishantkothari05.github.io"
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {"message": "Manga Hinglish AI Backend is running"}

@app.get("/health")
def health():
    return {"status": "OK"}

@app.post("/pdf-info")
async def pdf_info(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF file"
        )

    content = await file.read()

    try:
        pdf = fitz.open(stream=content, filetype="pdf")
        result = {
            "filename": file.filename,
            "total_pages": len(pdf),
            "status": "PDF received successfully"
        }
        pdf.close()
        return result

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file"
        )
      
