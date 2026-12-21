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
APP_URL = "https://shift-roster-automation-nrg8ndrrz2jdtbml6txg4q.streamlit.app"

SHIFT_OPTIONS = [
    "6:00 AM – 3:00 PM",
    "10:00 AM – 7:00 PM",
    "2:00 PM – 11:00 PM",
    "10:00 PM – 7:00 AM",
    "6:00 AM – 10:00 AM & 7:00 PM – 11:00 PM"
]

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
MISSED_ALERTS_FILE = "missed_alerts.json"

DEFAULT_EMPLOYEE_PASSWORDS = {
    "Deepak": "Deepak@123",
    "Jashika": "Jashika@123",
    "Nitin": "Nitin@123",
    "Ruchi": "Ruchi@123",
    "Mayank": "Mayank@123",
    "Rajat Kumawat": "Rajat@123",
    "Ajeet": "Ajeet@123",
}

DEFAULT_ROSTER_DATA = [
    {"Employee": "Deepak", "Email": "Deepak.bairwa@bminfotradegroup.com", "Regular Shift": "10:00 AM – 7:00 PM", "Weekly Off": "Sunday", "Status": "Working", "Replacement": "None"},
    {"Employee": "Jashika", "Email": "jashika.sahu@bminfotradegroup.com", "Regular Shift": "2:00 PM – 11:00 PM", "Weekly Off": "Thursday", "Status": "Working", "Replacement": "None"},
    {"Employee": "Nitin", "Email": "nitin.jangir@bminfotradegroup.com", "Regular Shift": "6:00 AM – 3:00 PM", "Weekly Off": "Tuesday", "Status": "Working", "Replacement": "None"},
    {"Employee": "Ruchi", "Email": "ruchi.sharma@bminfotradegroup.com", "Regular Shift": "10:00 AM – 7:00 PM", "Weekly Off": "Wednesday", "Status": "Working", "Replacement": "None"},
    {"Employee": "Mayank", "Email": "mayank.mishra@bminfotradegroup.com", "Regular Shift": "10:00 PM – 7:00 AM", "Weekly Off": "Saturday", "Status": "Working", "Replacement": "None"},
    {"Employee": "Ajeet", "Email": "ajeet.singh@bminfotradegroup.com", "Regular Shift": "10:00 AM – 7:00 PM", "Weekly Off": "Sunday", "Status": "Working", "Replacement": "None"},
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

SHIFTS_CHANNEL_WEBHOOK_URL = "https://default43b2ab88f668409fba768db3e53453.ae.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/18/workflows/ffcba37db5d5468f89bbc098423f59a8/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=QRmZcrd1Y0_c3jS07-xeeShidfh6C5EXsMfttncIGgU"
FULL_DAY_MIN_HOURS = 8
STALE_PUNCH_HOURS = 20
PUNCH_FILE = "punch_records.json"
IST = timezone(timedelta(hours=5, minutes=30))

# --- MISSED PUNCH-IN AUTO REMINDER (15 MIN GRACE -> MS TEAMS ONLY) ---
def _load_sent_missed_alerts():
    sent = set()
    if cosmos_db:
        try:
            items = list(cosmos_db["audit_logs"].read_all_items())
            for it in items:
                if it.get("Action") == "Missed Punch-In Alert" and it.get("AlertKey"):
                    sent.add(it["AlertKey"])
            return sent
        except Exception:
            pass
    if os.path.exists(MISSED_ALERTS_FILE):
        try:
            with open(MISSED_ALERTS_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            pass
    return sent

def _save_sent_missed_alert(alert_key, emp_name, date_disp, shift_str):
    if cosmos_db:
        try:
            cosmos_db["audit_logs"].upsert_item({
                "id": str(uuid.uuid4()),
                "Timestamp": datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S"),
                "Employee": emp_name,
                "Date": date_disp,
                "Requested Shift": shift_str,
                "Action": "Missed Punch-In Alert",
                "AlertKey": alert_key
            })
        except Exception:
            pass
    try:
        existing = _load_sent_missed_alerts()
        existing.add(alert_key)
        with open(MISSED_ALERTS_FILE, "w", encoding="utf-8") as f:
            json.dump(list(existing), f, indent=2)
    except Exception:
        pass

def _parse_shift_slots(shift_str, base_date):
    slots = []
    parts = [p.strip() for p in shift_str.split("&")]
    for part in parts:
        sep = "–" if "–" in part else "-"
        if sep not in part:
            continue
        s_str, e_str = part.split(sep, 1)
        try:
            s_time = datetime.strptime(s_str.strip(), "%I:%M %p").time()
            e_time = datetime.strptime(e_str.strip(), "%I:%M %p").time()
            s_dt = datetime.combine(base_date, s_time, tzinfo=IST)
            e_dt = datetime.combine(base_date, e_time, tzinfo=IST)
            if e_dt <= s_dt:
                e_dt += timedelta(days=1)
            slots.append((s_dt, e_dt, part.strip()))
        except Exception:
            continue
    return slots

def _dispatch_missed_punch_alert(emp_name, emp_email, shift_slot, date_disp):
    teams_webhook_url = "https://default43b2ab88f668409fba768db3e53453.ae.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/28/workflows/8543139c99864356a3b0d9ad146131a0/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=-aClVdRv2_85uO0w8frt8O-qtJVX6aEnxiYeSmolQ8Q"
    alert_text = f"⚠️ **Missed Punch-In Alert:** **{emp_name}** ({emp_email}) has not punched in for shift **{shift_slot}** on **{date_disp}** (15+ mins past shift start)."
    payload = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "contentUrl": None,
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptivecard.json",
                    "type": "AdaptiveCard",
                    "version": "1.2",
                    "body": [
                        {"type": "TextBlock", "text": "⏰ Missed Punch-In Reminder", "weight": "Bolder", "size": "Medium", "color": "Attention"},
                        {"type": "TextBlock", "text": alert_text, "wrap": True, "spacing": "Small"}
                    ]
                }
            }
        ]
    }
    try:
        requests.post(teams_webhook_url, json=payload, timeout=10)
    except Exception:
        pass

def check_missed_punch_in_alerts(roster_df, punch_records):
    now = datetime.now(IST)
    today_key = now.strftime("%Y-%m-%d")
    today_day = now.strftime("%A").lower()
    date_disp = now.strftime("%d-%b-%Y (%A)")
    sent_alerts = _load_sent_missed_alerts()

    for _, row in roster_df.iterrows():
        emp = row["Employee"]
        emp_email = row.get("Email", "")
        shift_str = row["Regular Shift"]
        weekly_off = row.get("Weekly Off", "").strip().lower()
        status = row.get("Status", "Working")

        if weekly_off == today_day or status in ("Weekly Off", "On Leave"):
            continue

        slots = _parse_shift_slots(shift_str, now.date())
        emp_today_punches = [
            datetime.fromisoformat(p["Punch In"])
            for p in punch_records
            if p.get("Employee") == emp and p.get("Date") == today_key and p.get("Punch In")
        ]

        for idx, (s_dt, e_dt, slot_label) in enumerate(slots):
            grace_deadline = s_dt + timedelta(minutes=15)
            if grace_deadline <= now <= e_dt:
                slot_punched = any((s_dt - timedelta(minutes=30)) <= p_dt <= e_dt for p_dt in emp_today_punches)
                alert_key = f"{today_key}_{emp}_slot{idx+1}"
                if not slot_punched and alert_key not in sent_alerts:
                    _dispatch_missed_punch_alert(emp, emp_email, slot_label, date_disp)
                    _save_sent_missed_alert(alert_key, emp, date_disp, slot_label)
                    sent_alerts.add(alert_key)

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
LOGO_B64 = ""  # <-- Yahan apni purani app.py wali LOGO_B64 string paste kar dein (ya aise hi chhod dein)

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
                    if st.session_state.logged_in_emp is None and "yogesh" in clean_email:
                        st.session_state.logged_in_emp = "Yogesh"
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
    if st.query_params.get("cron") == "check_missed":
        tmp_punches = []
        if cosmos_db:
            try:
                tmp_punches = list(cosmos_db["punch_records"].read_all_items())
            except Exception:
                pass
        elif os.path.exists(PUNCH_FILE):
            try:
                with open(PUNCH_FILE, "r", encoding="utf-8") as f:
                    tmp_punches = json.load(f)
            except Exception:
                pass
        check_missed_punch_in_alerts(st.session_state.roster, tmp_punches)
        st.success("✅ Cron missed punch-in check executed.")
    st.stop()

# ==============================================================================
# AUTHENTICATED DASHBOARD
# ==============================================================================

def send_teams_approval_alert(req_data):
    power_automate_url = "https://default43b2ab88f668409fba768db3e53453.ae.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/06/workflows/223fb75256a648a583e164237a0df6f5/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=WajEXJ2epD374Y8e9_VkfJNGgCyuCOpK-9UNNf8OgTI"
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
    teams_webhook_url = "https://default43b2ab88f668409fba768db3e53453.ae.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/28/workflows/8543139c99864356a3b0d9ad146131a0/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=-aClVdRv2_85uO0w8frt8O-qtJVX6aEnxiYeSmolQ8Q"
    payload = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "contentUrl": None,
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptivecard.json",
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
    emp_matches = st.session_state.roster.loc[st.session_state.roster["Employee"] == rec["Employee"], "Email"].values
    emp_email = emp_matches[0] if len(emp_matches) > 0 else ""

    base_date = datetime.strptime(rec["Date"], "%Y-%m-%d")
    slots = _parse_shift_slots(rec["Shift"], base_date)
    if slots:
        shift_start_dt = slots[0][0]
        shift_end_dt = slots[-1][1]
    else:
        shift_start_dt = datetime.combine(base_date, datetime.strptime("10:00 AM", "%I:%M %p").time(), tzinfo=IST)
        shift_end_dt = shift_start_dt + timedelta(hours=9)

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
                    "$schema": "http://adaptivecards.io/schemas/adaptivecard.json",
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

# Run 15-Minute Missed Punch-In Check automatically (Teams Only)
_reload_punches_from_cosmos()
check_missed_punch_in_alerts(st.session_state.roster, punch_store["records"])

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
        with st.form("add_emp_form", clear_on_submit=True):
            st.markdown("**➕ Add New Employee**")
            new_emp_name = st.text_input("Full Name", placeholder="e.g. Rahul Sharma")
            new_emp_email = st.text_input("Work Email", placeholder="rahul@bminfotradegroup.com")
            new_emp_pass = st.text_input("Login Passkey", placeholder="e.g. Rahul@123")
            new_emp_shift = st.selectbox(
                "Regular Shift",
                SHIFT_OPTIONS,
                index=1
            )
            new_emp_off = st.selectbox(
                "Weekly Off",
                ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
                index=6
            )
            submitted_add = st.form_submit_button("Add to Roster", type="primary")

        if submitted_add:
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
        st.markdown("**🔑 Update Email / Passkey**")
        upd_emp = st.selectbox("Select Employee", list(st.session_state.roster["Employee"]), key="upd_emp_select")
        curr_emp_email = st.session_state.roster.loc[st.session_state.roster["Employee"] == upd_emp, "Email"].values[0]
        upd_email_val = st.text_input("Work Email (@bminfotradegroup.com)", value=curr_emp_email, key="upd_emp_email")
        upd_pass_val = st.text_input("Set / Reset Passkey", value=EMPLOYEE_PASSWORDS.get(upd_emp, ""), key="upd_emp_pass")
        if st.button("Save Credentials", key="btn_upd_creds"):
            if upd_email_val.strip() and upd_pass_val.strip():
                e_idx = st.session_state.roster[st.session_state.roster["Employee"] == upd_emp].index[0]
                st.session_state.roster.at[e_idx, "Email"] = upd_email_val.strip()
                save_roster_df(st.session_state.roster)
                EMPLOYEE_PASSWORDS[upd_emp] = upd_pass_val.strip()
                save_employee_passwords(EMPLOYEE_PASSWORDS)
                st.success(f"✅ Updated credentials for {upd_emp}!")
                st.rerun()
            else:
                st.error("Email and Passkey cannot be empty.")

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
                new_s = shift_rotation_map.get(current_s, current_s if "&" in current_s else "10:00 AM – 7:00 PM")
                new_off = shift_to_off_map.get(new_s, row["Weekly Off"] if "&" in new_s else "Sunday")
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

emp_roster_rows = st.session_state.roster.loc[st.session_state.roster["Employee"] == selected_emp]
current_shift = emp_roster_rows["Regular Shift"].values[0] if len(emp_roster_rows) > 0 else "10:00 AM – 7:00 PM"
current_status = emp_roster_rows["Status"].values[0] if len(emp_roster_rows) > 0 else "Working"

shift_options = SHIFT_OPTIONS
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
    if st.session_state.logged_in_emp and st.session_state.logged_in_emp in list(st.session_state.roster["Employee"]):
        punch_emp = st.session_state.logged_in_emp
    else:
        punch_emp = st.selectbox("Select Employee", list(st.session_state.roster["Employee"]), key="admin_punch_emp")

    st.caption(f"Logged in as **{punch_emp}** · Select your shift timing, then Punch In when your shift starts and Punch Out when you leave (IST).")

    pe1, pe2 = st.columns(2)
    with pe1:
        st.text_input("Employee", value=punch_emp, disabled=True, key="locked_emp_name")
    with pe2:
        emp_default_shift = st.session_state.roster.loc[st.session_state.roster["Employee"] == punch_emp, "Regular Shift"].values[0]
        all_shifts = SHIFT_OPTIONS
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
                st.write(f"📌 **{req['Employee']}** requested change for **{req['Date']}** → Shift: **{req['Shift']}** | Status: **{req['Status']}** | Replacement: **{req['Replacement']}**")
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
