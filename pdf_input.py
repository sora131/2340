"""Extract selectable text from lecture PDFs; no OCR or remote upload here."""
from io import BytesIO
from pypdf import PdfReader

def extract_lecture_pdf(data: bytes):
    if not data or len(data) > 25 * 1024 * 1024:
        raise ValueError('Choose a non-empty PDF smaller than 25 MB.')
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(''):
            raise ValueError('Password-protected PDFs are not supported. Upload an unlocked copy.')
        pages = []
        empty_pages = []
        for number, page in enumerate(reader.pages, 1):
            text = (page.extract_text() or '').strip()
            if text:
                pages.append(f'[PDF page {number}]\n{text}')
            else:
                empty_pages.append(number)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('The PDF could not be read. Try another PDF or use pasted text.') from exc
    if not pages:
        raise ValueError('No readable text found. This may be a scanned/image PDF; OCR is not included.')
    text = '\n\n'.join(pages)
    if len(text) > 250000:
        raise ValueError('PDF text exceeds 250,000 characters. Split the lecture into smaller PDFs; nothing was sent to AI.')
    return text, {'pdf_pages': len(reader.pages), 'pages_without_text': empty_pages,
                  'extracted_characters': len(text)}
