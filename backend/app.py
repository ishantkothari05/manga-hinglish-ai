
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
import fitz
import io
import pytesseract
from PIL import Image

app = FastAPI(title="Manga Hinglish AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://ishantkothari05.github.io"],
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
        total_pages = len(pdf)
        pdf.close()

        return {
            "filename": file.filename,
            "total_pages": total_pages,
            "status": "PDF received successfully"
        }

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file"
        )

@app.post("/convert-page")
async def convert_page(file: UploadFile = File(...)):
    content = await file.read()

    try:
        pdf = fitz.open(stream=content, filetype="pdf")

        if len(pdf) == 0:
            raise HTTPException(
                status_code=400,
                detail="PDF is empty"
            )

        page = pdf[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
        image_bytes = pix.tobytes("png")
        pdf.close()

        return Response(
            content=image_bytes,
            media_type="image/png"
        )

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Page conversion failed"
        )

@app.post("/read-text")
async def read_text(file: UploadFile = File(...)):
    content = await file.read()

    try:
        pdf = fitz.open(stream=content, filetype="pdf")

        if len(pdf) == 0:
            raise HTTPException(
                status_code=400,
                detail="PDF is empty"
            )

        page = pdf[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        image = Image.open(io.BytesIO(pix.tobytes("png")))

        text = pytesseract.image_to_string(
            image,
            lang="eng"
        )

        pdf.close()

        return {
            "extracted_text": text,
            "status": "Text extracted successfully"
        }

    except HTTPException:
        raise

    except Exception as e:
        print("OCR ERROR:", repr(e))
        raise HTTPException(
            status_code=400,
            detail="Text extraction failed"
        )
        
