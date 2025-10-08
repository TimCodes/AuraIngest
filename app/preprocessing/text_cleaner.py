import re
from typing import Dict, Any
import unicodedata

class TextCleaner:
    def process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if 'text' not in data:
            return data
        
        text = data['text']
        
        text = unicodedata.normalize('NFKD', text)
        text = ''.join(char for char in text if not unicodedata.category(char).startswith('C'))
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r'^Page \d+.*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\d+\s*$', '', text, flags=re.MULTILINE)
        
        data['cleaned_text'] = text.strip()
        return data
