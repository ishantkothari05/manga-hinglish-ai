
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
import fitz
import io
import pytesseract
from PIL import Image
from deep_translator import GoogleTranslator
from indic_transliteration import sanscript

app = FastAPI(title="Manga Hinglish AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {"message": "Manga Hinglish AI is running"}

@app.get("/health")
def health():
    return {"status": "OK"}

@app.post("/pdf-info")
async def pdf_info(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF")

    try:
        content = await file.read()
        pdf = fitz.open(stream=content, filetype="pdf")
        pages = len(pdf)
        pdf.close()

        return {
            "filename": file.filename,
            "total_pages": pages,
            "status": "PDF received successfully"
        }
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid PDF")

@app.post("/convert-page")
async def convert_page(file: UploadFile = File(...)):
    try:
        content = await file.read()
        pdf = fitz.open(stream=content, filetype="pdf")

        if len(pdf) == 0:
            raise HTTPException(status_code=400, detail="PDF is empty")

        pix = pdf[0].get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
        image_bytes = pix.tobytes("png")
        pdf.close()

        return Response(content=image_bytes, media_type="image/png")

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Page conversion failed")

def translate_to_hinglish(text):
    if not text.strip():
        return ""

    translator = GoogleTranslator(source="en", target="hi")
    chunks = [text[i:i+400] for i in range(0, len(text), 400)]

    hindi_parts = []

    for chunk in chunks:
        result = translator.translate(chunk)
        hindi_parts.append(result or "")

    hindi_text = "\n".join(hindi_parts)

    return sanscript.transliterate(
        hindi_text,
        sanscript.DEVANAGARI,
        sanscript.ITRANS
    )

@app.post("/read-text")
async def read_text(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF")

    try:
        content = await file.read()
        pdf = fitz.open(stream=content, filetype="pdf")

        if len(pdf) == 0:
            raise HTTPException(status_code=400, detail="PDF is empty")

        page = pdf[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        image = Image.open(io.BytesIO(pix.tobytes("png")))

        extracted = pytesseract.image_to_string(image, lang="eng")
        pdf.close()

        hinglish = translate_to_hinglish(extracted)

        return {
            "extracted_text": extracted,
            "hinglish_text": hinglish,
            "status": "Translation completed"
        }

    except HTTPException:
        raise
    except Exception as e:
        print("ERROR:", repr(e))
        raise HTTPException(
            status_code=500,
            detail="Reading or translation failed"
        )
        
