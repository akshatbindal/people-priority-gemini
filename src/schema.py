import os
import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

# Conditionally import GCP clients to allow fast loading and local SQLite running without SDKs installed
bigquery = None
firestore = None

def import_gcp_libs():
    global bigquery, firestore
    if bigquery is None or firestore is None:
        try:
            from google.cloud import bigquery as bq
            from google.cloud import firestore as fs
            bigquery = bq
            firestore = fs
        except ImportError:
            print("GCP client libraries not fully installed. Falling back to local modes.")

SQLITE_DB_PATH = os.path.join(os.path.dirname(__file__), "peoples_priorities.db")

class DatabaseClient:
    def __init__(self, use_local_db: bool = True, use_firestore: bool = False, project_id: Optional[str] = None, dataset_name: Optional[str] = None):
        self.use_local_db = use_local_db
        self.use_firestore = use_firestore
        self.project_id = project_id or os.getenv("GCP_PROJECT_ID", "company-results")
        self.dataset_name = dataset_name or os.getenv("GCP_BIGQUERY_DATASET", "peoples_priorities")
        
        if self.use_firestore:
            import_gcp_libs()
            if firestore:
                self.firestore_client = firestore.Client(project=self.project_id)
                print(f"Initialized Firestore Client (Project: {self.project_id})")
            else:
                print("Error: google-cloud-firestore not installed. Falling back to SQLite.")
                self.use_firestore = False
                self.use_local_db = True
        elif not self.use_local_db:
            import_gcp_libs()
            if bigquery:
                self.bq_client = bigquery.Client(project=self.project_id)
                self.dataset_ref = self.bq_client.dataset(self.dataset_name)
                print(f"Initialized BigQuery Client (Project: {self.project_id})")
            else:
                print("Error: google-cloud-bigquery not installed. Falling back to SQLite.")
                self.use_local_db = True

    def initialize_database(self):
        """Initializes tables/collections for SQLite, BigQuery, or Firestore."""
        if self.use_firestore:
            print("Firestore database mode active. Collections will be auto-created on document insert.")
        elif self.use_local_db:
            self._init_sqlite()
        else:
            self._init_bigquery()

    def _init_sqlite(self):
        conn = sqlite3.connect(SQLITE_DB_PATH)
        cursor = conn.cursor()
        
        # 1. Blocks demographics
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS blocks_demographics (
                block_name TEXT PRIMARY KEY,
                population INTEGER,
                density INTEGER,
                deprivation_water REAL,
                deprivation_health REAL,
                deprivation_education REAL,
                deprivation_roads REAL,
                deprivation_sanitation REAL
            )
        """)
        
        # 2. MPLADS history
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS mplads_history (
                project_id TEXT PRIMARY KEY,
                block_name TEXT,
                category TEXT,
                description TEXT,
                sanctioned_amount_inr INTEGER,
                sanction_year INTEGER,
                status TEXT
            )
        """)
        
        # 3. Raw submissions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS raw_submissions (
                submission_id TEXT PRIMARY KEY,
                user_id TEXT,
                timestamp TEXT,
                message_type TEXT,
                original_text TEXT,
                detected_language TEXT,
                translated_text TEXT,
                category TEXT,
                urgency TEXT,
                sentiment TEXT,
                block_name TEXT,
                landmark TEXT,
                severity_cues TEXT,
                media_url TEXT,
                issue_id TEXT
            )
        """)
        
        # 4. Clustered issues
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clustered_issues (
                issue_id TEXT PRIMARY KEY,
                block_name TEXT,
                category TEXT,
                landmark TEXT,
                representative_title TEXT,
                description_summary TEXT,
                citizen_count INTEGER,
                max_urgency TEXT,
                priority_score REAL,
                justification TEXT,
                created_at TEXT,
                updated_at TEXT,
                status TEXT,
                lat REAL,
                lng REAL
            )
        """)
        
        conn.commit()
        conn.close()
        print("SQLite tables verified/created.")

    def _init_bigquery(self):
        if not bigquery:
            return
            
        dataset = bigquery.Dataset(self.dataset_ref)
        dataset.location = os.getenv("GCP_REGION", "us-central1")
        try:
            self.bq_client.create_dataset(dataset, exists_ok=True)
            print(f"BigQuery Dataset {self.dataset_name} verified/created.")
        except Exception as e:
            print(f"Error creating BigQuery dataset: {e}")

        def create_bq_table(table_id: str, schema: List[Any]):
            table_ref = self.dataset_ref.table(table_id)
            table = bigquery.Table(table_ref, schema=schema)
            try:
                self.bq_client.create_table(table, exists_ok=True)
                print(f"BigQuery Table {table_id} verified/created.")
            except Exception as e:
                print(f"Error creating BigQuery table {table_id}: {e}")

        # 1. Blocks demographics
        create_bq_table("blocks_demographics", [
            bigquery.SchemaField("block_name", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("population", "INTEGER", mode="NULLABLE"),
            bigquery.SchemaField("density", "INTEGER", mode="NULLABLE"),
            bigquery.SchemaField("deprivation_water", "FLOAT", mode="NULLABLE"),
            bigquery.SchemaField("deprivation_health", "FLOAT", mode="NULLABLE"),
            bigquery.SchemaField("deprivation_education", "FLOAT", mode="NULLABLE"),
            bigquery.SchemaField("deprivation_roads", "FLOAT", mode="NULLABLE"),
            bigquery.SchemaField("deprivation_sanitation", "FLOAT", mode="NULLABLE"),
        ])

        # 2. MPLADS history
        create_bq_table("mplads_history", [
            bigquery.SchemaField("project_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("block_name", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("category", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("description", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("sanctioned_amount_inr", "INTEGER", mode="NULLABLE"),
            bigquery.SchemaField("sanction_year", "INTEGER", mode="NULLABLE"),
            bigquery.SchemaField("status", "STRING", mode="NULLABLE"),
        ])

        # 3. Raw submissions
        create_bq_table("raw_submissions", [
            bigquery.SchemaField("submission_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("user_id", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("timestamp", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("message_type", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("original_text", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("detected_language", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("translated_text", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("category", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("urgency", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("sentiment", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("block_name", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("landmark", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("severity_cues", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("media_url", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("issue_id", "STRING", mode="NULLABLE"),
        ])

        # 4. Clustered issues
        create_bq_table("clustered_issues", [
            bigquery.SchemaField("issue_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("block_name", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("category", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("landmark", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("representative_title", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("description_summary", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("citizen_count", "INTEGER", mode="NULLABLE"),
            bigquery.SchemaField("max_urgency", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("priority_score", "FLOAT", mode="NULLABLE"),
            bigquery.SchemaField("justification", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("created_at", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("updated_at", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("status", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("lat", "FLOAT", mode="NULLABLE"),
            bigquery.SchemaField("lng", "FLOAT", mode="NULLABLE"),
        ])

    def insert_block_demographics(self, blocks: List[Dict[str, Any]]):
        if self.use_firestore:
            for b in blocks:
                self.firestore_client.collection("blocks_demographics").document(b["block_name"]).set(b)
        elif self.use_local_db:
            conn = sqlite3.connect(SQLITE_DB_PATH)
            cursor = conn.cursor()
            for b in blocks:
                cursor.execute("""
                    INSERT OR REPLACE INTO blocks_demographics 
                    (block_name, population, density, deprivation_water, deprivation_health, deprivation_education, deprivation_roads, deprivation_sanitation)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    b["block_name"], b["population"], b["density"], 
                    b["deprivation_water"], b["deprivation_health"], b["deprivation_education"], 
                    b["deprivation_roads"], b["deprivation_sanitation"]
                ))
            conn.commit()
            conn.close()
        else:
            table_id = f"{self.project_id}.{self.dataset_name}.blocks_demographics"
            errors = self.bq_client.insert_rows_json(table_id, blocks)
            if errors:
                raise RuntimeError(f"Error inserting BQ blocks: {errors}")

    def insert_mplads_history(self, projects: List[Dict[str, Any]]):
        if self.use_firestore:
            for p in projects:
                self.firestore_client.collection("mplads_history").document(p["project_id"]).set(p)
        elif self.use_local_db:
            conn = sqlite3.connect(SQLITE_DB_PATH)
            cursor = conn.cursor()
            for p in projects:
                cursor.execute("""
                    INSERT OR REPLACE INTO mplads_history 
                    (project_id, block_name, category, description, sanctioned_amount_inr, sanction_year, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    p["project_id"], p["block_name"], p["category"], 
                    p["description"], p["sanctioned_amount_inr"], p["sanction_year"], p["status"]
                ))
            conn.commit()
            conn.close()
        else:
            table_id = f"{self.project_id}.{self.dataset_name}.mplads_history"
            errors = self.bq_client.insert_rows_json(table_id, projects)
            if errors:
                raise RuntimeError(f"Error inserting BQ MPLADS: {errors}")

    def insert_raw_submission(self, sub: Dict[str, Any]):
        if self.use_firestore:
            self.firestore_client.collection("raw_submissions").document(sub["submission_id"]).set(sub)
        elif self.use_local_db:
            conn = sqlite3.connect(SQLITE_DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO raw_submissions 
                (submission_id, user_id, timestamp, message_type, original_text, 
                 detected_language, translated_text, category, urgency, sentiment, 
                 block_name, landmark, severity_cues, media_url, issue_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sub["submission_id"], sub["user_id"], sub["timestamp"], sub["message_type"],
                sub["original_text"], sub["detected_language"], sub["translated_text"],
                sub["category"], sub["urgency"], sub["sentiment"], sub["block_name"],
                sub["landmark"], sub["severity_cues"], sub["media_url"], sub["issue_id"]
            ))
            conn.commit()
            conn.close()
        else:
            table_id = f"{self.project_id}.{self.dataset_name}.raw_submissions"
            errors = self.bq_client.insert_rows_json(table_id, [sub])
            if errors:
                raise RuntimeError(f"Error inserting BQ submission: {errors}")

    def update_raw_submission_issue_id(self, submission_id: str, issue_id: str):
        if self.use_firestore:
            self.firestore_client.collection("raw_submissions").document(submission_id).update({"issue_id": issue_id})
        elif self.use_local_db:
            conn = sqlite3.connect(SQLITE_DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE raw_submissions SET issue_id = ? WHERE submission_id = ?
            """, (issue_id, submission_id))
            conn.commit()
            conn.close()
        else:
            query = f"""
                UPDATE `{self.project_id}.{self.dataset_name}.raw_submissions`
                SET issue_id = @issue_id
                WHERE submission_id = @submission_id
            """
            job_config = bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ScalarQueryParameter("issue_id", "STRING", issue_id),
                    bigquery.ScalarQueryParameter("submission_id", "STRING", submission_id),
                ]
            )
            self.bq_client.query(query, job_config=job_config).result()

    def get_raw_submissions(self, issue_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if self.use_firestore:
            col = self.firestore_client.collection("raw_submissions")
            if issue_id:
                docs = col.where("issue_id", "==", issue_id).stream()
            else:
                docs = col.stream()
            return [d.to_dict() for d in docs]
        elif self.use_local_db:
            conn = sqlite3.connect(SQLITE_DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            if issue_id:
                cursor.execute("SELECT * FROM raw_submissions WHERE issue_id = ?", (issue_id,))
            else:
                cursor.execute("SELECT * FROM raw_submissions")
            rows = cursor.fetchall()
            conn.close()
            return [dict(r) for r in rows]
        else:
            query = f"SELECT * FROM `{self.project_id}.{self.dataset_name}.raw_submissions`"
            if issue_id:
                query += f" WHERE issue_id = '{issue_id}'"
            query_job = self.bq_client.query(query)
            return [dict(row) for row in query_job.result()]

    def insert_clustered_issue(self, issue: Dict[str, Any]):
        if self.use_firestore:
            self.firestore_client.collection("clustered_issues").document(issue["issue_id"]).set(issue)
        elif self.use_local_db:
            conn = sqlite3.connect(SQLITE_DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO clustered_issues 
                (issue_id, block_name, category, landmark, representative_title, description_summary, 
                 citizen_count, max_urgency, priority_score, justification, created_at, updated_at, status, lat, lng)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                issue["issue_id"], issue["block_name"], issue["category"], issue.get("landmark", "N/A"), issue["representative_title"],
                issue["description_summary"], issue["citizen_count"], issue["max_urgency"],
                issue["priority_score"], issue["justification"], issue["created_at"],
                issue["updated_at"], issue["status"], issue["lat"], issue["lng"]
            ))
            conn.commit()
            conn.close()
        else:
            table_id = f"{self.project_id}.{self.dataset_name}.clustered_issues"
            errors = self.bq_client.insert_rows_json(table_id, [issue])
            if errors:
                raise RuntimeError(f"Error inserting BQ clustered issue: {errors}")

    def update_clustered_issue(self, issue: Dict[str, Any]):
        if self.use_firestore:
            self.insert_clustered_issue(issue)
        elif self.use_local_db:
            self.insert_clustered_issue(issue)
        else:
            query = f"""
                UPDATE `{self.project_id}.{self.dataset_name}.clustered_issues`
                SET landmark = @landmark,
                    representative_title = @title,
                    description_summary = @desc,
                    citizen_count = @count,
                    max_urgency = @urgency,
                    priority_score = @score,
                    justification = @just,
                    updated_at = @updated,
                    status = @status,
                    lat = @lat,
                    lng = @lng
                WHERE issue_id = @issue_id
            """
            job_config = bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ScalarQueryParameter("landmark", "STRING", issue.get("landmark", "N/A")),
                    bigquery.ScalarQueryParameter("title", "STRING", issue["representative_title"]),
                    bigquery.ScalarQueryParameter("desc", "STRING", issue["description_summary"]),
                    bigquery.ScalarQueryParameter("count", "INTEGER", issue["citizen_count"]),
                    bigquery.ScalarQueryParameter("urgency", "STRING", issue["max_urgency"]),
                    bigquery.ScalarQueryParameter("score", "FLOAT", issue["priority_score"]),
                    bigquery.ScalarQueryParameter("just", "STRING", issue["justification"]),
                    bigquery.ScalarQueryParameter("updated", "STRING", issue["updated_at"]),
                    bigquery.ScalarQueryParameter("status", "STRING", issue["status"]),
                    bigquery.ScalarQueryParameter("lat", "FLOAT", issue["lat"]),
                    bigquery.ScalarQueryParameter("lng", "FLOAT", issue["lng"]),
                    bigquery.ScalarQueryParameter("issue_id", "STRING", issue["issue_id"]),
                ]
            )
            self.bq_client.query(query, job_config=job_config).result()

    def get_clustered_issues(self, category: Optional[str] = None, block_name: Optional[str] = None) -> List[Dict[str, Any]]:
        if self.use_firestore:
            col = self.firestore_client.collection("clustered_issues")
            query = col
            if category:
                query = query.where("category", "==", category)
            if block_name:
                query = query.where("block_name", "==", block_name)
            docs = query.stream()
            res = [d.to_dict() for d in docs]
            # Sort descending by priority_score
            res.sort(key=lambda x: x.get("priority_score", 0.0), reverse=True)
            return res
        elif self.use_local_db:
            conn = sqlite3.connect(SQLITE_DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            query = "SELECT * FROM clustered_issues WHERE 1=1"
            params = []
            if category:
                query += " AND category = ?"
                params.append(category)
            if block_name:
                query += " AND block_name = ?"
                params.append(block_name)
            query += " ORDER BY priority_score DESC"
            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()
            return [dict(r) for r in rows]
        else:
            query = f"SELECT * FROM `{self.project_id}.{self.dataset_name}.clustered_issues` WHERE 1=1"
            if category:
                query += f" AND category = '{category}'"
            if block_name:
                query += f" AND block_name = '{block_name}'"
            query += " ORDER BY priority_score DESC"
            query_job = self.bq_client.query(query)
            return [dict(row) for row in query_job.result()]

    def get_block_demographics(self, block_name: Optional[str] = None) -> List[Dict[str, Any]]:
        if self.use_firestore:
            col = self.firestore_client.collection("blocks_demographics")
            if block_name:
                doc = col.document(block_name).get()
                return [doc.to_dict()] if doc.exists else []
            else:
                return [d.to_dict() for d in col.stream()]
        elif self.use_local_db:
            conn = sqlite3.connect(SQLITE_DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            if block_name:
                cursor.execute("SELECT * FROM blocks_demographics WHERE block_name = ?", (block_name,))
            else:
                cursor.execute("SELECT * FROM blocks_demographics")
            rows = cursor.fetchall()
            conn.close()
            return [dict(r) for r in rows]
        else:
            query = f"SELECT * FROM `{self.project_id}.{self.dataset_name}.blocks_demographics`"
            if block_name:
                query += f" WHERE block_name = '{block_name}'"
            query_job = self.bq_client.query(query)
            return [dict(row) for row in query_job.result()]

    def get_mplads_history(self, block_name: Optional[str] = None) -> List[Dict[str, Any]]:
        if self.use_firestore:
            col = self.firestore_client.collection("mplads_history")
            if block_name:
                docs = col.where("block_name", "==", block_name).stream()
            else:
                docs = col.stream()
            return [d.to_dict() for d in docs]
        elif self.use_local_db:
            conn = sqlite3.connect(SQLITE_DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            if block_name:
                cursor.execute("SELECT * FROM mplads_history WHERE block_name = ?", (block_name,))
            else:
                cursor.execute("SELECT * FROM mplads_history")
            rows = cursor.fetchall()
            conn.close()
            return [dict(r) for r in rows]
        else:
            query = f"SELECT * FROM `{self.project_id}.{self.dataset_name}.mplads_history`"
            if block_name:
                query += f" WHERE block_name = '{block_name}'"
            query_job = self.bq_client.query(query)
            return [dict(row) for row in query_job.result()]

    def clear_tables(self):
        """Clears dynamic grievance/issues tables to restart demo state."""
        if self.use_firestore:
            def delete_collection(coll_ref, batch_size=50):
                docs = coll_ref.limit(batch_size).stream()
                deleted = 0
                for doc in docs:
                    doc.reference.delete()
                    deleted += 1
                if deleted >= batch_size:
                    return delete_collection(coll_ref, batch_size)
            delete_collection(self.firestore_client.collection("raw_submissions"))
            delete_collection(self.firestore_client.collection("clustered_issues"))
            print("Firestore collections cleared.")
        elif self.use_local_db:
            conn = sqlite3.connect(SQLITE_DB_PATH)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM raw_submissions")
            cursor.execute("DELETE FROM clustered_issues")
            conn.commit()
            conn.close()
            print("SQLite dynamic tables cleared.")
        else:
            self.bq_client.query(f"DELETE FROM `{self.project_id}.{self.dataset_name}.raw_submissions` WHERE 1=1").result()
            self.bq_client.query(f"DELETE FROM `{self.project_id}.{self.dataset_name}.clustered_issues` WHERE 1=1").result()
            print("BigQuery dynamic tables cleared.")
