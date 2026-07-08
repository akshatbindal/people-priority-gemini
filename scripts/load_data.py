import json
import os
import sys
from dotenv import load_dotenv

# Ensure workspace root is in path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()

from src.schema import DatabaseClient
from src.ingestion import process_single_grievance
from scripts.generate_demo_data import generate_mock_grievances

def load_all_mock_data():
    use_local = os.getenv("USE_LOCAL_DB", "true").lower() == "true"
    use_firestore = os.getenv("USE_FIRESTORE", "false").lower() == "true"
    db = DatabaseClient(use_local_db=use_local, use_firestore=use_firestore)
    
    print(f"Initializing database... (Local DB Mode: {use_local})")
    db.initialize_database()
    
    # 1. Load Blocks Demographics
    blocks_file = os.path.join("src", "data", "blocks_data.json")
    if os.path.exists(blocks_file):
        with open(blocks_file, "r", encoding="utf-8") as f:
            blocks = json.load(f)
        print(f"Loading {len(blocks)} block demographic profiles...")
        db.insert_block_demographics(blocks)
    else:
        print(f"Error: {blocks_file} not found!")
        return

    # 2. Load MPLADS historical projects
    mplads_file = os.path.join("src", "data", "mplads_data.json")
    if os.path.exists(mplads_file):
        with open(mplads_file, "r", encoding="utf-8") as f:
            projects = json.load(f)
        print(f"Loading {len(projects)} historical MPLADS works...")
        db.insert_mplads_history(projects)
    else:
        print(f"Error: {mplads_file} not found!")
        return

    # 3. Clear previous mock submissions & clustered issues to start clean
    print("Clearing prior submissions and issue tables...")
    db.clear_tables()

    # 4. Generate submissions file if not exists
    subs_file = os.path.join("src", "data", "mock_submissions.json")
    if not os.path.exists(subs_file):
        print("Mock submissions file not found. Generating fresh demo data...")
        generate_mock_grievances()
        
    with open(subs_file, "r", encoding="utf-8") as f:
        submissions = json.load(f)
        
    # Temporarily remove GEMINI_API_KEY from env during seeding to run at high speed and avoid 429 quota errors
    original_api_key = os.environ.pop("GEMINI_API_KEY", None)
    original_adc = os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
    
    print(f"Starting ingestion pipeline for {len(submissions)} citizen complaints...")
    print("This will extract details, translate Bhojpuri/Hindi, perform semantic clustering, and calculate priority scores.")
    print("Seeding runs in HIGH-SPEED offline simulation mode to preserve your Gemini API quota.")
    
    count = 0
    total = len(submissions)
    
    for sub in submissions:
        count += 1
        if count % 20 == 0 or count == 1:
            print(f"Ingesting complaint {count}/{total}: ID {sub['submission_id']} ({sub['message_type']})")
            
        try:
            process_single_grievance(sub, db)
        except Exception as e:
            print(f"Error processing submission {sub['submission_id']}: {e}")
            
    # Restore credentials for subsequent runtime use
    if original_api_key:
        os.environ["GEMINI_API_KEY"] = original_api_key
    if original_adc:
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = original_adc
        
    print(f"\nSuccess! Ingested {count} complaints into the database.")
    
    # Query final counts for validation
    issues = db.get_clustered_issues()
    raw_count = len(db.get_raw_submissions())
    print(f"Final Database State:")
    print(f" - Clustered Issues: {len(issues)}")
    print(f" - Raw Submissions: {raw_count}")
    if len(issues) > 0:
        print(f" - Top Ranked Issue: {issues[0]['representative_title']} (Priority Score: {issues[0]['priority_score']})")

if __name__ == "__main__":
    load_all_mock_data()
