# -*- coding: utf-8 -*-
import requests
from bs4 import BeautifulSoup
from typing import List, Dict

class WebLoader:
    """Load and parse web pages."""
    def __init__(self, timeout=10):
        self.timeout = timeout
        self.headers = { 'User-Agent': 'RAG-Course-Bot/1.0' }

    def load(self, url: str) -> Dict:
        try:
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException as e:
            raise Exception(f"Failed to fetch {url}: {str(e)}")
        soup = BeautifulSoup(response.content, 'html.parser')
        for element in soup(['script', 'style', 'nav', 'footer', 'header']):
            element.decompose()
        title = soup.title.string if soup.title else ""
        text = ' '.join(soup.get_text(separator=' ', strip=True).split())
        return {"text": text, "metadata": {"source": url, "title": title, "type": "web"}}

    def load_multiple(self, urls: List[str]) -> List[Dict]:
        documents = []
        for url in urls:
            try:
                documents.append(self.load(url))
                print(f"✓ Loaded {url}")
            except Exception as e:
                print(f"✗ Failed to load {url}: {str(e)}")
        return documents
