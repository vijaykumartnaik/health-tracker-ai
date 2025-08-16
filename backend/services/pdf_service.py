"""
PDF parsing service for health reports and lab results
Supports native PDFs and OCR for scanned documents
"""

import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import re
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime
import uuid

from core.config import get_settings
from models.schemas import Biomarker, DataSource, PDFUploadResponse
from core.database import get_db_session

logger = logging.getLogger(__name__)
settings = get_settings()

class PDFParsingService:
    """Service for parsing PDF health reports and extracting biomarkers"""
    
    def __init__(self):
        self.upload_dir = settings.upload_dir
        self.tesseract_path = settings.tesseract_path
        
        # Common biomarker patterns and reference ranges
        self.biomarker_patterns = self._load_biomarker_patterns()
        self.reference_ranges = self._load_reference_ranges()
    
    async def process_pdf(self, file_path: Path, filename: str) -> PDFUploadResponse:
        """
        Process uploaded PDF and extract biomarkers
        
        Args:
            file_path: Path to uploaded PDF file
            filename: Original filename
            
        Returns:
            PDFUploadResponse with extracted biomarkers and processing info
        """
        
        try:
            logger.info(f"Processing PDF: {filename}")
            
            # Validate file size
            if file_path.stat().st_size > settings.max_pdf_size_mb * 1024 * 1024:
                raise ValueError(f"PDF file too large (max {settings.max_pdf_size_mb}MB)")
            
            # Extract text from PDF
            text_content, pages_processed = await self._extract_text_from_pdf(file_path)
            
            # Extract biomarkers from text
            biomarkers = await self._extract_biomarkers(text_content, filename)
            
            # Store biomarkers in database
            stored_biomarkers = await self._store_biomarkers(biomarkers)
            
            # Generate processing report
            response = PDFUploadResponse(
                job_id=str(uuid.uuid4()),
                filename=filename,
                pages_processed=pages_processed,
                biomarkers_extracted=stored_biomarkers,
                text_content=text_content[:1000] + "..." if len(text_content) > 1000 else text_content,
                processing_errors=[]
            )
            
            logger.info(f"PDF processing completed: {len(stored_biomarkers)} biomarkers extracted")
            return response
            
        except Exception as e:
            logger.error(f"Failed to process PDF {filename}: {e}")
            return PDFUploadResponse(
                job_id=str(uuid.uuid4()),
                filename=filename,
                pages_processed=0,
                biomarkers_extracted=[],
                processing_errors=[str(e)]
            )
    
    async def _extract_text_from_pdf(self, file_path: Path) -> Tuple[str, int]:
        """Extract text from PDF using PyMuPDF and OCR fallback"""
        
        full_text = []
        pages_processed = 0
        
        try:
            # Open PDF with PyMuPDF
            doc = fitz.open(str(file_path))
            
            for page_num in range(doc.page_count):
                page = doc[page_num]
                pages_processed += 1
                
                # Try extracting text directly
                text = page.get_text()
                
                # If minimal text found, use OCR
                if len(text.strip()) < 50:
                    logger.debug(f"Using OCR for page {page_num + 1}")
                    text = await self._ocr_page(page)
                
                full_text.append(text)
            
            doc.close()
            
        except Exception as e:
            logger.error(f"Failed to extract text from PDF: {e}")
            raise
        
        return "\n\n".join(full_text), pages_processed
    
    async def _ocr_page(self, page) -> str:
        """Perform OCR on a PDF page"""
        
        try:
            # Convert page to image
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better OCR
            img_data = pix.tobytes("png")
            
            # Convert to PIL Image
            image = Image.open(io.BytesIO(img_data))
            
            # Perform OCR
            custom_config = r'--oem 3 --psm 6 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,()/<>:;-+= '
            text = pytesseract.image_to_string(
                image, 
                config=custom_config,
                lang='eng'
            )
            
            return text
            
        except Exception as e:
            logger.error(f"OCR failed: {e}")
            return ""
    
    async def _extract_biomarkers(self, text: str, filename: str) -> List[Biomarker]:
        """Extract biomarker data from text using pattern matching"""
        
        biomarkers = []
        
        # Clean and normalize text
        text = self._clean_text(text)
        
        # Extract date from document
        doc_date = self._extract_date(text)
        
        # Apply biomarker patterns
        for pattern_name, pattern_info in self.biomarker_patterns.items():
            matches = self._find_biomarker_matches(text, pattern_info)
            
            for match in matches:
                try:
                    biomarker = self._create_biomarker(
                        match, pattern_name, doc_date, filename
                    )
                    biomarkers.append(biomarker)
                except Exception as e:
                    logger.warning(f"Failed to create biomarker from match {match}: {e}")
        
        # Deduplicate biomarkers
        biomarkers = self._deduplicate_biomarkers(biomarkers)
        
        return biomarkers
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize extracted text"""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Normalize common OCR errors
        replacements = {
            'O': '0',  # OCR often confuses O and 0
            'l': '1',  # OCR often confuses l and 1
            '|': '1',
        }
        
        for old, new in replacements.items():
            # Only replace in numeric contexts
            text = re.sub(rf'\b{old}(?=\d)', new, text)
            text = re.sub(rf'(?<=\d){old}\b', new, text)
        
        return text
    
    def _extract_date(self, text: str) -> datetime:
        """Extract date from document text"""
        
        date_patterns = [
            r'(\d{1,2}/\d{1,2}/\d{4})',  # MM/DD/YYYY or M/D/YYYY
            r'(\d{1,2}-\d{1,2}-\d{4})',  # MM-DD-YYYY
            r'(\d{4}-\d{1,2}-\d{1,2})',  # YYYY-MM-DD
            r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}',
            r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},?\s+\d{4}'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    date_str = match.group(1)
                    # Try parsing different formats
                    for fmt in ['%m/%d/%Y', '%m-%d-%Y', '%Y-%m-%d', '%B %d, %Y', '%b %d, %Y']:
                        try:
                            return datetime.strptime(date_str, fmt)
                        except ValueError:
                            continue
                except Exception:
                    continue
        
        # Default to today if no date found
        return datetime.utcnow()
    
    def _find_biomarker_matches(self, text: str, pattern_info: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Find biomarker matches using configured patterns"""
        
        matches = []
        
        for pattern in pattern_info["patterns"]:
            regex_matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
            
            for match in regex_matches:
                match_dict = match.groupdict()
                
                # Validate extracted value
                if self._validate_biomarker_value(match_dict.get("value"), pattern_info):
                    matches.append({
                        "name": pattern_info["name"],
                        "value": match_dict.get("value"),
                        "unit": match_dict.get("unit", pattern_info.get("default_unit", "")),
                        "reference": match_dict.get("reference"),
                        "context": match.group(0)
                    })
        
        return matches
    
    def _validate_biomarker_value(self, value_str: str, pattern_info: Dict[str, Any]) -> bool:
        """Validate extracted biomarker value"""
        if not value_str:
            return False
        
        try:
            value = float(value_str.replace(',', ''))
            
            # Check reasonable range
            min_val = pattern_info.get("min_value", 0)
            max_val = pattern_info.get("max_value", float('inf'))
            
            return min_val <= value <= max_val
            
        except (ValueError, TypeError):
            return False
    
    def _create_biomarker(
        self, 
        match: Dict[str, Any], 
        pattern_name: str, 
        doc_date: datetime,
        filename: str
    ) -> Biomarker:
        """Create Biomarker object from pattern match"""
        
        value = float(match["value"].replace(',', ''))
        unit = match["unit"]
        
        # Normalize units and values
        normalized_value, normalized_unit = self._normalize_units(value, unit, pattern_name)
        
        # Get reference ranges
        ref_ranges = self.reference_ranges.get(pattern_name, {})
        
        biomarker_id = f"pdf_{pattern_name}_{doc_date.strftime('%Y%m%d')}_{uuid.uuid4().hex[:8]}"
        
        return Biomarker(
            id=biomarker_id,
            name=match["name"],
            value=value,
            unit=unit,
            normalized_value=normalized_value,
            normalized_unit=normalized_unit,
            ref_low=ref_ranges.get("low"),
            ref_high=ref_ranges.get("high"),
            collection_time_utc=doc_date,
            source=DataSource.PDF_UPLOAD,
            uncertainty=0.8,  # Moderate confidence for OCR/parsing
            notes=f"Extracted from {filename}: {match['context'][:100]}",
            raw_payload_ref=json.dumps(match)
        )
    
    def _normalize_units(self, value: float, unit: str, biomarker_name: str) -> Tuple[float, str]:
        """Normalize biomarker units to standard units"""
        
        # Unit conversion rules
        conversions = {
            # Cholesterol: mg/dL to mmol/L
            ("cholesterol", "mg/dL"): (lambda x: x * 0.02586, "mmol/L"),
            # Glucose: mg/dL to mmol/L  
            ("glucose", "mg/dL"): (lambda x: x * 0.0555, "mmol/L"),
            # Weight: lbs to kg
            ("weight", "lbs"): (lambda x: x * 0.453592, "kg"),
            ("weight", "lb"): (lambda x: x * 0.453592, "kg"),
        }
        
        # Check for applicable conversion
        for (marker_type, from_unit), (convert_func, to_unit) in conversions.items():
            if marker_type in biomarker_name.lower() and unit == from_unit:
                return convert_func(value), to_unit
        
        # Return original if no conversion needed
        return value, unit
    
    def _deduplicate_biomarkers(self, biomarkers: List[Biomarker]) -> List[Biomarker]:
        """Remove duplicate biomarkers based on name and value"""
        
        seen = set()
        deduplicated = []
        
        for biomarker in biomarkers:
            key = (biomarker.name, biomarker.normalized_value, biomarker.collection_time_utc.date())
            
            if key not in seen:
                seen.add(key)
                deduplicated.append(biomarker)
        
        return deduplicated
    
    async def _store_biomarkers(self, biomarkers: List[Biomarker]) -> List[Biomarker]:
        """Store extracted biomarkers in database"""
        
        stored_biomarkers = []
        
        async with get_db_session() as db:
            for biomarker in biomarkers:
                db.add(biomarker)
                stored_biomarkers.append(biomarker)
            
            await db.commit()
        
        return stored_biomarkers
    
    def _load_biomarker_patterns(self) -> Dict[str, Dict[str, Any]]:
        """Load biomarker extraction patterns"""
        
        return {
            "total_cholesterol": {
                "name": "Total Cholesterol",
                "patterns": [
                    r'(?:Total\s+)?Cholesterol[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mg/dL|mmol/L)',
                    r'CHOL[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mg/dL|mmol/L)'
                ],
                "default_unit": "mg/dL",
                "min_value": 100,
                "max_value": 500
            },
            "ldl_cholesterol": {
                "name": "LDL Cholesterol", 
                "patterns": [
                    r'LDL[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mg/dL|mmol/L)',
                    r'LDL[-\s]C(?:holesterol)?[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mg/dL|mmol/L)'
                ],
                "default_unit": "mg/dL",
                "min_value": 50,
                "max_value": 300
            },
            "hdl_cholesterol": {
                "name": "HDL Cholesterol",
                "patterns": [
                    r'HDL[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mg/dL|mmol/L)',
                    r'HDL[-\s]C(?:holesterol)?[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mg/dL|mmol/L)'
                ],
                "default_unit": "mg/dL", 
                "min_value": 20,
                "max_value": 100
            },
            "triglycerides": {
                "name": "Triglycerides",
                "patterns": [
                    r'Triglycerides?[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mg/dL|mmol/L)',
                    r'TRIG[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mg/dL|mmol/L)'
                ],
                "default_unit": "mg/dL",
                "min_value": 50,
                "max_value": 800
            },
            "glucose": {
                "name": "Glucose",
                "patterns": [
                    r'Glucose[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mg/dL|mmol/L)',
                    r'GLU[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mg/dL|mmol/L)'
                ],
                "default_unit": "mg/dL",
                "min_value": 50,
                "max_value": 400
            },
            "hba1c": {
                "name": "Hemoglobin A1c",
                "patterns": [
                    r'(?:Hemoglobin\s+)?A1[Cc][:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>%|mmol/mol)?',
                    r'HbA1[Cc][:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>%|mmol/mol)?'
                ],
                "default_unit": "%",
                "min_value": 4.0,
                "max_value": 15.0
            },
            "tsh": {
                "name": "Thyroid Stimulating Hormone",
                "patterns": [
                    r'TSH[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mIU/L|µIU/mL)',
                    r'Thyroid\s+Stimulating\s+Hormone[:\s]*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>mIU/L|µIU/mL)'
                ],
                "default_unit": "mIU/L",
                "min_value": 0.1,
                "max_value": 20.0
            }
        }
    
    def _load_reference_ranges(self) -> Dict[str, Dict[str, float]]:
        """Load reference ranges for biomarkers"""
        
        return {
            "total_cholesterol": {"low": 0, "high": 200},  # mg/dL
            "ldl_cholesterol": {"low": 0, "high": 100},
            "hdl_cholesterol": {"low": 40, "high": 100},
            "triglycerides": {"low": 0, "high": 150},
            "glucose": {"low": 70, "high": 100}, 
            "hba1c": {"low": 4.0, "high": 5.7},
            "tsh": {"low": 0.4, "high": 4.0}
        }

# Service instance
pdf_service = PDFParsingService()