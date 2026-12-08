
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
import pymupdf
import pytesseract
from PIL import Image
from indic_transliteration import sanscript
import gc
import io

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
    try:
        content = await file.read()
        pdf = pymupdf.open(stream=content, filetype="pdf")
        pages = len(pdf)
        pdf.close()
        del content
        gc.collect()

        return {
            "filename": file.filename,
            "total_pages": pages,
            "status": "PDF received successfully"
        }

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/convert-page")
async def convert_page(file: UploadFile = File(...)):
    try:
        content = await file.read()
        pdf = pymupdf.open(stream=content, filetype="pdf")

        if len(pdf) == 0:
            raise HTTPException(status_code=400, detail="PDF is empty")

        pix = pdf[0].get_pixmap(
            matrix=pymupdf.Matrix(1, 1),
            alpha=False
        )

        image_bytes = pix.tobytes("png")
        pdf.close()

        del content, pix
        gc.collect()

        return Response(
            content=image_bytes,
            media_type="image/png"
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


def translate_to_hinglish(text):
    if not text.strip():
        return ""

    import argostranslate.translate

    hindi = argostranslate.translate.translate(
        text[:2000],
        "en",
        "hi"
    )

    return sanscript.transliterate(
        hindi,
        sanscript.DEVANAGARI,
        sanscript.ITRANS
    )


@app.post("/read-text")
async def read_text(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF"
        )

    try:
        content = await file.read()

        pdf = pymupdf.open(
            stream=content,
            filetype="pdf"
        )

        if len(pdf) == 0:
            raise HTTPException(
                status_code=400,
                detail="PDF is empty"
            )

        page = pdf[0]

        pix = page.get_pixmap(
            matrix=pymupdf.Matrix(1, 1),
            colorspace=pymupdf.csGRAY,
            alpha=False
        )

        image = Image.frombytes(
            "L",
            [pix.width, pix.height],
            pix.samples
        )

        del pix
        pdf.close()
        del content
        gc.collect()

        extracted = pytesseract.image_to_string(
            image,
            lang="eng",
            config="--psm 6"
        )

        image.close()
        del image
        gc.collect()

        if not extracted.strip():
            return {
                "extracted_text": "",
                "hinglish_text": "",
                "status": "No readable text found on first page"
            }

        hinglish = translate_to_hinglish(extracted)

        gc.collect()

        return {
            "extracted_text": extracted,
            "hinglish_text": hinglish,
            "status": "Translation completed",
            "pages_processed": 1
        }

    except HTTPException:
        raise

    except Exception as e:
        print("READ TEXT ERROR:", repr(e))
        gc.collect()

        raise HTTPException(
            status_code=500,
            detail="Reading or translation failed: " + str(e)
        )
        
