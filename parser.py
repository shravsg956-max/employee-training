import os
import logging
from PyPDF2 import PdfReader
from docx import Document
from pptx import Presentation

logger = logging.getLogger(__name__)

def extract_text_from_pdf(file_path: str) -> str:
    text = ""
    try:
        reader = PdfReader(file_path)
        for page in reader.pages:
            content = page.extract_text()
            if content:
                text += content + "\n"
    except Exception as e:
        logger.error(f"Error parsing PDF file {file_path}: {e}")
        raise ValueError(f"Failed to parse PDF file: {str(e)}")
    return text

def extract_text_from_docx(file_path: str) -> str:
    text = ""
    try:
        doc = Document(file_path)
        for para in doc.paragraphs:
            if para.text:
                text += para.text + "\n"
        # Parse tables as well
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    text += cell.text + " "
                text += "\n"
    except Exception as e:
        logger.error(f"Error parsing DOCX file {file_path}: {e}")
        raise ValueError(f"Failed to parse DOCX file: {str(e)}")
    return text

def extract_text_from_pptx(file_path: str) -> str:
    text = ""
    try:
        prs = Presentation(file_path)
        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    text += shape.text + "\n"
    except Exception as e:
        logger.error(f"Error parsing PPTX file {file_path}: {e}")
        raise ValueError(f"Failed to parse PPTX file: {str(e)}")
    return text

def extract_text_from_txt(file_path: str) -> str:
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception as e:
        logger.error(f"Error parsing TXT file {file_path}: {e}")
        raise ValueError(f"Failed to parse TXT file: {str(e)}")

def parse_training_file(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in [".docx", ".doc"]:
        return extract_text_from_docx(file_path)
    elif ext in [".pptx", ".ppt"]:
        return extract_text_from_pptx(file_path)
    elif ext in [".txt", ".md"]:
        return extract_text_from_txt(file_path)
    else:
        # Try raw reading as TXT fallback
        return extract_text_from_txt(file_path)
