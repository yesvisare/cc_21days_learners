# -*- coding: utf-8 -*-
import markdown
from bs4 import BeautifulSoup
from typing import List, Dict
import os

class MarkdownLoader:
    """Load and parse Markdown files."""
    def load(self, file_path: str) -> Dict:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Markdown file not found: {file_path}")
        with open(file_path, 'r', encoding='utf-8') as f:
            md_content = f.read()
        html = markdown.markdown(md_content)
        soup = BeautifulSoup(html, 'html.parser')
        text = soup.get_text(separator=' ', strip=True)
        title = ""
        h1 = soup.find('h1')
        if h1:
            title = h1.get_text(strip=True)
        return { "text": text, "metadata": { "source": file_path, "title": title, "type": "markdown" } }

    def load_directory(self, directory: str) -> List[Dict]:
        documents = []
        if not os.path.isdir(directory):
            raise FileNotFoundError(directory)
        for filename in os.listdir(directory):
            if filename.endswith((".md", ".markdown")):
                file_path = os.path.join(directory, filename)
                documents.append(self.load(file_path))
        return documents
