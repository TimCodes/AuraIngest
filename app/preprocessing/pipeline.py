from typing import Dict, Any
from .text_cleaner import TextCleaner

class PreprocessingPipeline:
    def __init__(self):
        self.steps = []
    
    def add_step(self, step):
        self.steps.append(step)
        return self
    
    def build_default_pipeline(self):
        self.add_step(TextCleaner())
        return self
    
    def process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        for step in self.steps:
            data = step.process(data)
        return data
