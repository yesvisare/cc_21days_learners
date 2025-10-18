# -*- coding: utf-8 -*-
from pypdf import PdfReader
from typing import List, Dict
import os

class PDFLoader:
    """Load and extract text from PDF files."""
    def load(self, file_path: str) -> List[Dict]:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"PDF not found: {file_path}")
        reader = PdfReader(file_path)
        documents = []
        for page_num, page in enumerate(reader.pages):
            text = page.extract_text()
            if text and text.strip():
                documents.append({
                    "text": text,
                    "metadata": {
                        "source": file_path,
                        "page": page_num + 1,
                        "total_pages": len(reader.pages),
                        "type": "pdf"
                    }
                })
        return documents

    def load_directory(self, directory: str) -> List[Dict]:
        documents = []
        if not os.path.isdir(directory):
            raise FileNotFoundError(directory)
        for filename in os.listdir(directory):
            if filename.endswith(".pdf"):
                file_path = os.path.join(directory, filename)
                documents.extend(self.load(file_path))
        return documents
