
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
import pymupdf
import pytesseract
from PIL import Image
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


@app.head("/")
def home_head():
    return Response(status_code=200)


@app.get("/health")
def health():
    return {"status": "OK"}


@app.post("/pdf-info")
async def pdf_info(file: UploadFile = File(...)):
    content = await file.read()
    pdf = None

    try:
        pdf = pymupdf.open(stream=content, filetype="pdf")

        return {
            "filename": file.filename,
            "total_pages": len(pdf),
            "status": "PDF received successfully"
        }

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    finally:
        if pdf:
            pdf.close()
        del content
        gc.collect()


@app.post("/convert-page")
async def convert_page(file: UploadFile = File(...)):
    content = await file.read()
    pdf = None

    try:
        pdf = pymupdf.open(stream=content, filetype="pdf")

        if len(pdf) == 0:
            raise HTTPException(400, "PDF is empty")

        pix = pdf[0].get_pixmap(
            matrix=pymupdf.Matrix(1, 1),
            alpha=False
        )

        result = pix.tobytes("png")
        del pix

        return Response(
            content=result,
            media_type="image/png"
        )

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    finally:
        if pdf:
            pdf.close()
        del content
        gc.collect()


def translate_to_hinglish(text):
    if not text.strip():
        return ""

    import argostranslate.translate
    from indic_transliteration import sanscript

    hindi = argostranslate.translate.translate(
        text[:500],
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
            raise HTTPException(400, "PDF is empty")

        page = pdf[0]

        # First try selectable PDF text
        extracted = page.get_text("text")

        # Faster OCR for scanned manga pages
        if not extracted.strip():

            pix = page.get_pixmap(
                matrix=pymupdf.Matrix(0.6, 0.6),
                colorspace=pymupdf.csGRAY,
                alpha=False
            )

            image = Image.frombytes(
                "L",
                (pix.width, pix.height),
                pix.samples
            )

            del pix

            image.thumbnail((1200, 1200))
            gc.collect()

            extracted = pytesseract.image_to_string(
                image,
                lang="eng",
                config="--oem 3 --psm 11",
                timeout=25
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

        # Translate after releasing OCR resources
        try:
            hinglish = translate_to_hinglish(extracted)
            status = "Translation completed"

        except Exception as e:
            print("TRANSLATION ERROR:", repr(e))
            hinglish = ""
            status = "OCR completed; translation unavailable"

        return {
            "extracted_text": extracted,
            "hinglish_text": hinglish,
            "status": status,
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
