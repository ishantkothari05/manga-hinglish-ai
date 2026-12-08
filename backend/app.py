
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
import pymupdf
import pytesseract
from PIL import Image, ImageEnhance, ImageFilter
from indic_transliteration import sanscript
import argostranslate.translate
import io
import gc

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
            matrix=pymupdf.Matrix(1.5, 1.5),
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


def improve_image(image):
    image = image.convert("L")
    image = ImageEnhance.Contrast(image).enhance(2.0)
    image = ImageEnhance.Sharpness(image).enhance(2.0)
    image = image.filter(ImageFilter.MedianFilter(size=3))
    return image


def translate_to_hinglish(text):
    if not text.strip():
        return ""

    hindi = argostranslate.translate.translate(
        text[:1500],
        "en",
        "hi"
    )

    hinglish = sanscript.transliterate(
        hindi,
        sanscript.DEVANAGARI,
        sanscript.ITRANS
    )

    return hinglish


@app.post("/read-text")
async def read_text(file: UploadFile = File(...)):

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF"
        )

    pdf = None
    image = None

    try:
        content = await file.read()

        pdf = pymupdf.open(
            stream=content,
            filetype="pdf"
        )

        del content

        if len(pdf) == 0:
            raise HTTPException(
                status_code=400,
                detail="PDF is empty"
            )

        page = pdf[0]

        # Extract selectable PDF text first
        extracted = page.get_text("text")

        # OCR for scanned manga pages
        if not extracted.strip():

            pix = page.get_pixmap(
                matrix=pymupdf.Matrix(2, 2),
                colorspace=pymupdf.csGRAY,
                alpha=False
            )

            image = Image.frombytes(
                "L",
                [pix.width, pix.height],
                pix.samples
            )

            del pix
            gc.collect()

            image = improve_image(image)

            extracted = pytesseract.image_to_string(
                image,
                lang="eng",
                config="--oem 3 --psm 11",
                timeout=30
            )

        pdf.close()
        pdf = None

        if image:
            image.close()
            image = None

        gc.collect()

        if not extracted.strip():
            return {
                "extracted_text": "",
                "hinglish_text": "",
                "status": "No readable text found",
                "pages_processed": 1
            }

        # Translate extracted English into Roman Hinglish
        try:
            hinglish = translate_to_hinglish(extracted)

        except Exception as translation_error:
            print("TRANSLATION ERROR:", repr(translation_error))
            hinglish = ""

        gc.collect()

        return {
            "extracted_text": extracted,
            "hinglish_text": hinglish,
            "status": "Processing completed",
            "pages_processed": 1
        }

    except HTTPException:
        raise

    except Exception as e:
        print("READ TEXT ERROR:", repr(e))

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        if pdf:
            pdf.close()

        if image:
            image.close()

        gc.collect()
        
