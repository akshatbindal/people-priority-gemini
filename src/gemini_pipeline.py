import os
import uuid
from typing import Optional, Dict, Any, List, Literal
from pydantic import BaseModel, Field
from datetime import datetime
from google import genai
from google.genai import types
from src.schema import DatabaseClient

# Initialize Gemini Client if API key or ADC is available
client = None
if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
    try:
        client = genai.Client()
    except Exception as e:
        print(f"Warning: Failed to initialize Gemini Client: {e}")

# Define the Extraction Schema using Pydantic
class ComplaintExtraction(BaseModel):
    category: Literal["roads", "water", "education", "health", "sanitation"]
    summary: str = Field(description="A concise summary of the complaint in English.")
    detected_language: str = Field(description="The language the citizen used (e.g., Hindi, Bhojpuri, English).")
    urgency: Literal["Low", "Medium", "High", "Critical"]
    sentiment: Literal["Positive", "Neutral", "Negative"]
    block_name: Literal["Kashi Vidyapeeth", "Sevapuri", "Harahua", "Pindra", "Cholapur", "Baragaon", "Chiraigaon", "Phoolpur", "Unknown"]
    landmark: str = Field(description="Specific landmark, village name, ward number, street, school name, or temple mentioned.")
    severity_cues: str = Field(description="Description of how severe the problem is, e.g. craters causing accidents, leakage spoiling furniture.")

class ClusteringMatch(BaseModel):
    is_match: bool = Field(description="True if the new complaint matches an existing issue, False otherwise.")
    matched_issue_id: Optional[str] = Field(description="The issue_id of the matching issue if is_match is True, otherwise null.")

def get_gemini_client():
    global client
    if client is None:
        if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
            try:
                client = genai.Client()
            except Exception as e:
                print(f"Warning: Failed to initialize Gemini Client: {e}")
    return client

def extract_complaint_details(
    text_content: Optional[str] = None, 
    media_path: Optional[str] = None, 
    mime_type: Optional[str] = None
) -> Dict[str, Any]:
    """
    Calls Gemini API to transcribe, translate, classify, and extract structured fields from text/audio/image content.
    If Gemini Client is unavailable or fails, falls back to a rules-based mock extractor.
    """
    genai_client = get_gemini_client()
    
    if genai_client:
        try:
            contents = []
            
            # Add text description if provided
            if text_content:
                contents.append(text_content)
                
            # Add media file if provided and exists
            if media_path and os.path.exists(media_path):
                with open(media_path, "rb") as f:
                    media_bytes = f.read()
                contents.append(types.Part.from_bytes(data=media_bytes, mime_type=mime_type))
            
            if not contents:
                raise ValueError("No text content or media provided for extraction.")
                
            system_prompt = (
                "You are an expert citizen grievance analyzer for Indian constituency management. "
                "Your job is to read or listen/view the complaint, transcribe/translate it to English, "
                "classify it, and extract structured fields. Look closely at the language: if it is Hindi or Bhojpuri "
                "or other Indian regional language, translate it accurately to English but record the detected language. "
                "If an image or audio is attached, extract details from them: look for visual cues of severity, "
                "transcribe voice notes, etc. Ensure the block_name is one of the Varanasi blocks listed in the schema. "
                "If the block name is not explicitly mentioned, look for landmarks (e.g. Babatpur is in Phoolpur, "
                "Rohaniya is in Kashi Vidyapeeth, Sevapuri Bazar is in Sevapuri) to map it, or use 'Unknown'."
            )
            
            response = genai_client.models.generate_content(
                model='gemini-3.1-flash-lite',
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ComplaintExtraction,
                    system_instruction=system_prompt,
                    temperature=0.1
                )
            )
            
            # The SDK parses this directly into the Pydantic model if response_schema is provided
            extracted = response.parsed
            if extracted:
                return extracted.model_dump()
                
        except Exception as e:
            print(f"Gemini API Extraction failed: {e}. Falling back to mock extraction.")
            
    # Mock Fallback Extraction Logic (for developer ease and hackathon speed)
    return _mock_extraction(text_content, media_path)

def cluster_submission(sub: Dict[str, Any], db: DatabaseClient) -> Optional[str]:
    """
    Checks if a new submission belongs to an existing active issue cluster.
    Returns matched issue_id, or None if a new issue needs to be created.
    """
    category = sub.get("category")
    block_name = sub.get("block_name")
    
    if not category or not block_name or block_name == "Unknown":
        return None
        
    # Get all active (Open or Ongoing) issues in the same block and category
    existing_issues = db.get_clustered_issues(category=category, block_name=block_name)
    # Filter only Open or Ongoing
    existing_issues = [i for i in existing_issues if i.get("status") in ["Open", "Ongoing"]]
    
    if not existing_issues:
        return None
        
    genai_client = get_gemini_client()
    if genai_client:
        try:
            issues_list_str = ""
            for idx, issue in enumerate(existing_issues):
                issues_list_str += (
                    f"[{idx}] Issue ID: {issue['issue_id']}\n"
                    f"Title: {issue['representative_title']}\n"
                    f"Summary: {issue['description_summary']}\n"
                    f"Landmark: {issue.get('landmark', '')}\n\n"
                )
                
            prompt = (
                f"We received a new citizen complaint in Category: '{category}', Block: '{block_name}'.\n"
                f"New Complaint Summary: {sub['translated_text']}\n"
                f"New Complaint Landmark: {sub.get('landmark', 'N/A')}\n\n"
                f"Compare this new complaint with the following active issues:\n"
                f"{issues_list_str}"
                f"Decide if the new complaint refers to the EXACT same physical location/issue as one of the existing active issues.\n"
                f"Be conservative: they must match in category, block, and target the same local site (e.g. same school, same road stretch, same pipe leak).\n"
            )
            
            response = genai_client.models.generate_content(
                model='gemini-3.1-flash-lite',
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ClusteringMatch,
                    system_instruction="You are a data deduplication and clustering agent for a public portal. Decide if two reports represent the same issue.",
                    temperature=0.1
                )
            )
            
            match_result = response.parsed
            if match_result and match_result.is_match:
                return match_result.matched_issue_id
                
        except Exception as e:
            print(f"Gemini API Clustering failed: {e}. Falling back to local semantic match.")
            
    # Mock/Local clustering fallback: check if block_name, category, and landmark are highly similar
    for issue in existing_issues:
        landmark_sub = str(sub.get("landmark", "")).lower().strip()
        landmark_issue = str(issue.get("landmark", "")).lower().strip()
        
        # Simple match if landmark is non-empty and contains the same keyword
        if landmark_sub and landmark_issue:
            words_sub = set(landmark_sub.replace(",", " ").replace(".", " ").split())
            words_issue = set(landmark_issue.replace(",", " ").replace(".", " ").split())
            common_words = words_sub.intersection(words_issue)
            # Filter out minor words
            common_words = {w for w in common_words if w not in ["near", "at", "road", "gali", "ward", "village", "temple", "school"]}
            if len(common_words) >= 1:
                return issue["issue_id"]
                
    return None

def _mock_extraction(text_content: Optional[str], media_path: Optional[str]) -> Dict[str, Any]:
    """Generates a high-quality mock extraction when the Gemini API is offline/not configured."""
    text = text_content or ""
    text_lower = text.lower()
    
    # 1. Category extraction
    category = "roads"
    if any(k in text_lower for k in ["पानी", "जल", "water", "pipe", "नल", "leak"]):
        category = "water"
    elif any(k in text_lower for k in ["स्कूल", "school", "शिक्षक", "teacher", "पढ़ाई", "desks", "roof"]):
        category = "education"
    elif any(k in text_lower for k in ["अस्पताल", "hospital", "clinic", "दवाई", "doctor", "इलाज"]):
        category = "health"
    elif any(k in text_lower for k in ["कचरा", "garbage", "नाली", "toilet", "शौचालय", "गंदगी", "sewer"]):
        category = "sanitation"
        
    # 2. Block mapping based on South Delhi landmarks
    block = "Unknown"
    landmark = "N/A"
    if any(k in text_lower for k in ["saket", "साकेत"]):
        block = "Saket"
        landmark = "Saket Court Road"
    elif any(k in text_lower for k in ["hauz khas", "हौज खास", "hk village"]):
        block = "Hauz Khas"
        landmark = "Hauz Khas Village"
    elif any(k in text_lower for k in ["mehrauli", "महरौली", "qutub"]):
        block = "Mehrauli"
        landmark = "Qutub Minar lane"
    elif any(k in text_lower for k in ["sangam vihar", "संगम विहार", "block l", "block k"]):
        block = "Sangam Vihar"
        landmark = "Sangam Vihar Block L"
    elif any(k in text_lower for k in ["kalkaji", "कालकाजी", "nehru place"]):
        block = "Kalkaji"
        landmark = "Kalkaji Extension"
    elif any(k in text_lower for k in ["vasant vihar", "वसंत विहार", "munirka"]):
        block = "Vasant Vihar"
        landmark = "GBSS School Vasant Vihar"
        
    # If block is still Unknown, pick a random block for simulation
    if block == "Unknown":
        import random
        blocks = ["Saket", "Hauz Khas", "Mehrauli", "Sangam Vihar", "Kalkaji", "Vasant Vihar"]
        block = random.choice(blocks)
        landmark = f"Ward No. {random.randint(1, 15)}"

    # 3. Urgency detection
    urgency = "Medium"
    if any(k in text_lower for k in ["urgent", "तुरंत", "खतरनाक", "danger", "accident", "बीमार", "emergency"]):
        urgency = "Critical"
    elif any(k in text_lower for k in ["खराब", "broken", "flow", "problem", "गंदा"]):
        urgency = "High"
        
    # 4. Sentiment
    sentiment = "Negative"
    if "thank" in text_lower or "धन्यवाद" in text_lower:
        sentiment = "Positive"
    elif "neutral" in text_lower:
        sentiment = "Neutral"

    # 5. Language detection
    detected_lang = "English"
    translated = text
    if any(char >= '\u0900' and char <= '\u097F' for char in text):
        detected_lang = "Hindi"
        # Poor-man's mock translation:
        if "पानी" in text:
            translated = f"[Translated from Hindi] Water supply is disrupted because of {text}"
        elif "सड़क" in text or "गड्ढा" in text:
            translated = f"[Translated from Hindi] Road is damaged with deep potholes: {text}"
        elif "स्कूल" in text:
            translated = f"[Translated from Hindi] Primary school needs infrastructure repair: {text}"
        else:
            translated = f"[Translated from Hindi] Grievance regarding {category}: {text}"
            
    # Mock descriptions
    summary = f"Grievance regarding {category} infrastructure at {landmark} in {block} block."
    severity = f"A citizen reports {category} issues causing discomfort. Urgency: {urgency}."

    return {
        "category": category,
        "summary": summary,
        "detected_language": detected_lang,
        "urgency": urgency,
        "sentiment": sentiment,
        "block_name": block,
        "landmark": landmark,
        "severity_cues": severity
    }
