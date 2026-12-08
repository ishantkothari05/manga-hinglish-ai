
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import fitz
import io
import requests
import pytesseract
from PIL import Image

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

def translate_to_hinglish(text):
    if not text.strip():
        return ""

    chunks = [text[i:i+450] for i in range(0, len(text), 450)]
    translated = []

    for chunk in chunks:
        response = requests.get(
            "https://api.mymemory.translated.net/get",
            params={
                "q": chunk,
                "langpair": "en|hi"
            },
            timeout=30
        )
        response.raise_for_status()
        data = response.json()
        result = data.get("responseData", {}).get("translatedText", "")
        translated.append(result)

    return "\n".join(translated)

@app.post("/read-text")
async def read_text(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF")

    content = await file.read()

    try:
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
        
