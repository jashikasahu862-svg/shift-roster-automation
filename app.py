import streamlit as st
import pandas as pd
from datetime import datetime, timezone, timedelta
import json
import os
import threading
import smtplib
from email.mime.text import MIMEText
import requests
import random
import uuid
from azure.cosmos import CosmosClient, PartitionKey

# Page Configuration & Professional Styling
st.set_page_config(
    page_title="BM Infotrade - Shift Roster Console",
    page_icon="📅",
    layout="wide"
)

st.markdown("""
    <style>
    .block-container { padding-top: 1.2rem !important; padding-bottom: 2rem !important; max-width: 1400px; }
    header[data-testid="stHeader"] { background: transparent; height: 2.5rem; }
    div[data-testid="stSidebarUserContent"] { padding-top: 1rem; }
    hr { margin: 1rem 0 !important; }

    .brand-bar { display: flex; align-items: center; justify-content: flex-start;
        padding: 0 0 12px 0; border-bottom: 1px solid rgba(128,128,128,0.25); margin-bottom: 14px; }

    .page-title-row { display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px; }
    .page-title { font-size: 28px; font-weight: 800; line-height: 1.2; margin: 0; }
    .page-sub { font-size: 13px; opacity: 0.65; margin-top: 3px; }
    .live-badge { background: rgba(225,29,46,0.12); color: #E11D2E; border: 1px solid rgba(225,29,46,0.4);
        font-size: 12px; font-weight: 700; padding: 5px 12px; border-radius: 999px; white-space: nowrap; }
    @media (max-width: 700px) {
        .page-title { font-size: 21px; }
        .live-badge { display: none; }
    }

    div[data-testid="stMetric"] { background: rgba(128,128,128,0.08); border: 1px solid rgba(128,128,128,0.25);
        border-left: 4px solid #E11D2E; border-radius: 10px; padding: 14px 18px; }
    div[data-testid="stMetricValue"] { font-size: 1.7rem; font-weight: 700; }
    div[data-testid="stMetricLabel"] p { font-size: 0.85rem; opacity: 0.8; }

    .portal-head { background: rgba(225,29,46,0.08); border: 1px solid rgba(225,29,46,0.30);
        border-radius: 10px; padding: 10px 14px; margin: 4px 0 10px 0; }
    .portal-title { font-size: 15px; font-weight: 700; }
    .portal-sub { font-size: 11.5px; opacity: 0.7; margin-top: 2px; }
    .admin-active { background: rgba(34,197,94,0.12); border: 1px solid rgba(34,197,94,0.40);
        border-radius: 10px; padding: 10px 14px; margin: 4px 0 8px 0; }
    .admin-active .a-title { font-size: 14px; font-weight: 700; color: #16A34A; }
    .admin-active .a-sub { font-size: 11.5px; opacity: 0.75; margin-top: 2px; }

    .stButton>button { width: 100%; border-radius: 8px; font-weight: 600; transition: all 0.15s ease; }
    .stButton>button:hover { border-color: #E11D2E; color: #E11D2E; }
    div[data-testid="stDataFrame"] { border-radius: 10px; overflow: hidden; }
    h2, h3 { font-weight: 700 !important; }
    </style>
""", unsafe_allow_html=True)

ADMIN_EMAILS = ["jashikasahu862@gmail.com", "yogesh@bminfotradegroup.com", "jashika.sahu@bminfotradegroup.com"]
APP_URL = "[https://shift-roster-automation-nrg8ndrrz2jdtbml6txg4q.streamlit.app](https://shift-roster-automation-nrg8ndrrz2jdtbml6txg4q.streamlit.app)"

@st.cache_resource
def init_cosmos():
    try:
        uri = st.secrets.get("COSMOS_URI", os.environ.get("COSMOS_URI", ""))
        key = st.secrets.get("COSMOS_KEY", os.environ.get("COSMOS_KEY", ""))
        if not uri or not key:
            return None
        client = CosmosClient(uri, credential=key)
        db = client.create_database_if_not_exists(id="BMShiftDB")
        containers = {
            "roster": db.create_container_if_not_exists(id="roster", partition_key=PartitionKey(path="/id")),
            "passwords": db.create_container_if_not_exists(id="passwords", partition_key=PartitionKey(path="/id")),
            "punch_records": db.create_container_if_not_exists(id="punch_records", partition_key=PartitionKey(path="/id")),
            "pending_requests": db.create_container_if_not_exists(id="pending_requests", partition_key=PartitionKey(path="/id")),
            "audit_logs": db.create_container_if_not_exists(id="audit_logs", partition_key=PartitionKey(path="/id")),
        }
        return containers
    except Exception:
        return None

cosmos_db = init_cosmos()

ROSTER_FILE = "roster_data.json"
PASSWORDS_FILE = "emp_passwords.json"

DEFAULT_EMPLOYEE_PASSWORDS = {
    "Deepak": "Deepak@123",
    "Jashika": "Jashika@123",
    "Nitin": "Nitin@123",
    "Pravin": "Pravin@123",
    "Pritam": "Pritam@123",
    "Rajat Kumawat": "Rajat@123"
}

DEFAULT_ROSTER_DATA = [
    {"Employee": "Deepak", "Email": "Deepak.bairwa@bminfotradegroup.com", "Regular Shift": "10:00 AM – 7:00 PM", "Weekly Off": "Sunday", "Status": "Working", "Replacement": "None"},
    {"Employee": "Jashika", "Email": "jashika.sahu@bminfotradegroup.com", "Regular Shift": "2:00 PM – 11:00 PM", "Weekly Off": "Thursday", "Status": "Working", "Replacement": "None"},
    {"Employee": "Nitin", "Email": "nitin@bminfotradegroup.com", "Regular Shift": "6:00 AM – 3:00 PM", "Weekly Off": "Tuesday", "Status": "Working", "Replacement": "None"},
    {"Employee": "Pravin", "Email": "pravin@bminfotradegroup.com", "Regular Shift": "10:00 PM – 7:00 AM", "Weekly Off": "Saturday", "Status": "Working", "Replacement": "None"},
    {"Employee": "Pritam", "Email": "pritam@bminfotradegroup.com", "Regular Shift": "10:00 AM – 7:00 PM", "Weekly Off": "Sunday", "Status": "Working", "Replacement": "None"},
    {"Employee": "Rajat Kumawat", "Email": "rajat.kumawat@bminfotradegroup.com", "Regular Shift": "2:00 PM – 11:00 PM", "Weekly Off": "Thursday", "Status": "Working", "Replacement": "None"}
]

def load_employee_passwords():
    if cosmos_db:
        try:
            items = list(cosmos_db["passwords"].read_all_items())
            if items:
                return {item["id"]: item["passkey"] for item in items}
            else:
                for emp, pw in DEFAULT_EMPLOYEE_PASSWORDS.items():
                    cosmos_db["passwords"].upsert_item({"id": emp, "passkey": pw})
                return DEFAULT_EMPLOYEE_PASSWORDS.copy()
        except Exception:
            pass
    if os.path.exists(PASSWORDS_FILE):
        try:
            with open(PASSWORDS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_EMPLOYEE_PASSWORDS.copy()

def save_employee_passwords(pw_dict):
    if cosmos_db:
        try:
            existing_ids = [item["id"] for item in cosmos_db["passwords"].read_all_items()]
            for old_id in existing_ids:
                if old_id not in pw_dict:
                    cosmos_db["passwords"].delete_item(item=old_id, partition_key=old_id)
            for emp, pw in pw_dict.items():
                cosmos_db["passwords"].upsert_item({"id": emp, "passkey": pw})
        except Exception:
            pass
    try:
        with open(PASSWORDS_FILE, "w", encoding="utf-8") as f:
            json.dump(pw_dict, f, indent=2, ensure_ascii=False)
    except Exception:
        pass

def load_roster_df():
    if cosmos_db:
        try:
            items = list(cosmos_db["roster"].read_all_items())
            if items:
                clean_rows = []
                for it in items:
                    clean_rows.append({
                        "Employee": it["Employee"],
                        "Email": it["Email"],
                        "Regular Shift": it["Regular Shift"],
                        "Weekly Off": it["Weekly Off"],
                        "Status": it["Status"],
                        "Replacement": it.get("Replacement", "None")
                    })
                return pd.DataFrame(clean_rows).sort_values(by="Employee").reset_index(drop=True)
            else:
                for row in DEFAULT_ROSTER_DATA:
                    doc = row.copy()
                    doc["id"] = row["Employee"]
                    cosmos_db["roster"].upsert_item(doc)
                return pd.DataFrame(DEFAULT_ROSTER_DATA).sort_values(by="Employee").reset_index(drop=True)
        except Exception:
            pass
    if os.path.exists(ROSTER_FILE):
        try:
            with open(ROSTER_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data:
                    return pd.DataFrame(data).sort_values(by="Employee").reset_index(drop=True)
        except Exception:
            pass
    return pd.DataFrame(DEFAULT_ROSTER_DATA).sort_values(by="Employee").reset_index(drop=True)

def save_roster_df(df):
    if cosmos_db:
        try:
            current_emps = set(df["Employee"].tolist())
            existing_ids = [item["id"] for item in cosmos_db["roster"].read_all_items()]
            for old_id in existing_ids:
                if old_id not in current_emps:
                    cosmos_db["roster"].delete_item(item=old_id, partition_key=old_id)
            for _, row in df.iterrows():
                doc = row.to_dict()
                doc["id"] = doc["Employee"]
                cosmos_db["roster"].upsert_item(doc)
        except Exception:
            pass
    try:
        with open(ROSTER_FILE, "w", encoding="utf-8") as f:
            json.dump(df.to_dict(orient="records"), f, indent=2, ensure_ascii=False)
    except Exception:
        pass

def load_pending_requests():
    if cosmos_db:
        try:
            items = list(cosmos_db["pending_requests"].read_all_items())
            return sorted(items, key=lambda x: x.get("Timestamp", ""))
        except Exception:
            pass
    return []

def add_pending_request_db(req_data):
    doc = req_data.copy()
    if "id" not in doc:
        doc["id"] = str(uuid.uuid4())
    if cosmos_db:
        try:
            cosmos_db["pending_requests"].upsert_item(doc)
        except Exception:
            pass
    st.session_state.pending_requests.append(doc)

def remove_pending_request_db(req_doc):
    if cosmos_db and "id" in req_doc:
        try:
            cosmos_db["pending_requests"].delete_item(item=req_doc["id"], partition_key=req_doc["id"])
        except Exception:
            pass

def load_audit_logs():
    if cosmos_db:
        try:
            items = list(cosmos_db["audit_logs"].read_all_items())
            clean = [{k: v for k, v in it.items() if not k.startswith("_") and k != "id"} for it in items]
            return sorted(clean, key=lambda x: x.get("Timestamp", ""), reverse=True)
        except Exception:
            pass
    return []

def add_audit_log_db(log_entry):
    if cosmos_db:
        try:
            doc = log_entry.copy()
            doc["id"] = str(uuid.uuid4())
            cosmos_db["audit_logs"].upsert_item(doc)
        except Exception:
            pass
    st.session_state.audit_logs.append(log_entry)

EMPLOYEE_PASSWORDS = load_employee_passwords()

SHIFTS_CHANNEL_WEBHOOK_URL = "[https://default43b2ab88f668409fba768db3e53453.ae.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/18/workflows/ffcba37db5d5468f89bbc098423f59a8/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=QRmZcrd1Y0_c3jS07-xeeShidfh6C5EXsMfttncIGgU](https://default43b2ab88f668409fba768db3e53453.ae.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/18/workflows/ffcba37db5d5468f89bbc098423f59a8/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=QRmZcrd1Y0_c3jS07-xeeShidfh6C5EXsMfttncIGgU)"
FULL_DAY_MIN_HOURS = 8
STALE_PUNCH_HOURS = 20
PUNCH_FILE = "punch_records.json"
IST = timezone(timedelta(hours=5, minutes=30))

if 'admin_password' not in st.session_state:
    st.session_state.admin_password = "Bmipl@1234"
if 'is_admin' not in st.session_state:
    st.session_state.is_admin = False
if 'otp_code' not in st.session_state:
    st.session_state.otp_code = None
if 'logged_in_emp' not in st.session_state:
    st.session_state.logged_in_emp = None
if 'roster' not in st.session_state:
    st.session_state.roster = load_roster_df()

if 'pending_requests' not in st.session_state:
    st.session_state.pending_requests = load_pending_requests()
elif cosmos_db:
    st.session_state.pending_requests = load_pending_requests()

if 'audit_logs' not in st.session_state:
    st.session_state.audit_logs = load_audit_logs()
elif cosmos_db:
    st.session_state.audit_logs = load_audit_logs()

# --- BM INFOTRADE ORIGINAL LOGO (embedded, transparent background) ---
LOGO_B64 = "iVBORw0KGgoAAAANSUhEUgAAAW0AAADnCAYAAADVXQcoAAAWfmNhQlgAABZ+anVtYgAAAB5qdW1kYzJwYQARABCAAACqADibcQNjMnBhAAAAFlhqdW1iAAAAR2p1bWRjMm1hABEAEIAAAKoAOJtxA3VybjpjMnBhOjk0ZTA4YWFhLTc0NjUtNDUyYy1iZDQ4LWEzY2Q5M2VkYmQ5NQAAAAOTanVtYgAAAClqdW1kYzJhcwARABCAAACqADibcQNjMnBhLmFzc2VydGlvbnMAAAAAuGp1bWIAAABEanVtZGNib3IAEQAQgAAAqgA4m3ETYzJwYS5pbmdyZWRpZW50LnYzAAAAABhjMnNozs1o0nM3oUgfVeplH9W+sgAAAGxjYm9yo2lkYzpmb3JtYXRpaW1hZ2UvcG5namluc3RhbmNlSUR4LHhtcDppaWQ6MjNmNjg2MzEtZTg3OC00NjgzLWJiMTEtZDRlOWFmNDdiZjY4bHJlbGF0aW9uc2hpcGhwYXJlbnRPZgAAAeJqdW1iAAAAQWp1bWRjYm9yABEAEIAAAKoAOJtxE2MycGEuYWN0aW9ucy52MgAAAAAYYzJzaA4H15CXKYD8wyV847PW7OoAAAGZY2JvcqJnYWN0aW9uc4KiZmFjdGlvbmtjMnBhLm9wZW5lZGpwYXJhbWV0ZXJzoWtpbmdyZWRpZW50c4GiY3VybHgtc2VsZiNqdW1iZj1jMnBhLmFzc2VydGlvbnMvYzJwYS5pbmdyZWRpZW50LnYzZGhhc2hYIDOkDoYc2jvwTZ1LcQp0BfT/hMXILkfbJGqJ1P2j0X0ypGZhY3Rpb254HWNvbS5hbnRocm9waWMuY2xhdWRlLnByb3ZpZGVkanBhcmFtZXRlcnOheB9jb20uYW50aHJvcGljLm9yaWdpbi1jb25maWRlbmNlZ3Vua25vd25rZGVzY3JpcHRpb254ZkNsYXVkZSBwcm92aWRlZCB0aGlzIGZpbGUgYXQgdGhlIHJlcXVlc3Qgb2YgYSB1c2VyIGFuZCBtYXkgaGF2ZSBjcmVhdGVkIG9yIG1vZGlmaWVkIHRoZSBmaWxlIGNvbnRlbnRzLm1zb2Z0d2FyZUFnZW50oWRuYW1lZkNsYXVkZXJhbGxBY3Rpb25zSW5jbHVkZWT1AAAAyGp1bWIAAABAanVtZGNib3IAEQAQgAAAqgA4m3ETYzJwYS5oYXNoLmRhdGEAAAAAGGMyc2hWhU3m0seo9+PqWTz5HW3aAAAAgGNib3KlY2FsZ2ZzaGEyNTZjcGFkTQAAAAAAAAAAAAAAAABkaGFzaFggg2rDjERa6EmEPZKE3z12QpBnvgcz0R5GsopN4Pm3KV1kbmFtZW5qdW1iZiBtYW5pZmVzdGpleGNsdXNpb25zgaJlc3RhcnQYIWZsZW5ndGgZFooAAAI+anVtYgAAACdqdW1kYzJjbAARABCAAACqADibcQNjMnBhLmNsYWltLnYyAAAAAg9jYm9ypWNhbGdmc2hhMjU2aXNpZ25hdHVyZXhNc2VsZiNqdW1iZj0vYzJwYS91cm46YzJwYTo5NGUwOGFhYS03NDY1LTQ1MmMtYmQ0OC1hM2NkOTNlZGJkOTUvYzJwYS5zaWduYXR1cmVqaW5zdGFuY2VJRHgseG1wOmlpZDo3M2U0MTljOS01NjU1LTQ3NjQtYjM2OS02Njk3MTkyYjI2ZWFyY3JlYXRlZF9hc3NlcnRpb25zg6JjdXJseC1zZWxmI2p1bWJmPWMycGEuYXNzZXJ0aW9ucy9jMnBhLmluZ3JlZGllbnQudjNkaGFzaFggM6QOhhzaO/BNnUtxCnQF9P+ExcguR9skaonU/aPRfTKiY3VybHgqc2VsZiNqdW1iZj1jMnBhLmFzc2VydGlvbnMvYzJwYS5hY3Rpb25zLnYyZGhhc2hYIGpHFBxEs9HiTs5/mIH0w8AbOTvCNkG3rprdTsB3TmCgomN1cmx4KXNlbGYjanVtYmY9YzJwYS5hc3NlcnRpb25zL2MycGEuaGFzaC5kYXRhZGhhc2hYIEUf3NQiS2mpwwpioEhnXFs3ccpoRIk8NhdOMIdMgCN4dGNsYWltX2dlbmVyYXRvcl9pbmZvo2RuYW1lb0FudGhyb3BpYyBGaWxlc2d2ZXJzaW9uZTEuMC4wa3NwZWNWZXJzaW9uZTIuNC4wAAAQOGp1bWIAAAAoanVtZGMyY3MAEQAQgAAAqgA4m3EDYzJwYS5zaWduYXR1cmUAAAAQCGNib3LShFkCEqIBJhghWQIKMIICBjCCAY2gAwIBAgIUQOWgCu7COdC+uIP6BkIFPWdVEwAwCgYIKoZIzj0EAwMwSTEXMBUGA1UEChMOQW50aHJvcGljLCBQQkMxLjAsBgNVBAMTJUFudGhyb3BpYyBDb250ZW50IENyZWRlbnRpYWxzIFJvb3QgQ0EwHhcNMjYwODA3MTg0MzU2WhcNMjgwODA2MTk0MzU2WjBEMRcwFQYDVQQKEw5BbnRocm9waWMsIFBCQzEpMCcGA1UEAxMgQW50aHJvcGljIENsYXVkZSBDb250ZW50IFNpZ25pbmcwWTATBgcqhkjOPQIBBggqhkjOPQMBBwNCAASYegpry1AYBRTVNL1CpTlbROnY3dey+UrsF9C3phYrATN3ZHf93Mo8RQN0KOUuOn19P4oWNFWe5n2/She9N7eTo1gwVjAOBgNVHQ8BAf8EBAMCB4AwFQYDVR0lBA4wDAYKKwYBBAGD6F4CATAMBgNVHRMBAf8EAjAAMB8GA1UdIwQYMBaAFM5R4gSBTmRbI/jjxM+aPpzB11zCMAoGCCqGSM49BAMDA2cAMGQCMDFzHRSeAXrSy1WOzkbhPZ6Km2wGTmZ/2gK18k8BQGXyqz88Rdrz6CTX9flAnYNVxgIwcF9c3fVhqmJKpi+UhasNUMko69cyX6STPfta3Q8EjyzDjzoyrol46FP6VFHhvUcJoWNwYWRZDZ4AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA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"

header_html = f"""
<div class="brand-bar">
    <img src="data:image/png;base64,{LOGO_B64}" alt="BM Infotrade - Keep IT Simple" style="height: 72px; width: auto;">
</div>
<div class="page-title-row">
    <div>
        <div class="page-title">Shift Roster Console</div>
        <div class="page-sub">Automated Shift Tracking, Rotation Engine &amp; Secure Dispatch Workflow</div>
    </div>
    <div class="live-badge">● LIVE</div>
</div>
"""
st.markdown(header_html, unsafe_allow_html=True)
# ===================== FULL-PAGE LOGIN GATE =====================
if not st.session_state.is_admin and st.session_state.logged_in_emp is None:
    st.markdown("<br>", unsafe_allow_html=True)
    _, center_col, _ = st.columns([1, 1.3, 1])
    with center_col:
        with st.container(border=True):
            st.markdown("### 🔐 Sign In to Shift Roster Console")
            st.caption("Enter your official Work Email and Passkey to access your dashboard.")
            
            login_email = st.text_input("Work Email", placeholder="name@bminfotradegroup.com", key="main_login_email")
            login_pass = st.text_input("Passkey", type="password", placeholder="Enter your passkey", key="main_login_pass")
            
            if st.button("Sign In", type="primary", key="main_btn_signin"):
                clean_email = login_email.strip().lower()
                clean_pass = login_pass.strip()
                
                if clean_email in [e.lower() for e in ADMIN_EMAILS] and clean_pass == st.session_state.admin_password:
                    st.session_state.is_admin = True
                    for _, r in st.session_state.roster.iterrows():
                        if r["Email"].strip().lower() == clean_email or r["Employee"].lower() in clean_email:
                            st.session_state.logged_in_emp = r["Employee"]
                            break
                    st.rerun()
                else:
                    matched_emp = None
                    for _, r in st.session_state.roster.iterrows():
                        if r["Email"].strip().lower() == clean_email:
                            matched_emp = r["Employee"]
                            break
                    
                    if matched_emp and EMPLOYEE_PASSWORDS.get(matched_emp) == clean_pass:
                        st.session_state.logged_in_emp = matched_emp
                        st.rerun()
                    else:
                        st.error("❌ Invalid Work Email or Passkey. Please try again.")
                        
            with st.expander("❓ Forgot Admin Passkey?"):
                reset_email = st.text_input("Registered Admin Email", placeholder="name@bminfotradegroup.com", key="gate_reset_email")
                if st.button("Send OTP", key="gate_send_otp"):
                    if reset_email.strip().lower() in [e.lower() for e in ADMIN_EMAILS]:
                        generated_otp = str(random.randint(100000, 999999))
                        st.session_state.otp_code = generated_otp
                        sender_email = "jashikasahu862@gmail.com"
                        app_password = "ezxg vper qgqa xvpb"
                        try:
                            server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
                            server.login(sender_email, app_password)
                            msg = MIMEText(f"Hello Admin,\n\nYour BM Infotrade Password Reset OTP is: {generated_otp}")
                            msg['Subject'] = f"🔑 Admin Password Reset OTP: {generated_otp}"
                            msg['From'] = f"BM Infotrade Console <{sender_email}>"
                            msg['To'] = reset_email.strip()
                            server.sendmail(sender_email, reset_email.strip(), msg.as_string())
                            server.close()
                            st.success(f"OTP sent to {reset_email.strip()}")
                        except Exception:
                            st.error("Failed to send OTP.")
                    else:
                        st.error("Unauthorized admin email.")
                
                if st.session_state.otp_code:
                    entered_otp = st.text_input("6-Digit OTP", max_chars=6, key="gate_otp")
                    new_p = st.text_input("New Passkey", type="password", key="gate_new_p")
                    if st.button("Reset & Sign In", type="primary", key="gate_reset_btn"):
                        if entered_otp == st.session_state.otp_code and new_p != "":
                            st.session_state.admin_password = new_p
                            st.session_state.is_admin = True
                            st.session_state.otp_code = None
                            st.rerun()
                        else:
                            st.error("Invalid OTP or empty passkey.")
    st.stop()

# ==============================================================================
# AUTHENTICATED DASHBOARD
# ==============================================================================

def send_teams_approval_alert(req_data):
    power_automate_url = "[https://default43b2ab88f668409fba768db3e53453.ae.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/06/workflows/223fb75256a648a583e164237a0df6f5/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=WajEXJ2epD374Y8e9_VkfJNGgCyuCOpK-9UNNf8OgTI](https://default43b2ab88f668409fba768db3e53453.ae.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/06/workflows/223fb75256a648a583e164237a0df6f5/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=WajEXJ2epD374Y8e9_VkfJNGgCyuCOpK-9UNNf8OgTI)"
    payload = {
        "Employee": req_data['Employee'],
        "Date": req_data['Date'],
        "Shift": req_data['Shift'],
        "Status": req_data['Status'],
        "Replacement": req_data['Replacement'],
        "ApprovalUrl": APP_URL
    }
    try:
        requests.post(power_automate_url, json=payload)
        return True
    except Exception:
        return False

def send_to_teams(table_md, date_str):
    teams_webhook_url = "[https://default43b2ab88f668409fba768db3e53453.ae.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/28/workflows/8543139c99864356a3b0d9ad146131a0/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=-aClVdRv2_85uO0w8frt8O-qtJVX6aEnxiYeSmolQ8Q](https://default43b2ab88f668409fba768db3e53453.ae.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/28/workflows/8543139c99864356a3b0d9ad146131a0/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=-aClVdRv2_85uO0w8frt8O-qtJVX6aEnxiYeSmolQ8Q)"
    payload = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "contentUrl": None,
                "content": {
                    "$schema": "[http://adaptivecards.io/schemas/adaptivecard.json](http://adaptivecards.io/schemas/adaptivecard.json)",
                    "type": "AdaptiveCard",
                    "version": "1.2",
                    "body": [
                        {
                            "type": "TextBlock",
                            "text": f"📋 BM Infotrade Daily Roster - {date_str}",
                            "weight": "Bolder",
                            "size": "Medium",
                            "color": "Accent"
                        },
                        {
                            "type": "TextBlock",
                            "text": table_md,
                            "wrap": True,
                            "spacing": "Medium"
                        }
                    ]
                }
            }
        ]
    }
    try:
        response = requests.post(teams_webhook_url, json=payload)
        if response.status_code in [200, 202]:
            return True, "Posted roster table to MS Teams Channel!"
        else:
            return False, f"Status code: {response.status_code}"
    except Exception as e:
        return False, str(e)

def send_admin_alert_email(req_data):
    sender_email = "jashikasahu862@gmail.com"
    app_password = "ezxg vper qgqa xvpb"
    try:
        server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
        server.login(sender_email, app_password)
        body = f"""Hello Admin,

A new shift change request has been submitted:

- Employee: {req_data['Employee']}
- Date: {req_data['Date']}
- Requested Shift: {req_data['Shift']}
- Requested Status: {req_data['Status']}
- Replacement Coverage: {req_data['Replacement']}

📲 Sign in to the Shift Roster Console to review and Approve/Reject:
{APP_URL}

Regards,
BM Infotrade Shift System"""
        for admin_email in ADMIN_EMAILS:
            msg = MIMEText(body)
            msg['Subject'] = f"🚨 URGENT: Shift Change Approval Request - {req_data['Employee']}"
            msg['From'] = f"BM Infotrade Security <{sender_email}>"
            msg['To'] = admin_email
            server.sendmail(sender_email, admin_email, msg.as_string())
        server.close()
        return True
    except Exception:
        return False

def send_employee_decision_email(emp_email, emp_name, req_date, shift, status_decision):
    sender_email = "jashikasahu862@gmail.com"
    app_password = "ezxg vper qgqa xvpb"
    try:
        server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
        server.login(sender_email, app_password)
        subject_status = "APPROVED ✅" if status_decision == "Approved" else "REJECTED ❌"
        body = f"""Hello {emp_name},

Your shift change request for {req_date} has been {status_decision.upper()} by Management.

Request Details:
- Requested Shift: {shift}
- Status: {subject_status}

Regards,
BM Infotrade Management"""
        msg = MIMEText(body)
        msg['Subject'] = f"Shift Request Status: {subject_status}"
        msg['From'] = f"BM Infotrade Console <{sender_email}>"
        msg['To'] = emp_email
        server.sendmail(sender_email, emp_email, msg.as_string())
        server.close()
        return True
    except Exception:
        return False

@st.cache_resource
def get_punch_store():
    store = {"lock": threading.Lock(), "records": []}
    if cosmos_db:
        try:
            items = list(cosmos_db["punch_records"].read_all_items())
            if items:
                store["records"] = items
                return store
        except Exception:
            pass
    if os.path.exists(PUNCH_FILE):
        try:
            with open(PUNCH_FILE, "r", encoding="utf-8") as f:
                store["records"] = json.load(f)
        except Exception:
            store["records"] = []
    return store

punch_store = get_punch_store()

def _reload_punches_from_cosmos():
    if cosmos_db:
        try:
            items = list(cosmos_db["punch_records"].read_all_items())
            with punch_store["lock"]:
                punch_store["records"] = items
        except Exception:
            pass

def _save_punch_store(updated_rec=None):
    if cosmos_db and updated_rec is not None:
        try:
            if "id" not in updated_rec:
                updated_rec["id"] = str(uuid.uuid4())
            cosmos_db["punch_records"].upsert_item(updated_rec)
        except Exception:
            pass
    try:
        with open(PUNCH_FILE, "w", encoding="utf-8") as f:
            json.dump(punch_store["records"], f, indent=2, ensure_ascii=False)
    except Exception:
        pass

def now_ist():
    return datetime.now(IST)

def fmt_clock(iso_str):
    if not iso_str:
        return "—"
    return datetime.fromisoformat(iso_str).strftime("%I:%M %p")

def _find_open_record(emp):
    for rec in reversed(punch_store["records"]):
        if rec["Employee"] == emp and rec["Attendance"] == "Working":
            return rec
    return None

def do_punch_in(emp, shift):
    _reload_punches_from_cosmos()
    with punch_store["lock"]:
        now = now_ist()
        open_rec = _find_open_record(emp)
        if open_rec:
            started = datetime.fromisoformat(open_rec["Punch In"])
            if (now - started).total_seconds() / 3600 > STALE_PUNCH_HOURS:
                open_rec["Attendance"] = "Missed Punch-Out"
                _save_punch_store(open_rec)
            else:
                return False, f"{emp} is already punched in since {fmt_clock(open_rec['Punch In'])}.", open_rec
        rec = {
            "id": str(uuid.uuid4()),
            "Employee": emp,
            "Date": now.strftime("%Y-%m-%d"),
            "Shift": shift,
            "Punch In": now.isoformat(timespec="seconds"),
            "Punch Out": None,
            "Hours": None,
            "Attendance": "Working"
        }
        punch_store["records"].append(rec)
        _save_punch_store(rec)
        return True, "", rec

def do_punch_out(emp):
    _reload_punches_from_cosmos()
    with punch_store["lock"]:
        now = now_ist()
        open_rec = _find_open_record(emp)
        if not open_rec:
            return False, f"No active Punch In found for {emp}. Please Punch In first.", None
        started = datetime.fromisoformat(open_rec["Punch In"])
        hours = round((now - started).total_seconds() / 3600, 2)
        if hours > STALE_PUNCH_HOURS:
            open_rec["Attendance"] = "Missed Punch-Out"
            _save_punch_store(open_rec)
            return False, "Your previous Punch In was never closed and is marked 'Missed Punch-Out'. Please Punch In again.", None
        open_rec["Punch Out"] = now.isoformat(timespec="seconds")
        open_rec["Hours"] = hours
        open_rec["Attendance"] = "Full Day" if hours >= FULL_DAY_MIN_HOURS else "Half Day Leave"
        _save_punch_store(open_rec)
        return True, "", open_rec

def send_punch_to_teams(rec, action):
    if not SHIFTS_CHANNEL_WEBHOOK_URL or "PASTE_" in SHIFTS_CHANNEL_WEBHOOK_URL:
        return None
    date_disp = datetime.fromisoformat(rec["Punch In"]).strftime("%d-%b-%Y (%A)")
    emp_email = st.session_state.roster.loc[st.session_state.roster["Employee"] == rec["Employee"], "Email"].values[0]
    shift_start_str, shift_end_str = rec["Shift"].split("–")
    base_date = datetime.strptime(rec["Date"], "%Y-%m-%d")
    s_time = datetime.strptime(shift_start_str.strip(), "%I:%M %p").time()
    e_time = datetime.strptime(shift_end_str.strip(), "%I:%M %p").time()
    shift_start_dt = datetime.combine(base_date, s_time, tzinfo=IST)
    shift_end_dt = datetime.combine(base_date, e_time, tzinfo=IST)
    if shift_end_dt <= shift_start_dt:
        shift_end_dt += timedelta(days=1)
    start_utc = shift_start_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    end_utc = shift_end_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    if action == "IN":
        title = f"🟢 Punch In - {rec['Employee']}"
        color = "Good"
        facts = [
            {"title": "Employee:", "value": rec["Employee"]},
            {"title": "Date:", "value": date_disp},
            {"title": "Shift:", "value": rec["Shift"]},
            {"title": "Punch In:", "value": fmt_clock(rec["Punch In"]) + " IST"},
            {"title": "Status:", "value": "Working"}
        ]
    else:
        is_half = rec["Attendance"] == "Half Day Leave"
        title = f"🔴 Punch Out - {rec['Employee']}" + (" (Half Day Leave)" if is_half else "")
        color = "Warning" if is_half else "Accent"
        facts = [
            {"title": "Employee:", "value": rec["Employee"]},
            {"title": "Date:", "value": date_disp},
            {"title": "Shift:", "value": rec["Shift"]},
            {"title": "Punch In:", "value": fmt_clock(rec["Punch In"]) + " IST"},
            {"title": "Punch Out:", "value": fmt_clock(rec["Punch Out"]) + " IST"},
            {"title": "Hours Worked:", "value": f"{rec['Hours']:.1f} hrs"},
            {"title": "Attendance:", "value": "Half Day Leave" if is_half else "Full Day"}
        ]

    payload = {
        "Employee": rec["Employee"],
        "Email": emp_email,
        "Date": rec["Date"],
        "Shift": rec["Shift"],
        "ShiftStartISO": start_utc,
        "ShiftEndISO": end_utc,
        "Action": action,
        "PunchIn": rec["Punch In"],
        "PunchOut": rec["Punch Out"] if rec["Punch Out"] else "",
        "HoursWorked": rec["Hours"] if rec["Hours"] is not None else 0,
        "Attendance": rec["Attendance"],
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "contentUrl": None,
                "content": {
                    "$schema": "[http://adaptivecards.io/schemas/adaptivecard.json](http://adaptivecards.io/schemas/adaptivecard.json)",
                    "type": "AdaptiveCard",
                    "version": "1.2",
                    "body": [
                        {"type": "TextBlock", "text": title, "weight": "Bolder", "size": "Medium", "color": color},
                        {"type": "FactSet", "facts": facts}
                    ]
                }
            }
        ]
    }
    try:
        response = requests.post(SHIFTS_CHANNEL_WEBHOOK_URL, json=payload, timeout=15)
        return response.status_code in [200, 202]
    except Exception:
        return False

ATT_LABELS = {
    "Working": "🟢 Working (Punched In)",
    "Full Day": "✅ Full Day Completed",
    "Half Day Leave": "🟠 Half Day Leave",
    "Missed Punch-Out": "🔴 Missed Punch-Out",
}

def build_attendance_df(date_key):
    _reload_punches_from_cosmos()
    latest = {}
    for rec in punch_store["records"]:
        if rec["Date"] == date_key:
            latest[rec["Employee"]] = rec
    rows = []
    for _, r in st.session_state.roster.iterrows():
        rec = latest.get(r["Employee"])
        if rec:
            rows.append({
                "Employee": r["Employee"],
                "Shift": rec["Shift"],
                "Punch In": fmt_clock(rec["Punch In"]),
                "Punch Out": fmt_clock(rec["Punch Out"]),
                "Hours Worked": f"{rec['Hours']:.1f} hrs" if rec["Hours"] is not None else "—",
                "Attendance": ATT_LABELS.get(rec["Attendance"], rec["Attendance"])
            })
        else:
            if r["Status"] in ("Weekly Off", "On Leave"):
                label = ("🌴 " if r["Status"] == "Weekly Off" else "🏖️ ") + r["Status"]
            else:
                label = "⚪ Not Punched In"
            rows.append({
                "Employee": r["Employee"], "Shift": r["Regular Shift"],
                "Punch In": "—", "Punch Out": "—", "Hours Worked": "—", "Attendance": label
            })
    return pd.DataFrame(rows)

def _attendance_style(val):
    if "Working" in val:
        return "background-color: rgba(34,197,94,0.18); color: #16A34A; font-weight: 600;"
    if "Full Day" in val:
        return "background-color: rgba(59,130,246,0.18); color: #2563EB; font-weight: 600;"
    if "Half Day" in val:
        return "background-color: rgba(245,158,11,0.20); color: #D97706; font-weight: 600;"
    if "Missed" in val:
        return "background-color: rgba(239,68,68,0.18); color: #DC2626; font-weight: 600;"
    return ""

st.sidebar.header("🎯 Operational Controls")

if st.session_state.is_admin:
    st.sidebar.markdown(
        '<div class="admin-active"><div class="a-title">● Admin Mode Active</div>'
        '<div class="a-sub">BM Infotrade · Full management access</div></div>',
        unsafe_allow_html=True
    )
    with st.sidebar.expander("⚙️ Change Admin Passkey"):
        new_pass = st.text_input("New Passkey", type="password", key="chg_new")
        confirm_pass = st.text_input("Confirm Passkey", type="password", key="chg_confirm")
        if st.button("Update Passkey", key="btn_update_pass"):
            if new_pass != "" and new_pass == confirm_pass:
                st.session_state.admin_password = new_pass
                st.success("Passkey updated!")
            else:
                st.error("Passkeys do not match.")

    with st.sidebar.expander("👥 Manage Employees (Admin)"):
        st.markdown("**➕ Add New Employee**")
        new_emp_name = st.text_input("Full Name", placeholder="e.g. Rahul Sharma", key="add_emp_name")
        new_emp_email = st.text_input("Work Email", placeholder="rahul@bminfotradegroup.com", key="add_emp_email")
        new_emp_pass = st.text_input("Login Passkey", placeholder="e.g. Rahul@123", key="add_emp_pass")
        new_emp_shift = st.selectbox(
            "Regular Shift",
            ["6:00 AM – 3:00 PM", "10:00 AM – 7:00 PM", "2:00 PM – 11:00 PM", "10:00 PM – 7:00 AM"],
            index=1,
            key="add_emp_shift"
        )
        new_emp_off = st.selectbox(
            "Weekly Off",
            ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
            index=6,
            key="add_emp_off"
        )
        if st.button("Add to Roster", type="primary", key="btn_add_emp"):
            clean_name = new_emp_name.strip()
            clean_mail = new_emp_email.strip()
            clean_pw = new_emp_pass.strip()
            if not clean_name or not clean_mail or not clean_pw:
                st.error("Please fill Name, Email, and Passkey.")
            elif clean_name.lower() in [e.lower() for e in st.session_state.roster["Employee"]]:
                st.warning("Employee already exists in roster.")
            else:
                init_status = "Weekly Off" if new_emp_off.lower() == datetime.now().strftime("%A").lower() else "Working"
                new_row = pd.DataFrame([{
                    "Employee": clean_name,
                    "Email": clean_mail,
                    "Regular Shift": new_emp_shift,
                    "Weekly Off": new_emp_off,
                    "Status": init_status,
                    "Replacement": "None"
                }])
                st.session_state.roster = pd.concat([st.session_state.roster, new_row], ignore_index=True).sort_values(by="Employee").reset_index(drop=True)
                save_roster_df(st.session_state.roster)

                EMPLOYEE_PASSWORDS[clean_name] = clean_pw
                save_employee_passwords(EMPLOYEE_PASSWORDS)

                add_audit_log_db({
                    "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Employee": clean_name,
                    "Date": datetime.now().strftime("%d-%b-%Y (%A)"),
                    "Requested Shift": new_emp_shift,
                    "Action": "Added New Employee"
                })
                st.success(f"✅ {clean_name} added to roster!")
                st.rerun()

        st.markdown("---")
        st.markdown("**🗑️ Remove Employee**")
        rem_emp = st.selectbox("Select Employee to Remove", list(st.session_state.roster["Employee"]), key="rem_emp_select")
        if st.button("Remove Employee", key="btn_rem_emp"):
            if len(st.session_state.roster) <= 1:
                st.error("Cannot remove the last remaining employee.")
            else:
                st.session_state.roster = st.session_state.roster[st.session_state.roster["Employee"] != rem_emp].reset_index(drop=True)
                save_roster_df(st.session_state.roster)

                if rem_emp in EMPLOYEE_PASSWORDS:
                    del EMPLOYEE_PASSWORDS[rem_emp]
                    save_employee_passwords(EMPLOYEE_PASSWORDS)

                add_audit_log_db({
                    "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Employee": rem_emp,
                    "Date": datetime.now().strftime("%d-%b-%Y (%A)"),
                    "Requested Shift": "—",
                    "Action": "Removed Employee"
                })
                st.warning(f"🗑️ {rem_emp} removed from roster.")
                st.rerun()
else:
    st.sidebar.markdown(
        f'<div class="admin-active"><div class="a-title">👤 {st.session_state.logged_in_emp}</div>'
        '<div class="a-sub">Employee Session Active</div></div>',
        unsafe_allow_html=True
    )

col_sb1, col_sb2 = st.sidebar.columns(2)
with col_sb1:
    if st.button("🔄 Sync Live", key="btn_sync_live"):
        st.session_state.roster = load_roster_df()
        st.session_state.pending_requests = load_pending_requests()
        st.session_state.audit_logs = load_audit_logs()
        st.rerun()
with col_sb2:
    if st.button("🚪 Sign Out", key="btn_global_logout"):
        st.session_state.is_admin = False
        st.session_state.logged_in_emp = None
        st.query_params.clear()
        st.rerun()

st.sidebar.markdown("---")
selected_date = st.sidebar.date_input("Select Schedule Date", datetime.now())
formatted_date_str = selected_date.strftime("%d-%b-%Y (%A)")
selected_day_name = selected_date.strftime("%A")

if 'last_selected_date' not in st.session_state or st.session_state.last_selected_date != selected_date:
    st.session_state.last_selected_date = selected_date
    for idx, row in st.session_state.roster.iterrows():
        if row["Weekly Off"].strip().lower() == selected_day_name.strip().lower():
            st.session_state.roster.at[idx, "Status"] = "Weekly Off"
            st.session_state.roster.at[idx, "Replacement"] = "None"
        else:
            if st.session_state.roster.at[idx, "Status"] == "Weekly Off":
                st.session_state.roster.at[idx, "Status"] = "Working"

if st.session_state.is_admin:
    st.sidebar.markdown("---")
    st.sidebar.subheader("⚡ Shift Rotation Engine")
    if st.sidebar.button("🎲 Execute Standard Rotation"):
        shift_rotation_map = {
            "6:00 AM – 3:00 PM": "10:00 AM – 7:00 PM",
            "10:00 AM – 7:00 PM": "2:00 PM – 11:00 PM",
            "2:00 PM – 11:00 PM": "10:00 PM – 7:00 AM",
            "10:00 PM – 7:00 AM": "6:00 AM – 3:00 PM"
        }
        shift_to_off_map = {
            "6:00 AM – 3:00 PM": "Tuesday",
            "10:00 AM – 7:00 PM": "Sunday",
            "2:00 PM – 11:00 PM": "Thursday",
            "10:00 PM – 7:00 AM": "Saturday"
        }
        for idx, row in st.session_state.roster.iterrows():
            emp_name = row["Employee"]
            if emp_name == "Deepak":
                st.session_state.roster.at[idx, "Regular Shift"] = "10:00 AM – 7:00 PM"
                st.session_state.roster.at[idx, "Weekly Off"] = "Sunday"
                new_off = "Sunday"
            else:
                current_s = row["Regular Shift"]
                new_s = shift_rotation_map.get(current_s, "10:00 AM – 7:00 PM")
                new_off = shift_to_off_map.get(new_s, "Sunday")
                st.session_state.roster.at[idx, "Regular Shift"] = new_s
                st.session_state.roster.at[idx, "Weekly Off"] = new_off

            if new_off.strip().lower() == selected_day_name.strip().lower():
                st.session_state.roster.at[idx, "Status"] = "Weekly Off"
                st.session_state.roster.at[idx, "Replacement"] = "None"
            else:
                st.session_state.roster.at[idx, "Status"] = "Working"
        save_roster_df(st.session_state.roster)
        st.sidebar.success("✅ Roster updated! (Deepak retained in General Shift)")

st.sidebar.markdown("---")
st.sidebar.subheader("👤 Submit Shift Override Request")

if st.session_state.is_admin:
    selected_emp = st.sidebar.selectbox("Select Employee", st.session_state.roster["Employee"])
else:
    selected_emp = st.session_state.logged_in_emp
    st.sidebar.text_input("Employee", value=selected_emp, disabled=True, key="sb_locked_emp")

current_shift = st.session_state.roster.loc[st.session_state.roster["Employee"] == selected_emp, "Regular Shift"].values[0]
current_status = st.session_state.roster.loc[st.session_state.roster["Employee"] == selected_emp, "Status"].values[0]

shift_options = ["6:00 AM – 3:00 PM", "10:00 AM – 7:00 PM", "2:00 PM – 11:00 PM", "10:00 PM – 7:00 AM"]
default_shift_idx = shift_options.index(current_shift) if current_shift in shift_options else 0
requested_shift = st.sidebar.selectbox("Requested Shift Timing", shift_options, index=default_shift_idx)

status_options = ["Working", "Weekly Off", "On Leave", "Shift Swapped"]
default_status_idx = status_options.index(current_status) if current_status in status_options else 0
requested_status = st.sidebar.selectbox("Requested Status", status_options, index=default_status_idx)

working_employees = list(st.session_state.roster[st.session_state.roster["Status"] == "Working"]["Employee"])
assigned_replacement = st.sidebar.selectbox("Assign Replacement Coverage", ["None"] + working_employees)

if st.sidebar.button("📩 Submit Change Request"):
    req_data = {
        "id": str(uuid.uuid4()),
        "Employee": selected_emp,
        "Shift": requested_shift,
        "Status": requested_status,
        "Replacement": assigned_replacement,
        "Date": formatted_date_str,
        "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    add_pending_request_db(req_data)
    send_admin_alert_email(req_data)
    send_teams_approval_alert(req_data)
    st.sidebar.success("✅ Request submitted! Alert sent via Email & MS Teams.")

col1, col2, col3 = st.columns(3)
working_cnt = len(st.session_state.roster[st.session_state.roster["Status"] == "Working"])
off_cnt = len(st.session_state.roster[st.session_state.roster["Status"] != "Working"])

with col1:
    st.metric("Total Workforce On-Duty", f"{working_cnt} Members")
with col2:
    st.metric("Members Off / On Leave", f"{off_cnt} Members")
with col3:
    st.metric("Selected Schedule Date", formatted_date_str)

st.markdown("---")

st.subheader("🕒 Attendance Punch")
with st.container(border=True):
    if st.session_state.logged_in_emp:
        punch_emp = st.session_state.logged_in_emp
    else:
        punch_emp = st.selectbox("Select Employee", list(st.session_state.roster["Employee"]), key="admin_punch_emp")

    st.caption(f"Logged in as **{punch_emp}** · Select your shift timing, then Punch In when your shift starts and Punch Out when you leave (IST).")

    pe1, pe2 = st.columns(2)
    with pe1:
        st.text_input("Employee", value=punch_emp, disabled=True, key="locked_emp_name")
    with pe2:
        emp_default_shift = st.session_state.roster.loc[st.session_state.roster["Employee"] == punch_emp, "Regular Shift"].values[0]
        all_shifts = ["6:00 AM – 3:00 PM", "10:00 AM – 7:00 PM", "2:00 PM – 11:00 PM", "10:00 PM – 7:00 AM"]
        def_idx = all_shifts.index(emp_default_shift) if emp_default_shift in all_shifts else 0
        selected_punch_shift = st.selectbox("Select Shift Timing", all_shifts, index=def_idx, key="punch_shift_select")

    pb1, pb2, pb3 = st.columns([1, 1, 2])
    with pb1:
        click_in = st.button("🟢 Punch In", type="primary", key="btn_punch_in")
    with pb2:
        click_out = st.button("🔴 Punch Out", key="btn_punch_out")
    with pb3:
        st.caption(f"🕐 Current time (IST): {now_ist().strftime('%d-%b-%Y  %I:%M %p')}")

    if click_in or click_out:
        if click_in:
            ok, msg, rec = do_punch_in(punch_emp, selected_punch_shift)
            action = "IN"
        else:
            ok, msg, rec = do_punch_out(punch_emp)
            action = "OUT"

        if not ok:
            st.warning(msg)
        else:
            if action == "IN":
                st.success(f"✅ {punch_emp} punched IN at {fmt_clock(rec['Punch In'])} ({selected_punch_shift}) — marked Working.")
            elif rec["Attendance"] == "Half Day Leave":
                st.warning(f"🟠 {punch_emp} punched OUT at {fmt_clock(rec['Punch Out'])} after {rec['Hours']:.1f} hrs — recorded as Half Day Leave.")
            else:
                st.success(f"✅ {punch_emp} punched OUT at {fmt_clock(rec['Punch Out'])} after {rec['Hours']:.1f} hrs — Full Day completed.")

            sent = send_punch_to_teams(rec, action)
            if sent is True:
                st.caption("📣 Update posted to the Teams Shifts channel & workflow.")
            elif sent is False:
                st.warning("Punch saved, but the Teams update could not be posted.")
            else:
                st.info("Punch saved. (Teams Shifts channel workflow URL is not configured yet.)")

st.markdown(f"**Attendance Status — {formatted_date_str}**")
attendance_df = build_attendance_df(selected_date.strftime("%Y-%m-%d"))
att_styler = attendance_df.style
att_styler = (att_styler.map if hasattr(att_styler, "map") else att_styler.applymap)(_attendance_style, subset=["Attendance"])
st.dataframe(att_styler, use_container_width=True, hide_index=True)

if st.session_state.is_admin and len(punch_store["records"]) > 0:
    punch_csv = pd.DataFrame(punch_store["records"]).to_csv(index=False).encode("utf-8")
    st.download_button(
        label="📥 Export Attendance Log (CSV)",
        data=punch_csv,
        file_name=f"BM_Infotrade_Attendance_{datetime.now(IST).strftime('%Y%m%d')}.csv",
        mime="text/csv",
        key="dl_attendance"
    )

st.markdown("---")

if len(st.session_state.pending_requests) > 0:
    st.error("🚨 Pending Shift Change Approvals Required!")
    if st.session_state.is_admin:
        st.subheader("🛡️ Admin Approval Queue (Jashika / Yogesh)")
        for idx, req in enumerate(st.session_state.pending_requests):
            col_a, col_b, col_c = st.columns([3, 1, 1])
            with col_a:
                st.write(f"📌 **{req['Employee']}** requested change for **{req['Date']}** $\rightarrow$ Shift: **{req['Shift']}** | Status: **{req['Status']}** | Replacement: **{req['Replacement']}**")
            with col_b:
                if st.button(f"✅ Approve #{idx+1}", key=f"app_btn_{req.get('id', idx)}"):
                    emp_idx = st.session_state.roster[st.session_state.roster["Employee"] == req['Employee']].index[0]
                    st.session_state.roster.at[emp_idx, "Regular Shift"] = req['Shift']
                    st.session_state.roster.at[emp_idx, "Status"] = req['Status']
                    st.session_state.roster.at[emp_idx, "Replacement"] = req['Replacement']
                    save_roster_df(st.session_state.roster)
                    
                    emp_email = st.session_state.roster.at[emp_idx, "Email"]
                    send_employee_decision_email(emp_email, req['Employee'], req['Date'], req['Shift'], "Approved")
                    
                    add_audit_log_db({
                        "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Employee": req['Employee'],
                        "Date": req['Date'],
                        "Requested Shift": req['Shift'],
                        "Action": "Approved"
                    })
                    remove_pending_request_db(req)
                    st.session_state.pending_requests.pop(idx)
                    st.success("Approved & employee notified!")
                    st.rerun()
            with col_c:
                if st.button(f"❌ Reject #{idx+1}", key=f"rej_btn_{req.get('id', idx)}"):
                    emp_idx = st.session_state.roster[st.session_state.roster["Employee"] == req['Employee']].index[0]
                    emp_email = st.session_state.roster.at[emp_idx, "Email"]
                    send_employee_decision_email(emp_email, req['Employee'], req['Date'], req['Shift'], "Rejected")
                    
                    add_audit_log_db({
                        "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Employee": req['Employee'],
                        "Date": req['Date'],
                        "Requested Shift": req['Shift'],
                        "Action": "Rejected"
                    })
                    remove_pending_request_db(req)
                    st.session_state.pending_requests.pop(idx)
                    st.warning("Rejected & employee notified.")
                    st.rerun()
        st.markdown("---")

st.subheader("📊 Live Shift Roster Status")
def _status_style(val):
    colors = {
        "Working": "background-color: rgba(34,197,94,0.18); color: #16A34A; font-weight: 600;",
        "Weekly Off": "background-color: rgba(245,158,11,0.18); color: #D97706; font-weight: 600;",
        "On Leave": "background-color: rgba(239,68,68,0.18); color: #DC2626; font-weight: 600;",
        "Shift Swapped": "background-color: rgba(59,130,246,0.18); color: #2563EB; font-weight: 600;",
    }
    return colors.get(val, "")

roster_view = st.session_state.roster[["Employee", "Email", "Regular Shift", "Weekly Off", "Status", "Replacement"]]
styler = roster_view.style
styler = (styler.map if hasattr(styler, "map") else styler.applymap)(_status_style, subset=["Status"])
st.dataframe(styler, use_container_width=True, hide_index=True)

if st.session_state.is_admin:
    csv_data = st.session_state.roster.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="📥 Export Roster Data (CSV/Excel)",
        data=csv_data,
        file_name=f"BM_Infotrade_Roster_{datetime.now().strftime('%Y%m%d')}.csv",
        mime='text/csv'
    )

if st.session_state.is_admin and len(st.session_state.audit_logs) > 0:
    st.markdown("---")
    st.subheader("📜 Operational Audit Logs")
    st.dataframe(pd.DataFrame(st.session_state.audit_logs), use_container_width=True)

st.markdown("---")

st.subheader("📢 Shift Schedule Dispatch Console")
table_rows = [f"| **{row['Employee']}** | {row['Regular Shift']} | {row['Status']} | {row['Replacement']} |" for _, row in st.session_state.roster.iterrows()]
table_header = "| Employee | Shift Timing | Duty Status | Coverage |\n| :--- | :--- | :--- | :--- |"
markdown_table_str = table_header + "\n" + "\n".join(table_rows)

notification_text = f"**BM Infotrade Daily Shift Operational Summary ({formatted_date_str}):**\n\n" + markdown_table_str
st.text_area("Broadcast Message Preview:", value=notification_text, height=220)

col_btn1, col_btn2 = st.columns(2)
with col_btn1:
    if st.button("📧 Broadcast Roster via Email"):
        with st.spinner("Dispatching broadcast..."):
            try:
                server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
                server.login("jashikasahu862@gmail.com", "ezxg vper qgqa xvpb")
                for _, row in st.session_state.roster.iterrows():
                    msg = MIMEText(f"Hello {row['Employee']},\n\nYour shift update for {formatted_date_str}:\n- Shift: {row['Regular Shift']}\n- Status: {row['Status']}\n- Coverage: {row['Replacement']}\n\nSummary:\n{notification_text}")
                    msg['Subject'] = f"📅 Daily Shift Schedule - {formatted_date_str}"
                    msg['From'] = "BM Infotrade Console <jashikasahu862@gmail.com>"
                    msg['To'] = row['Email']
                    server.sendmail("jashikasahu862@gmail.com", row['Email'], msg.as_string())
                server.close()
                st.success("✅ Broadcast emails dispatched!")
            except Exception as e:
                st.error(f"❌ Dispatch failed: {e}")

with col_btn2:
    if st.button("💬 Post Summary to MS Teams"):
        with st.spinner("Dispatching shift table to MS Teams..."):
            success, msg = send_to_teams(markdown_table_str, formatted_date_str)
            if success:
                st.success(f"✅ {msg}")
            else:
                st.error(f"❌ Teams Dispatch Failed: {msg}")