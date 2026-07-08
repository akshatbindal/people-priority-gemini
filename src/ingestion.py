import os
import uuid
from datetime import datetime
from typing import Dict, Any, Optional
from src.schema import DatabaseClient
from src.gemini_pipeline import extract_complaint_details, cluster_submission
from src.scoring import calculate_priority_score

def process_single_grievance(
    payload: Dict[str, Any], 
    db: DatabaseClient,
    weights: Optional[Dict[str, float]] = None
) -> Dict[str, Any]:
    """
    Core pipeline to process a single citizen submission:
    1. Extract structured fields from text/audio/image payload.
    2. Save raw submission.
    3. Match to an existing clustered issue (deduplication) or create a new one.
    4. Compute priority score & generate justification.
    5. Save/update clustered issue and link raw submission.
    """
    submission_id = payload.get("submission_id") or f"SUB-{str(uuid.uuid4())[:8].upper()}"
    user_id = payload.get("user_id") or f"USER-{str(uuid.uuid4())[:8].upper()}"
    timestamp = payload.get("timestamp") or datetime.now().isoformat()
    message_type = payload.get("message_type", "text")
    original_text = payload.get("text_content") or ""
    media_path = payload.get("media_path")
    mime_type = payload.get("mime_type")
    
    # Step 1: Call Gemini to extract details from grievance text & media
    extraction = extract_complaint_details(
        text_content=original_text,
        media_path=media_path,
        mime_type=mime_type
    )
    
    # Build raw submission dict
    raw_sub = {
        "submission_id": submission_id,
        "user_id": user_id,
        "timestamp": timestamp,
        "message_type": message_type,
        "original_text": original_text,
        "detected_language": extraction.get("detected_language", "English"),
        "translated_text": extraction.get("summary", original_text),
        "category": extraction.get("category", "roads"),
        "urgency": extraction.get("urgency", "Medium"),
        "sentiment": extraction.get("sentiment", "Negative"),
        "block_name": extraction.get("block_name", "Unknown"),
        "landmark": extraction.get("landmark", "N/A"),
        "severity_cues": extraction.get("severity_cues", ""),
        "media_url": media_path or "",  # In production, this would be a GCS link
        "issue_id": ""  # Linked after clustering
    }
    
    # Step 2: Write raw submission (without issue_id first)
    db.insert_raw_submission(raw_sub)
    
    # Step 3: Run Clustering Logic
    matched_issue_id = cluster_submission(raw_sub, db)
    
    if matched_issue_id:
        # Existing issue cluster found!
        # Fetch the issue details
        issues = db.get_clustered_issues()
        matched_issue = next((i for i in issues if i["issue_id"] == matched_issue_id), None)
        
        if matched_issue:
            # Increment citizen count
            matched_issue["citizen_count"] += 1
            
            # Update max urgency if the new one is higher
            urgency_ranks = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}
            new_rank = urgency_ranks.get(raw_sub["urgency"], 2)
            old_rank = urgency_ranks.get(matched_issue["max_urgency"], 2)
            if new_rank > old_rank:
                matched_issue["max_urgency"] = raw_sub["urgency"]
                
            # Append summary info or keep description robust
            # Recalculate priority score & justification
            scored_issue = calculate_priority_score(matched_issue, db, weights=weights)
            
            # Save updated issue
            db.update_clustered_issue(scored_issue)
            issue_id = matched_issue_id
        else:
            # Fallback: create new if fetch failed
            issue_id = _create_new_issue_cluster(raw_sub, db, weights=weights)
    else:
        # No matching issue found. Create a new cluster.
        issue_id = _create_new_issue_cluster(raw_sub, db, weights=weights)
        
    # Step 4: Link raw submission to the final issue cluster ID
    db.update_raw_submission_issue_id(submission_id, issue_id)
    raw_sub["issue_id"] = issue_id
    
    # Return both for debugging
    return {
        "submission": raw_sub,
        "issue_id": issue_id
    }

def _create_new_issue_cluster(sub: Dict[str, Any], db: DatabaseClient, weights: Optional[Dict[str, float]] = None) -> str:
    """Helper to instantiate and save a new clustered issue."""
    issue_id = f"ISS-{str(uuid.uuid4())[:8].upper()}"
    
    new_issue = {
        "issue_id": issue_id,
        "block_name": sub["block_name"],
        "category": sub["category"],
        "landmark": sub["landmark"],
        "representative_title": f"{sub['category'].capitalize()} issue near {sub['landmark']}",
        "description_summary": sub["translated_text"],
        "citizen_count": 1,
        "max_urgency": sub["urgency"],
        "priority_score": 0.0,  # Calculated in next step
        "justification": "",
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "status": "Open",
        "lat": 25.3176,
        "lng": 82.9739
    }
    
    # Calculate score & justification
    scored_issue = calculate_priority_score(new_issue, db, weights=weights)
    
    # Save to DB
    db.insert_clustered_issue(scored_issue)
    
    return issue_id
