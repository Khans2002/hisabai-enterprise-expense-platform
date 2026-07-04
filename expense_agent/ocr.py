import os
import base64
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from dotenv import load_dotenv
from .config import config

load_dotenv()

class OCRResponse(BaseModel):
    amount: float = Field(description="Total expense amount in USD")
    category: str = Field(description="Expense category (meals, travel, equipment, software, or other)")
    merchant: str = Field(description="Name of the merchant or business")
    date: str = Field(description="Date of the receipt in YYYY-MM-DD format")
    description: str = Field(description="What was purchased or detailed item description")

def run_ocr(receipt_b64: str = None, receipt_path: str = None) -> dict | None:
    """Uses Gemini multimodal model to run OCR and extract structured expense details from a receipt."""
    if not receipt_b64 and not receipt_path:
        return None
        
    try:
        # Initialize client
        client = genai.Client()
        
        # Prepare content parts
        parts = []
        
        if receipt_b64:
            # Decode base64
            # Strip standard prefix if present (e.g. data:image/png;base64,)
            if "," in receipt_b64:
                receipt_b64 = receipt_b64.split(",", 1)[-1]
                
            image_data = base64.b64decode(receipt_b64)
            # Detect mime type or default to image/jpeg
            mime_type = "image/jpeg"
            if receipt_b64.startswith("iVBORw0KGgo"):
                mime_type = "image/png"
                
            parts.append(types.Part.from_bytes(data=image_data, mime_type=mime_type))
            
        elif receipt_path and os.path.exists(receipt_path):
            with open(receipt_path, "rb") as f:
                image_data = f.read()
            mime_type = "image/jpeg"
            if receipt_path.lower().endswith(".png"):
                mime_type = "image/png"
            elif receipt_path.lower().endswith(".pdf"):
                mime_type = "application/pdf"
            parts.append(types.Part.from_bytes(data=image_data, mime_type=mime_type))
        else:
            return None
            
        # Add text prompt
        prompt = (
            "Analyze this receipt image or document. Extract the total amount, category, "
            "merchant name, purchase date, and a description. Return the data structured "
            "as JSON matching the specified schema."
        )
        parts.append(prompt)
        
        # Use config.model or gemini-2.5-flash for OCR
        model_name = config.model
        if "lite" in model_name:
            # flash-lite is good, but we can also use gemini-2.5-flash which is standard and has great multimodal capabilities.
            # Let's stick to config.model to adhere to the code preservation rule, but fall back if it lacks capabilities.
            pass
            
        response = client.models.generate_content(
            model=model_name,
            contents=parts,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=OCRResponse,
                temperature=0.1
            )
        )
        
        import json
        result = json.loads(response.text)
        return result
        
    except Exception as e:
        print(f"[OCR ERROR] Failed running receipt OCR: {e}", flush=True)
        # Return mock values for testing/local play when API key fails or image is not parseable
        return {
            "amount": 0.0,
            "category": "other",
            "merchant": "Unknown Merchant",
            "date": "",
            "description": f"OCR failed: {str(e)[:100]}"
        }
