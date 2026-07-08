import os
import math
from datetime import datetime
from typing import Dict, Any, List, Optional
from google import genai
from google.genai import types
from src.schema import DatabaseClient

# Default weights (tunable)
DEFAULT_WEIGHTS = {
    "weight_demand": 0.35,       # Citizen count & urgency
    "weight_deprivation": 0.35,  # Socioeconomic indicators
    "weight_density": 0.15,      # Population density
    "weight_investment": 0.15    # Absence of recent MPLADS funding
}

def get_gemini_client():
    from src.gemini_pipeline import get_gemini_client as init_client
    return init_client()

def calculate_priority_score(
    issue: Dict[str, Any],
    db: DatabaseClient,
    weights: Optional[Dict[str, float]] = None
) -> Dict[str, Any]:
    """
    Calculates the priority score (0-100) for a clustered issue and generates a justification.
    """
    w = weights or DEFAULT_WEIGHTS
    
    # Normalize weights to sum to 1.0 just in case
    total_w = sum(w.values())
    w = {k: v / total_w for k, v in w.items()}
    
    block_name = issue["block_name"]
    category = issue["category"]
    citizen_count = issue.get("citizen_count", 1)
    
    # 1. Fetch Block Demographics & Deprivation
    demographics_list = db.get_block_demographics(block_name)
    if demographics_list:
        demo = demographics_list[0]
        density = demo.get("density", 500)
        pop = demo.get("population", 100000)
        
        # Select correct deprivation indicator
        dep_key = f"deprivation_{category.lower()}"
        # Fallback if category map doesn't exist
        deprivation_val = demo.get(dep_key) or demo.get(f"deprivation_water") or 0.5
    else:
        # Default fallback values if block is unknown
        density = 800
        pop = 150000
        deprivation_val = 0.5
        
    # 2. Demand Signal Score (S_demand)
    # Log scale so that it grows quickly initially and slows down (preventing a single massive campaign from breaking the scale)
    # 1 report = 15 points, 5 reports = 60 points, 10 reports = 85 points, 20+ reports = 100 points
    s_demand = min(100.0, 30.0 * math.log(citizen_count + 1) + 10.0)
    # Adjust for critical urgency
    if issue.get("max_urgency") == "Critical":
        s_demand = min(100.0, s_demand + 15)
    elif issue.get("max_urgency") == "High":
        s_demand = min(100.0, s_demand + 5)
        
    # 3. Deprivation Score (S_deprivation)
    s_deprivation = deprivation_val * 100.0
    
    # 4. Density Score (S_density)
    # Clamped log scale between density 500 (score 0) and 2500 (score 100)
    try:
        log_density = math.log(density)
        log_min = math.log(500)
        log_max = math.log(2500)
        s_density = max(0.0, min(100.0, ((log_density - log_min) / (log_max - log_min)) * 100.0))
    except Exception:
        s_density = 50.0

    # 5. Investment Gap Score (S_investment)
    # Look up historical projects
    mplads = db.get_mplads_history(block_name)
    # Filter by category
    recent_projects = [p for p in mplads if p["category"].lower() == category.lower()]
    
    if not recent_projects:
        # High investment gap: no project in this category in last 5 years
        s_investment = 100.0
        mplads_summary = f"no MPLADS projects in the {category} category have been funded in the block in recent years"
    else:
        # Check recency of project
        years = [p.get("sanction_year", 2020) for p in recent_projects]
        max_year = max(years)
        current_year = datetime.now().year
        diff = current_year - max_year
        
        if diff <= 1:
            # Project funded last year or this year: low gap (priority should be lowered)
            s_investment = 20.0
            mplads_summary = f"an MPLADS project in the {category} category was sanctioned recently in {max_year}"
        elif diff <= 3:
            s_investment = 50.0
            mplads_summary = f"an MPLADS project in the {category} category was sanctioned in {max_year} (medium gap)"
        else:
            s_investment = 80.0
            mplads_summary = f"the last sanctioned MPLADS project in the {category} category was in {max_year}"

    # 6. Weighted Priority Score Calculation
    priority_score = (
        w["weight_demand"] * s_demand +
        w["weight_deprivation"] * s_deprivation +
        w["weight_density"] * s_density +
        w["weight_investment"] * s_investment
    )
    # Ensure it's capped between 0 and 100
    priority_score = round(max(0.0, min(100.0, priority_score)), 1)
    
    # 7. Generate Justification
    justification = _generate_justification(
        category=category,
        block_name=block_name,
        citizen_count=citizen_count,
        deprivation=deprivation_val,
        density=density,
        mplads_summary=mplads_summary,
        priority_score=priority_score
    )
    
    # Coordinates of sub-divisions in South Delhi (for map markers)
    coords = {
        "Hauz Khas": (28.5494, 77.2001),
        "Saket": (28.5244, 77.2104),
        "Mehrauli": (28.5190, 77.1820),
        "Sangam Vihar": (28.5020, 77.2415),
        "Kalkaji": (28.5401, 77.2588),
        "Vasant Vihar": (28.5583, 77.1631)
    }
    lat, lng = coords.get(block_name, (28.5355, 77.2090)) # Default South Delhi centroid
    
    # Update issue dict
    updated_issue = issue.copy()
    updated_issue["priority_score"] = priority_score
    updated_issue["justification"] = justification
    updated_issue["lat"] = lat
    updated_issue["lng"] = lng
    updated_issue["updated_at"] = datetime.now().isoformat()
    
    return updated_issue

def _generate_justification(
    category: str,
    block_name: str,
    citizen_count: int,
    deprivation: float,
    density: int,
    mplads_summary: str,
    priority_score: float
) -> str:
    """Generates an explainable priority justification using Gemini or a rule-based template."""
    genai_client = get_gemini_client()
    
    if genai_client:
        try:
            prompt = (
                f"Synthesize a brief, professional one-sentence justification for the constituency development dashboard.\n"
                f"Category: {category}\n"
                f"Block: {block_name}\n"
                f"Citizen Grievances: {citizen_count}\n"
                f"Socioeconomic Deprivation Index for this sector: {deprivation:.2f} (scale 0-1, where higher is worse)\n"
                f"Block Population Density: {density} per sq km\n"
                f"MPLADS Spend History: {mplads_summary}\n"
                f"Priority Score: {priority_score}/100\n\n"
                f"Rule: Keep it under 35 words. You MUST cite the number of grievances, the deprivation index, and the funding gap explicitly. "
                f"Example: 'Priority score of 84.5 is driven by {citizen_count} complaints in {block_name}, a high sector deprivation index of {deprivation:.2f}, and zero MPLADS funding since 2021.'"
            )
            
            response = genai_client.models.generate_content(
                model='gemini-3.1-flash-lite',
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    max_output_tokens=80
                )
            )
            
            txt = response.text.strip()
            if txt:
                # Remove quotes if Gemini wrapped them
                if txt.startswith('"') and txt.endswith('"'):
                    txt = txt[1:-1]
                return txt
        except Exception as e:
            print(f"Gemini justification failed: {e}. Using template fallback.")
            
    # Rule-based fallback template (still highly informative)
    dep_text = "high" if deprivation > 0.6 else ("moderate" if deprivation > 0.4 else "low")
    just = (
        f"Priority score of {priority_score}/100 is driven by {citizen_count} complaints in {block_name}, "
        f"a {dep_text} {category} deprivation index of {deprivation:.2f}, and because {mplads_summary}."
    )
    return just
