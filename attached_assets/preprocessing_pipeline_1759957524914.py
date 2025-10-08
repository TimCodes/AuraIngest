# preprocessing/base.py
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import logging

logger = logging.getLogger(__name__)

class PreprocessingStep(ABC):
    """Abstract base class for preprocessing pipeline steps"""
    
    def __init__(self):
        self._next_step: Optional[PreprocessingStep] = None
    
    def set_next(self, step: 'PreprocessingStep') -> 'PreprocessingStep':
        """Set the next step in the chain"""
        self._next_step = step
        return step
    
    def handle(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle the preprocessing step and pass to next"""
        try:
            # Process current step
            result = self.process(data)
            
            # Pass to next step if exists
            if self._next_step:
                return self._next_step.handle(result)
            
            return result
            
        except Exception as e:
            logger.error(f"Error in {self.__class__.__name__}: {e}")
            # Optionally continue chain even on error
            if self._next_step and self.continue_on_error():
                return self._next_step.handle(data)
            raise
    
    @abstractmethod
    def process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Process the data in this step"""
        pass
    
    def continue_on_error(self) -> bool:
        """Whether to continue chain on error"""
        return False

# preprocessing/text_cleaner.py
import re
from typing import Dict, Any
import unicodedata

class TextCleaner(PreprocessingStep):
    """Clean and normalize extracted text"""
    
    def process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Clean text content"""
        if 'text' not in data:
            return data
        
        text = data['text']
        
        # Normalize unicode
        text = unicodedata.normalize('NFKD', text)
        
        # Remove control characters
        text = ''.join(char for char in text if not unicodedata.category(char).startswith('C'))
        
        # Fix spacing issues
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        # Remove page numbers and headers (common patterns)
        text = re.sub(r'^Page \d+.*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\d+\s*$', '', text, flags=re.MULTILINE)
        
        # Clean up trading-specific noise
        text = self._clean_trading_text(text)
        
        data['cleaned_text'] = text.strip()
        return data
    
    def _clean_trading_text(self, text: str) -> str:
        """Clean trading-specific text patterns"""
        # Standardize currency pairs
        text = re.sub(r'([A-Z]{3})\s*/\s*([A-Z]{3})', r'\1/\2', text)
        
        # Standardize indicator names
        replacements = {
            r'\bsma\b': 'SMA',
            r'\bema\b': 'EMA',
            r'\brsi\b': 'RSI',
            r'\bmacd\b': 'MACD',
            r'\bbb\b': 'BB',  # Bollinger Bands
        }
        
        for pattern, replacement in replacements.items():
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        
        return text

# preprocessing/chart_detector.py
import cv2
import numpy as np
from typing import Dict, Any, List, Tuple, Optional
import logging

logger = logging.getLogger(__name__)

class ChartDetector(PreprocessingStep):
    """Detect and extract trading charts from images"""
    
    def __init__(self, min_size: int = 200, confidence_threshold: float = 0.7):
        super().__init__()
        self.min_size = min_size
        self.confidence_threshold = confidence_threshold
    
    def process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Detect charts in images"""
        if 'images' not in data:
            return data
        
        detected_charts = []
        
        for img_data, metadata in data['images']:
            charts = self._detect_charts(img_data, metadata)
            detected_charts.extend(charts)
        
        data['detected_charts'] = detected_charts
        return data
    
    def _detect_charts(self, img_bytes: bytes, metadata: Dict) -> List[Dict[str, Any]]:
        """Detect charts in a single image"""
        charts = []
        
        try:
            # Convert bytes to numpy array
            nparr = np.frombuffer(img_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if img is None:
                return charts
            
            # Convert to grayscale
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # Detect chart regions using multiple techniques
            chart_regions = self._find_chart_regions(gray, img)
            
            for region in chart_regions:
                x, y, w, h, confidence = region
                
                if w >= self.min_size and h >= self.min_size and confidence >= self.confidence_threshold:
                    # Extract chart region
                    chart_img = img[y:y+h, x:x+w]
                    
                    # Encode back to bytes
                    success, buffer = cv2.imencode('.png', chart_img)
                    
                    if success:
                        chart_data = {
                            "image_data": buffer.tobytes(),
                            "bounding_box": {"x": int(x), "y": int(y), 
                                           "width": int(w), "height": int(h)},
                            "confidence": float(confidence),
                            "source_metadata": metadata,
                            "chart_type": self._identify_chart_type(chart_img)
                        }
                        charts.append(chart_data)
        
        except Exception as e:
            logger.error(f"Error detecting charts: {e}")
        
        return charts
    
    def _find_chart_regions(self, gray: np.ndarray, img: np.ndarray) -> List[Tuple[int, int, int, int, float]]:
        """Find potential chart regions in image"""
        regions = []
        
        # Method 1: Edge detection for grid patterns
        edges = cv2.Canny(gray, 50, 150)
        
        # Find contours
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            
            # Check if region looks like a chart
            if self._is_chart_like(img[y:y+h, x:x+w]):
                confidence = self._calculate_chart_confidence(img[y:y+h, x:x+w])
                regions.append((x, y, w, h, confidence))
        
        # Method 2: Look for rectangular regions with consistent background
        regions.extend(self._find_rectangular_regions(gray))
        
        # Merge overlapping regions
        return self._merge_overlapping_regions(regions)
    
    def _is_chart_like(self, region: np.ndarray) -> bool:
        """Check if region has chart-like characteristics"""
        if region.size == 0:
            return False
        
        # Check for presence of lines (axes, grids)
        gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY) if len(region.shape) == 3 else region
        edges = cv2.Canny(gray, 50, 150)
        
        # Detect lines using Hough transform
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=50, minLineLength=30, maxLineGap=10)
        
        if lines is None:
            return False
        
        # Charts typically have horizontal and vertical lines
        horizontal_lines = 0
        vertical_lines = 0
        
        for line in lines:
            x1, y1, x2, y2 = line[0]
            angle = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)
            
            if angle < 10 or angle > 170:  # Horizontal
                horizontal_lines += 1
            elif 80 < angle < 100:  # Vertical
                vertical_lines += 1
        
        return horizontal_lines > 2 and vertical_lines > 2
    
    def _calculate_chart_confidence(self, region: np.ndarray) -> float:
        """Calculate confidence that region is a chart"""
        confidence = 0.5  # Base confidence
        
        # Check for typical chart colors (white/black background)
        mean_color = np.mean(region, axis=(0, 1))
        if np.all(mean_color > 200) or np.all(mean_color < 50):  # Light or dark background
            confidence += 0.2
        
        # Check for data patterns (variance in middle region)
        h, w = region.shape[:2]
        middle_region = region[h//4:3*h//4, w//4:3*w//4]
        variance = np.var(middle_region)
        
        if variance > 1000:  # Has content
            confidence += 0.2
        
        # Check aspect ratio (charts are usually wider than tall)
        aspect_ratio = w / h if h > 0 else 0
        if 1.2 < aspect_ratio < 3:
            confidence += 0.1
        
        return min(confidence, 1.0)
    
    def _identify_chart_type(self, chart_img: np.ndarray) -> Optional[str]:
        """Identify the type of chart (candlestick, line, bar)"""
        # Simplified chart type detection
        # In production, this would use a trained classifier
        
        gray = cv2.cvtColor(chart_img, cv2.COLOR_BGR2GRAY) if len(chart_img.shape) == 3 else chart_img
        
        # Look for vertical rectangles (candlesticks)
        _, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        vertical_rects = 0
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if h > w * 2:  # Vertical rectangle
                vertical_rects += 1
        
        if vertical_rects > 10:
            return "candlestick"
        
        # Default to line chart
        return "line"
    
    def _find_rectangular_regions(self, gray: np.ndarray) -> List[Tuple[int, int, int, int, float]]:
        """Find rectangular regions that might be charts"""
        regions = []
        
        # Threshold the image
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Find connected components
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
        
        for i in range(1, num_labels):
            x = stats[i, cv2.CC_STAT_LEFT]
            y = stats[i, cv2.CC_STAT_TOP]
            w = stats[i, cv2.CC_STAT_WIDTH]
            h = stats[i, cv2.CC_STAT_HEIGHT]
            area = stats[i, cv2.CC_STAT_AREA]
            
            # Filter by size and aspect ratio
            if w > self.min_size and h > self.min_size:
                aspect_ratio = w / h
                if 0.5 < aspect_ratio < 3:
                    confidence = min(area / (w * h), 1.0) * 0.7
                    regions.append((x, y, w, h, confidence))
        
        return regions
    
    def _merge_overlapping_regions(self, regions: List[Tuple[int, int, int, int, float]]) -> List[Tuple[int, int, int, int, float]]:
        """Merge overlapping regions"""
        if not regions:
            return regions
        
        # Sort by confidence
        regions = sorted(regions, key=lambda x: x[4], reverse=True)
        
        merged = []
        used = set()
        
        for i, (x1, y1, w1, h1, conf1) in enumerate(regions):
            if i in used:
                continue
            
            # Find overlapping regions
            overlapping = [(x1, y1, w1, h1, conf1)]
            
            for j, (x2, y2, w2, h2, conf2) in enumerate(regions[i+1:], i+1):
                if j in used:
                    continue
                
                # Check overlap
                if (x1 < x2 + w2 and x1 + w1 > x2 and 
                    y1 < y2 + h2 and y1 + h1 > y2):
                    overlapping.append((x2, y2, w2, h2, conf2))
                    used.add(j)
            
            # Merge overlapping regions
            if overlapping:
                x_min = min(r[0] for r in overlapping)
                y_min = min(r[1] for r in overlapping)
                x_max = max(r[0] + r[2] for r in overlapping)
                y_max = max(r[1] + r[3] for r in overlapping)
                avg_conf = np.mean([r[4] for r in overlapping])
                
                merged.append((x_min, y_min, x_max - x_min, y_max - y_min, avg_conf))
        
        return merged

# preprocessing/ocr_processor.py
import pytesseract
from PIL import Image
import cv2
import numpy as np
from typing import Dict, Any, List
import logging
import io

logger = logging.getLogger(__name__)

class OCRProcessor(PreprocessingStep):
    """Process images with OCR to extract text"""
    
    def __init__(self, languages: str = 'eng', confidence_threshold: float = 0.6):
        super().__init__()
        self.languages = languages
        self.confidence_threshold = confidence_threshold
    
    def process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Run OCR on detected charts"""
        if 'detected_charts' not in data:
            return data
        
        ocr_results = []
        
        for chart in data.get('detected_charts', []):
            ocr_text = self._extract_text_from_chart(chart['image_data'])
            if ocr_text:
                ocr_results.append({
                    "chart": chart,
                    "extracted_text": ocr_text['text'],
                    "confidence": ocr_text['confidence'],
                    "detected_elements": ocr_text['elements']
                })
        
        data['ocr_results'] = ocr_results
        return data
    
    def _extract_text_from_chart(self, img_bytes: bytes) -> Optional[Dict[str, Any]]:
        """Extract text from chart image"""
        try:
            # Convert bytes to PIL Image
            img = Image.open(io.BytesIO(img_bytes))
            
            # Preprocess for better OCR
            processed_img = self._preprocess_for_ocr(img)
            
            # Run OCR with detailed output
            ocr_data = pytesseract.image_to_data(processed_img, lang=self.languages, 
                                                 output_type=pytesseract.Output.DICT)
            
            # Filter and process results
            text_elements = []
            full_text = []
            
            for i, conf in enumerate(ocr_data['conf']):
                if float(conf) > self.confidence_threshold * 100:
                    text = ocr_data['text'][i].strip()
                    if text:
                        element = {
                            "text": text,
                            "confidence": float(conf) / 100,
                            "bbox": {
                                "x": ocr_data['left'][i],
                                "y": ocr_data['top'][i],
                                "width": ocr_data['width'][i],
                                "height": ocr_data['height'][i]
                            }
                        }
                        text_elements.append(element)
                        full_text.append(text)
            
            # Identify trading-specific elements
            detected_elements = self._identify_trading_elements(text_elements)
            
            return {
                "text": " ".join(full_text),
                "confidence": np.mean([e['confidence'] for e in text_elements]) if text_elements else 0,
                "elements": detected_elements,
                "raw_elements": text_elements
            }
        
        except Exception as e:
            logger.error(f"OCR processing failed: {e}")
            return None
    
    def _preprocess_for_ocr(self, img: Image.Image) -> Image.Image:
        """Preprocess image for better OCR results"""
        # Convert to numpy array
        img_array = np.array(img)
        
        # Convert to grayscale if needed
        if len(img_array.shape) == 3:
            gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
        else:
            gray = img_array
        
        # Apply thresholding
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Denoise
        denoised = cv2.medianBlur(binary, 3)
        
        # Enhance contrast
        enhanced = cv2.equalizeHist(denoised)
        
        return Image.fromarray(enhanced)
    
    def _identify_trading_elements(self, text_elements: List[Dict]) -> Dict[str, List[str]]:
        """Identify trading-specific elements from OCR text"""
        elements = {
            "symbols": [],
            "indicators": [],
            "timeframes": [],
            "prices": [],
            "dates": []
        }
        
        import re
        
        for element in text_elements:
            text = element['text']
            
            # Currency pairs
            if re.match(r'^[A-Z]{3}/[A-Z]{3}$', text):
                elements['symbols'].append(text)
            
            # Common indicators
            indicator_patterns = ['SMA', 'EMA', 'RSI', 'MACD', 'BB', 'VWAP', 'ATR']
            if any(ind in text.upper() for ind in indicator_patterns):
                elements['indicators'].append(text)
            
            # Timeframes
            if re.match(r'^\d+[mMhHdDwW]$', text):
                elements['timeframes'].append(