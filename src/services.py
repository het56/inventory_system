import pandas as pd
from datetime import datetime, timedelta
import io
import calendar
import sqlite3
import json
import hashlib
import os

# ============================================================
# HELPERS
# ============================================================
def clean_text(value):
    if pd.isna(value) or value == "" or value is None: return ""
    return str(value).replace("\n", "").replace("\r", "").strip().upper()

def find_column(df, keyword):
    keyword = keyword.lower()
    for column in df.columns:
        col_str = str(column).replace("\n", "").replace("\r", "").strip().lower()
        if keyword in col_str: return column
    return None

def find_header_row(raw_df):
    for row_index in range(len(raw_df)):
        for value in raw_df.iloc[row_index]:
            val_str = str(value).replace("\n", "").strip().lower()
            if pd.notna(value) and (val_str == "bal" or val_str == "balance"): 
                return row_index
    raise ValueError("Balance column not found.")

def load_sheet(file_bytes, sheet_name):
    raw_df = pd.read_excel(io.BytesIO(file_bytes), sheet_name=sheet_name, header=None)
    header_row = find_header_row(raw_df)
    return pd.read_excel(io.BytesIO(file_bytes), sheet_name=sheet_name, header=header_row)

def _fmt(val):
    try: return float(val) if pd.notna(val) and val != "" else None
    except (ValueError, TypeError): return None

# FIX: Automatically formats document numbers to string and removes Excel's .0 float glitch
def _fmt_str(val):
    if pd.isna(val): return ""
    v = str(val).strip()
    if v.endswith(".0"): v = v[:-2]
    if v.lower() == "nan": return ""
    return v

# ============================================================
# INVENTORY MANAGER (SERVICE LAYER)
# ============================================================
class InventoryManager:
    def __init__(self):
        appdata_path = os.getenv('APPDATA')
        secure_folder = os.path.join(appdata_path, "GEF_Inventory_Data")
        os.makedirs(secure_folder, exist_ok=True)

        self.db_path = os.path.join(secure_folder, "gef_inventory.db")
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.inventory = {}
        self.history = [] 
        self.uploaded_dates = set() 
        self._init_db()

    def _reload_memory(self, material):
        table = "cu" if material == "CU" else material.lower()
        df = pd.read_sql(f"SELECT * FROM {table}", self.conn)
        for col in ['width', 'thickness', 'dia', 'moq', 'reorder_level', 'balance']:
            if col in df.columns: df[col] = pd.to_numeric(df[col], errors='coerce')
        self.inventory[material] = df

    def _init_db(self):
        try:
            self.conn.execute("ALTER TABLE history ADD COLUMN document_no TEXT")
        except Exception: pass 

        for table in ["cu", "aluminium", "brass"]:
            for col, dtype in [("location", "TEXT"), ("reorder_level", "REAL"), ("lead_time", "TEXT"), ("document_no", "TEXT")]:
                try:
                    self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {dtype}")
                except Exception: pass
        self.conn.commit()

        try: self._reload_memory("CU")
        except Exception: self.inventory["CU"] = pd.DataFrame(columns=["document_no", "hardness", "width", "thickness", "type", "location", "reorder_level", "lead_time", "moq", "balance"])

        try: self._reload_memory("Aluminium")
        except Exception: self.inventory["Aluminium"] = pd.DataFrame(columns=["document_no", "type", "width", "thickness", "location", "reorder_level", "lead_time", "moq", "balance"])

        try: self._reload_memory("Brass")
        except Exception: self.inventory["Brass"] = pd.DataFrame(columns=["document_no", "dia", "location", "reorder_level", "lead_time", "moq", "balance"])

        try:
            hist_df = pd.read_sql("SELECT * FROM history ORDER BY rowid DESC", self.conn)
            self.history = hist_df.to_dict('records')
        except Exception: self.history = []

        try:
            dates_df = pd.read_sql("SELECT date FROM tally_dates", self.conn)
            self.uploaded_dates = set(dates_df['date'].tolist())
        except Exception: self.uploaded_dates = set()

        try:
            self.conn.execute("CREATE TABLE IF NOT EXISTS admin_users (username TEXT PRIMARY KEY, password_hash TEXT)")
            cursor = self.conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM admin_users")
            if cursor.fetchone()[0] == 0:
                default_hash = hashlib.sha256("admin123".encode()).hexdigest()
                cursor.execute("INSERT INTO admin_users (username, password_hash) VALUES (?, ?)", ("admin", default_hash))
                self.conn.commit()
        except Exception as e: print(f"Warning setting up admin users: {e}")

    def verify_password(self, password, username="admin"):
        if not password: return False
        pass_hash = hashlib.sha256(password.strip().encode()).hexdigest()
        cursor = self.conn.cursor()
        cursor.execute("SELECT password_hash FROM admin_users WHERE username = ?", (username,))
        row = cursor.fetchone()
        return bool(row and row[0] == pass_hash)

    def get_summary(self):
        summary = {}
        for mat in ["CU", "Aluminium", "Brass"]:
            if mat in self.inventory and not self.inventory[mat].empty:
                summary[mat] = round(float(self.inventory[mat]["balance"].sum()), 2)
            else:
                summary[mat] = 0.0
        return summary

    def get_monthly_report(self, target_year=None, target_month=None):
        today = datetime.now()
        if target_year and target_month:
            target_year, target_month = int(target_year), int(target_month)
            first_day = datetime(target_year, target_month, 1)
            if target_year == today.year and target_month == today.month: last_day = today
            else: last_day = datetime(target_year, target_month, calendar.monthrange(target_year, target_month)[1])
        else:
            first_day = today.replace(day=1)
            last_day = today

        date_strs = [(first_day + timedelta(days=i)).strftime("%Y-%m-%d") for i in range((last_day - first_day).days + 1)]
        hist_df = pd.DataFrame(self.history) if self.history else pd.DataFrame(columns=["date", "material", "desc", "qty", "type"])
        output_sheets = {}

        for mat in ["CU", "Aluminium", "Brass"]:
            df = self.inventory[mat].copy()
            result_rows = []
            for _, row in df.iterrows():
                w, t, d = _fmt(row.get('width')), _fmt(row.get('thickness')), _fmt(row.get('dia'))

                if mat == "CU": mat_name = f"{row['hardness']} | W:{w} T:{t} Type:{row['type']}"
                elif mat == "Aluminium": mat_name = f"{row['type']} | W:{w} T:{t}"
                elif mat == "Brass": mat_name = f"Brass | Dia:{d}"

                bal = round(float(row['balance']) if pd.notna(row['balance']) else 0.0, 2)
                row_data = {'Material Name': mat_name}

                for d_str in date_strs:
                    ins, outs = 0.0, 0.0
                    if not hist_df.empty:
                        if mat == "CU": desc = f"W:{w} T:{t} Type:{row['type']}"
                        elif mat == "Aluminium": desc = f"W:{w} T:{t} Type:{row['type']}"
                        elif mat == "Brass": desc = f"Dia:{d}"
                        day_hist = hist_df[(hist_df['date'] == d_str) & (hist_df['material'] == mat) & (hist_df['desc'] == desc)]
                        ins = float(day_hist[day_hist['type'] == 'IN']['qty'].sum())
                        outs = float(day_hist[day_hist['type'] == 'OUT']['qty'].sum())

                    row_data[f"{d_str}_IN"] = ins if ins > 0 else ""
                    row_data[f"{d_str}_OUT"] = outs if outs > 0 else ""

                row_data['Total Bal'] = bal
                result_rows.append(row_data)
            output_sheets[mat] = result_rows

        return {"dates": date_strs, "sheets": output_sheets}

    def process_master_sheet(self, file_bytes):
        try:
            today_str = datetime.now().strftime("%Y-%m-%d")
            time_str = datetime.now().strftime("%H:%M:%S")
            hist_records = []

            # 1. CU
            try:
                df_cu = load_sheet(file_bytes, "CU")
                bal_col = find_column(df_cu, "bal")
                w_col = find_column(df_cu, "width"); t_col = find_column(df_cu, "thickness")
                r_col = find_column(df_cu, "radius") or find_column(df_cu, "type")
                rem_col = find_column(df_cu, "hardness") or find_column(df_cu, "remarks") or find_column(df_cu, "category")
                moq_col = find_column(df_cu, "moq"); loc_col = find_column(df_cu, "loc")
                reorder_col = find_column(df_cu, "reorder"); lead_col = find_column(df_cu, "lead")
                
                doc_col = find_column(df_cu, "document") or find_column(df_cu, "order") or find_column(df_cu, "bill") or find_column(df_cu, "invoice")
                if not doc_col: return {"success": False, "message": "Document/Bill No column is missing in the CU Master sheet."}

                records = []
                current_hardness = "REGULAR"
                for index, row in df_cu.iterrows():
                    balance = row.get(bal_col) if bal_col else None
                    if pd.isna(balance) or str(balance).strip() == "": break
                    balance = pd.to_numeric(balance, errors="coerce")
                    if pd.isna(balance): continue

                    rem = clean_text(row.get(rem_col)) if rem_col else ""
                    if rem != "": current_hardness = rem
                    
                    doc_val = _fmt_str(row.get(doc_col))
                    if not doc_val: 
                        return {"success": False, "message": f"Document No is compulsory for all items! Missing in CU sheet (Row {index+2})."}

                    w = _fmt(row.get(w_col)); t = _fmt(row.get(t_col)); ty = clean_text(row.get(r_col))
                    records.append({ 
                        "document_no": doc_val, "hardness": current_hardness, "width": w, "thickness": t, "type": ty, 
                        "location": str(row.get(loc_col)).strip() if loc_col and pd.notna(row.get(loc_col)) else "",
                        "reorder_level": _fmt(row.get(reorder_col)) if reorder_col else "",
                        "lead_time": str(row.get(lead_col)).strip() if lead_col and pd.notna(row.get(lead_col)) else "",
                        "moq": _fmt(row.get(moq_col)) if moq_col else "", "balance": balance 
                    })
                    
                    if balance > 0:
                        desc = f"W:{w} T:{t} Type:{ty}"
                        hist_records.append({"date": today_str, "time": time_str, "material": "CU", "desc": desc, "qty": balance, "type": "IN", "document_no": doc_val})

                self.inventory["CU"] = pd.DataFrame(records)
                self.inventory["CU"].to_sql("cu", self.conn, if_exists="replace", index=False)
                self._reload_memory("CU")
            except Exception as e: print(f"Warning mapping CU: {e}")

            # 2. Aluminium
            try:
                df_al = load_sheet(file_bytes, "Aluminium")
                bal_col = find_column(df_al, "bal")
                w_col = find_column(df_al, "width"); t_col = find_column(df_al, "thickness"); 
                moq_col = find_column(df_al, "moq"); loc_col = find_column(df_al, "loc")
                reorder_col = find_column(df_al, "reorder"); lead_col = find_column(df_al, "lead")
                
                doc_col = find_column(df_al, "document") or find_column(df_al, "order") or find_column(df_al, "bill") or find_column(df_al, "invoice")
                if not doc_col: return {"success": False, "message": "Document/Bill No column is missing in the Aluminium Master sheet."}

                records = []
                current_type = "REGULAR"
                for index, row in df_al.iterrows():
                    balance = row.get(bal_col) if bal_col else None
                    if pd.isna(balance) or str(balance).strip() == "": break
                    balance = pd.to_numeric(balance, errors="coerce")
                    if pd.isna(balance): continue

                    tv = clean_text(row.iloc[0])
                    if tv != "": current_type = tv
                    
                    doc_val = _fmt_str(row.get(doc_col))
                    if not doc_val: 
                        return {"success": False, "message": f"Document No is compulsory for all items! Missing in Aluminium sheet (Row {index+2})."}

                    w = _fmt(row.get(w_col)); t = _fmt(row.get(t_col))
                    records.append({ 
                        "document_no": doc_val, "type": current_type, "width": w, "thickness": t, 
                        "location": str(row.get(loc_col)).strip() if loc_col and pd.notna(row.get(loc_col)) else "",
                        "reorder_level": _fmt(row.get(reorder_col)) if reorder_col else "",
                        "lead_time": str(row.get(lead_col)).strip() if lead_col and pd.notna(row.get(lead_col)) else "",
                        "moq": _fmt(row.get(moq_col)) if moq_col else "", "balance": balance 
                    })
                    
                    if balance > 0:
                        desc = f"W:{w} T:{t} Type:{current_type}"
                        hist_records.append({"date": today_str, "time": time_str, "material": "Aluminium", "desc": desc, "qty": balance, "type": "IN", "document_no": doc_val})

                self.inventory["Aluminium"] = pd.DataFrame(records)
                self.inventory["Aluminium"].to_sql("aluminium", self.conn, if_exists="replace", index=False)
                self._reload_memory("Aluminium")
            except Exception as e: print(f"Warning mapping Aluminium: {e}")

            # 3. Brass
            try:
                df_br = load_sheet(file_bytes, "Brass")
                bal_col = find_column(df_br, "bal"); d_col = find_column(df_br, "dia"); 
                moq_col = find_column(df_br, "moq"); loc_col = find_column(df_br, "loc")
                reorder_col = find_column(df_br, "reorder"); lead_col = find_column(df_br, "lead")
                
                doc_col = find_column(df_br, "document") or find_column(df_br, "order") or find_column(df_br, "bill") or find_column(df_br, "invoice")
                if not doc_col: return {"success": False, "message": "Document/Bill No column is missing in the Brass Master sheet."}

                records = []
                for index, row in df_br.iterrows():
                    balance = row.get(bal_col) if bal_col else None
                    if pd.isna(balance) or str(balance).strip() == "": break
                    balance = pd.to_numeric(balance, errors="coerce")
                    if pd.isna(balance): continue
                    
                    doc_val = _fmt_str(row.get(doc_col))
                    if not doc_val: 
                        return {"success": False, "message": f"Document No is compulsory for all items! Missing in Brass sheet (Row {index+2})."}
                    
                    d = _fmt(row.get(d_col))
                    records.append({ 
                        "document_no": doc_val, "dia": d, 
                        "location": str(row.get(loc_col)).strip() if loc_col and pd.notna(row.get(loc_col)) else "",
                        "reorder_level": _fmt(row.get(reorder_col)) if reorder_col else "",
                        "lead_time": str(row.get(lead_col)).strip() if lead_col and pd.notna(row.get(lead_col)) else "",
                        "moq": _fmt(row.get(moq_col)) if moq_col else "", "balance": balance 
                    })

                    if balance > 0:
                        hist_records.append({"date": today_str, "time": time_str, "material": "Brass", "desc": f"Dia:{d}", "qty": balance, "type": "IN", "document_no": doc_val})

                self.inventory["Brass"] = pd.DataFrame(records)
                self.inventory["Brass"].to_sql("brass", self.conn, if_exists="replace", index=False)
                self._reload_memory("Brass")
            except Exception as e: print(f"Warning mapping Brass: {e}")

            if hist_records:
                self.history = hist_records + self.history
                pd.DataFrame(hist_records).to_sql("history", self.conn, if_exists="append", index=False)

            return {"success": True, "message": "Master sheet uploaded successfully! Initial stocks logged."}
        except Exception as e: return {"success": False, "message": f"Failed to read master file: {str(e)}"}

    def get_master_data(self, material):
        try:
            table = "cu" if material == "CU" else material.lower()
            df = pd.read_sql(f"SELECT rowid as id, * FROM {table}", self.conn)
            df = df.where(pd.notnull(df), None) 
            return json.loads(df.to_json(orient="records"))
        except Exception: return []

    def _clean_dict(self, data):
        cleaned = {}
        for k, v in data.items():
            if k in ['width', 'thickness', 'dia', 'moq', 'reorder_level', 'balance']: cleaned[k] = _fmt(v)
            elif k == 'document_no': cleaned[k] = _fmt_str(v)
            else: cleaned[k] = clean_text(v) if k not in ['location', 'lead_time'] else str(v).strip()
        return cleaned

    def save_master_row(self, material, row_id, data):
        try:
            table = "cu" if material == "CU" else material.lower()
            valid_cols = list(self.inventory[material].columns)

            cleaned_data = self._clean_dict(data)
            filtered_data = {k: v for k, v in cleaned_data.items() if k in valid_cols}

            if 'balance' in filtered_data and filtered_data['balance'] is None:
                filtered_data['balance'] = 0.0

            if filtered_data.get('balance') is not None and float(filtered_data['balance']) < 0:
                return {"success": False, "message": "Starting balance cannot be negative."}

            if not row_id:
                if material == "CU": mask = self._match_cu(self.inventory["CU"], filtered_data.get('hardness'), filtered_data.get('width'), filtered_data.get('thickness'), filtered_data.get('type'))
                elif material == "Aluminium": mask = self._match_al(self.inventory["Aluminium"], filtered_data.get('width'), filtered_data.get('thickness'), filtered_data.get('type'))
                elif material == "Brass": mask = self._match_br(self.inventory["Brass"], filtered_data.get('dia'))

                if mask is not None and mask.any():
                    return {"success": False, "message": "An item with these exact dimensions and type already exists in the Master Database. You cannot add a duplicate."}

            cursor = self.conn.cursor()

            if row_id: 
                sets = ", ".join([f"{k} = ?" for k in filtered_data.keys()])
                values = list(filtered_data.values()) + [row_id]
                cursor.execute(f"UPDATE {table} SET {sets} WHERE rowid = ?", values)
            else:
                cols = ", ".join(filtered_data.keys())
                placeholders = ", ".join(["?"] * len(filtered_data))
                values = tuple(filtered_data.values())
                cursor.execute(f"INSERT INTO {table} ({cols}) VALUES ({placeholders})", values)
                
                if filtered_data.get('balance', 0) > 0:
                    desc = ""
                    if material == "CU": desc = f"W:{_fmt(filtered_data.get('width'))} T:{_fmt(filtered_data.get('thickness'))} Type:{clean_text(filtered_data.get('type'))}"
                    elif material == "Aluminium": desc = f"W:{_fmt(filtered_data.get('width'))} T:{_fmt(filtered_data.get('thickness'))} Type:{clean_text(filtered_data.get('type','REGULAR'))}"
                    elif material == "Brass": desc = f"Dia:{_fmt(filtered_data.get('dia'))}"

                    doc_no_log = filtered_data.get('document_no') or "ADMIN_ADD"

                    hist_rec = {"date": datetime.now().strftime("%Y-%m-%d"), "time": datetime.now().strftime("%H:%M:%S"), "material": material, "desc": desc, "qty": filtered_data['balance'], "type": "IN", "document_no": doc_no_log}
                    self.history.insert(0, hist_rec)
                    pd.DataFrame([hist_rec]).to_sql("history", self.conn, if_exists="append", index=False)

            self.conn.commit()
            self._reload_memory(material)
            return {"success": True, "message": "Master database updated successfully."}
        except Exception as e: return {"success": False, "message": str(e)}

    def delete_master_row(self, material, row_id):
        try:
            table = "cu" if material == "CU" else material.lower()
            cursor = self.conn.cursor()
            cursor.execute(f"DELETE FROM {table} WHERE rowid = ?", (row_id,))
            self.conn.commit()
            self._reload_memory(material)
            return {"success": True, "message": "Row deleted successfully."}
        except Exception as e: return {"success": False, "message": str(e)}

    def _match_cu(self, df, hardness, w, t, m_type):
        hardness = clean_text(hardness) or "REGULAR"
        m_type = clean_text(m_type)
        m_h = df["hardness"].fillna("").str.upper() == hardness
        m_ty = df["type"].fillna("").str.upper() == m_type
        m_w = df["width"].isna() if w is None or w == "" else df["width"] == float(w)
        m_t = df["thickness"].isna() if t is None or t == "" else df["thickness"] == float(t)
        return m_h & m_w & m_t & m_ty

    def _match_al(self, df, w, t, m_type):
        m_type = clean_text(m_type) or "REGULAR"
        m_ty = df["type"].fillna("").str.upper() == m_type
        m_w = df["width"].isna() if w is None or w == "" else df["width"] == float(w)
        m_t = df["thickness"].isna() if t is None or t == "" else df["thickness"] == float(t)
        return m_ty & m_w & m_t

    def _match_br(self, df, d):
        return df["dia"].isna() if d is None or d == "" else df["dia"] == float(d)

    def use_cu(self, quantity, hardness="REGULAR", width=None, thickness=None, material_type=None, action_date=None):
        df = self.inventory["CU"]
        mask = self._match_cu(df, hardness, width, thickness, material_type)
        return self._consume(df, df.index[mask], quantity, {"material": "CU", "desc": f"W:{_fmt(width)} T:{_fmt(thickness)} Type:{clean_text(material_type)}"}, action_date)

    def use_aluminium(self, quantity, width=None, thickness=None, material_type="REGULAR", action_date=None):
        df = self.inventory["Aluminium"]
        mask = self._match_al(df, width, thickness, material_type)
        return self._consume(df, df.index[mask], quantity, {"material": "Aluminium", "desc": f"W:{_fmt(width)} T:{_fmt(thickness)} Type:{clean_text(material_type) or 'REGULAR'}"}, action_date)

    def use_brass(self, quantity, dia, action_date=None):
        df = self.inventory["Brass"]
        mask = self._match_br(df, dia)
        return self._consume(df, df.index[mask], quantity, {"material": "Brass", "desc": f"Dia:{_fmt(dia)}"}, action_date)

    def _consume(self, df, matching_rows, quantity, details, action_date):
        quantity = float(quantity)
        log_date = action_date if action_date else datetime.now().strftime("%Y-%m-%d")
        if log_date > datetime.now().strftime("%Y-%m-%d"): return {"success": False, "message": f"Cannot deduct stock for a future date ({log_date})."}

        if len(matching_rows) == 0: return {"success": False, "message": "Item not found in Master Database.", **details}
        available = float(df.loc[matching_rows, "balance"].sum())
        if available < quantity: return {"success": False, "message": f"Not sufficient quantity. Only {available} available.", **details}

        rem = quantity
        for index in matching_rows:
            cb = float(df.loc[index, "balance"])
            if rem <= 0: break
            if cb <= rem: rem -= cb; df.loc[index, "balance"] = 0
            else: df.loc[index, "balance"] = cb - rem; rem = 0

        self.inventory[details["material"]].to_sql(details["material"].lower(), self.conn, if_exists="replace", index=False)
        hist_rec = {"date": log_date, "time": datetime.now().strftime("%H:%M:%S"), "material": details["material"], "desc": details["desc"], "qty": quantity, "type": "OUT", "document_no": ""}
        self.history.insert(0, hist_rec)
        pd.DataFrame([hist_rec]).to_sql("history", self.conn, if_exists="append", index=False)
        return {"success": True, "message": "Material deducted successfully."}

    def add_cu(self, quantity, hardness="REGULAR", width=None, thickness=None, material_type=None, action_date=None, moq=None, document_no=None, location="", reorder_level=None, lead_time="", allow_new=False):
        df = self.inventory["CU"]
        mask = self._match_cu(df, hardness, width, thickness, material_type)
        new_row = {"document_no": document_no, "hardness": clean_text(hardness) or "REGULAR", "width": _fmt(width), "thickness": _fmt(thickness), "type": clean_text(material_type), "location": location, "reorder_level": reorder_level, "lead_time": lead_time, "moq": moq if moq is not None else "", "balance": 0.0}
        return self._add_stock("CU", mask, new_row, quantity, {"material": "CU", "desc": f"W:{_fmt(width)} T:{_fmt(thickness)} Type:{clean_text(material_type)}", "document_no": document_no}, action_date, allow_new)

    def add_aluminium(self, quantity, width=None, thickness=None, material_type="REGULAR", action_date=None, moq=None, document_no=None, location="", reorder_level=None, lead_time="", allow_new=False):
        df = self.inventory["Aluminium"]
        mask = self._match_al(df, width, thickness, material_type)
        new_row = {"document_no": document_no, "type": clean_text(material_type) or "REGULAR", "width": _fmt(width), "thickness": _fmt(thickness), "location": location, "reorder_level": reorder_level, "lead_time": lead_time, "moq": moq if moq is not None else "", "balance": 0.0}
        return self._add_stock("Aluminium", mask, new_row, quantity, {"material": "Aluminium", "desc": f"W:{_fmt(width)} T:{_fmt(thickness)} Type:{clean_text(material_type) or 'REGULAR'}", "document_no": document_no}, action_date, allow_new)

    def add_brass(self, quantity, dia, action_date=None, moq=None, document_no=None, location="", reorder_level=None, lead_time="", allow_new=False):
        df = self.inventory["Brass"]
        mask = self._match_br(df, dia)
        new_row = {"document_no": document_no, "dia": _fmt(dia), "location": location, "reorder_level": reorder_level, "lead_time": lead_time, "moq": moq if moq is not None else "", "balance": 0.0}
        return self._add_stock("Brass", mask, new_row, quantity, {"material": "Brass", "desc": f"Dia:{_fmt(dia)}", "document_no": document_no}, action_date, allow_new)

    def _add_stock(self, df_key, mask, new_row_dict, quantity, details, action_date, allow_new=False):
        quantity = float(quantity)
        log_date = action_date if action_date else datetime.now().strftime("%Y-%m-%d")
        if log_date > datetime.now().strftime("%Y-%m-%d"): return {"success": False, "message": f"Cannot add stock for a future date ({log_date})."}

        df = self.inventory[df_key]
        matching_rows = df.index[mask]

        if len(matching_rows) == 0:
            if not allow_new: return {"success": False, "message": "Item not found in Master Database."}
            else:
                new_row_dict["balance"] = quantity
                new_df = pd.DataFrame([new_row_dict])
                if not df.empty: self.inventory[df_key] = pd.concat([df, new_df], ignore_index=True)
                else: self.inventory[df_key] = new_df
        else:
            self.inventory[df_key].loc[matching_rows[0], "balance"] += quantity

        self.inventory[df_key].to_sql(df_key.lower(), self.conn, if_exists="replace", index=False)
        hist_rec = {"date": log_date, "time": datetime.now().strftime("%H:%M:%S"), "material": details["material"], "desc": details["desc"], "qty": quantity, "type": "IN", "document_no": details.get("document_no") or ""}
        self.history.insert(0, hist_rec)
        pd.DataFrame([hist_rec]).to_sql("history", self.conn, if_exists="append", index=False)
        return {"success": True, "message": "Material added successfully."}

    def process_tally_sheet(self, file_bytes):
        try:
            raw_df = pd.read_excel(io.BytesIO(file_bytes))
            
            qty_col = find_column(raw_df, "inward") or find_column(raw_df, "qty")
            date_col = find_column(raw_df, "date")
            mat_col = find_column(raw_df, "material")
            hard_col = find_column(raw_df, "hard")
            w_col = find_column(raw_df, "width")
            t_col = find_column(raw_df, "thick")
            dia_col = find_column(raw_df, "dia")
            type_col = find_column(raw_df, "type")
            moq_col = find_column(raw_df, "moq")
            doc_col = find_column(raw_df, "document") or find_column(raw_df, "order") or find_column(raw_df, "bill") or find_column(raw_df, "invoice") or find_column(raw_df, "ref")
            
            loc_col = find_column(raw_df, "loc") or find_column(raw_df, "position")
            reorder_col = find_column(raw_df, "reorder")
            lead_col = find_column(raw_df, "lead")

            if not qty_col or not date_col or not mat_col or not doc_col:
                return {"success": False, "message": "Could not find required columns (Date, Material, Inward Qty, Document/Order No) in Excel."}

            today_str = datetime.now().strftime("%Y-%m-%d")
            processed_count, errors = 0, []

            successfully_processed_dates = set()
            skipped_future_dates, skipped_unique_dates, skipped_duplicate_dates = set(), set(), set()

            locked_history_dates = {item["date"] for item in self.history if item.get("date")}
            history_signatures = {
                (item.get("date"), item.get("material"), item.get("desc"), item.get("qty"))
                for item in self.history if item.get("type") == "IN"
            }

            for index, row in raw_df.iterrows():
                try:
                    qty = _fmt(row.get(qty_col))
                    if not qty or qty <= 0: continue

                    date_val = row.get(date_col)
                    action_date = today_str 
                    if pd.notna(date_val) and str(date_val).strip() != "":
                        if isinstance(date_val, datetime): action_date = date_val.strftime("%Y-%m-%d")
                        else: 
                            parsed_date = pd.to_datetime(str(date_val).strip(), dayfirst=True, errors='coerce')
                            if pd.isna(parsed_date):
                                errors.append(f"Row {index+2}: Invalid Date '{date_val}'. Skipped.")
                                continue
                            action_date = parsed_date.strftime("%Y-%m-%d")

                    if action_date > today_str: 
                        skipped_future_dates.add(action_date); continue 

                    mat_raw = clean_text(row.get(mat_col))
                    width = _fmt(row.get(w_col)) if w_col else None
                    thick = _fmt(row.get(t_col)) if t_col else None
                    dia = _fmt(row.get(dia_col)) if dia_col else None
                    hardness_val = clean_text(row.get(hard_col)) if hard_col else ""
                    type_val = clean_text(row.get(type_col)) if type_col else ""
                    moq_val = _fmt(row.get(moq_col)) if moq_col else None
                    
                    doc_val = _fmt_str(row.get(doc_col))
                    
                    loc_val = str(row.get(loc_col)).strip() if loc_col and pd.notna(row.get(loc_col)) else ""
                    reorder_val = _fmt(row.get(reorder_col)) if reorder_col else None
                    lead_val = str(row.get(lead_col)).strip() if lead_col and pd.notna(row.get(lead_col)) else ""

                    if not doc_val:
                        errors.append(f"Row {index+2}: Document No is compulsory. Skipped.")
                        continue

                    if action_date in locked_history_dates: 
                        hist_mat, desc = "", ""
                        if mat_raw == "CU": hist_mat, desc = "CU", f"W:{_fmt(width)} T:{_fmt(thick)} Type:{type_val}"
                        elif mat_raw in ["ALUMINIUM", "AL"]: hist_mat, desc = "Aluminium", f"W:{_fmt(width)} T:{_fmt(thick)} Type:{type_val}"
                        elif mat_raw == "BRASS": hist_mat, desc = "Brass", f"Dia:{_fmt(dia)}"

                        signature = (action_date, hist_mat, desc, qty)
                        if signature in history_signatures: 
                            skipped_duplicate_dates.add(action_date); continue 
                        else: 
                            skipped_unique_dates.add(action_date); continue 

                    if mat_raw == "CU": result = self.add_cu(qty, hardness_val, width, thick, type_val, action_date, moq_val, doc_val, loc_val, reorder_val, lead_val, allow_new=True)
                    elif mat_raw in ["ALUMINIUM", "AL"]: result = self.add_aluminium(qty, width, thick, type_val, action_date, moq_val, doc_val, loc_val, reorder_val, lead_val, allow_new=True)
                    elif mat_raw == "BRASS": result = self.add_brass(qty, dia, action_date, moq_val, doc_val, loc_val, reorder_val, lead_val, allow_new=True)
                    else: errors.append(f"Row {index+2}: Unknown Material '{mat_raw}'"); continue

                    if not result.get("success", True): errors.append(f"Row {index+2}: {result.get('message', 'Failed to process')}")
                    else:
                        processed_count += 1
                        successfully_processed_dates.add(action_date)
                except Exception as e: errors.append(f"Row {index+2}: Failed to process - {str(e)}")

            if processed_count > 0: 
                self.uploaded_dates.update(successfully_processed_dates)
                pd.DataFrame({"date": list(successfully_processed_dates)}).to_sql("tally_dates", self.conn, if_exists="append", index=False)

            if skipped_future_dates:
                future_list = sorted(list(skipped_future_dates))
                errors.append(f"Skipped rows with future date(s): {', '.join(future_list[:3])}")
            if skipped_unique_dates:
                unique_list = sorted(list(skipped_unique_dates))
                errors.append(f"Orders for date(s) {', '.join(unique_list[:3])} clashing with a previous upload. Add manually.")
            if skipped_duplicate_dates:
                errors.append(f"Duplicate entries detected.")

            return {"success": True, "processed": processed_count, "errors": errors}
        except Exception as e: return {"success": False, "message": f"Failed to read file: {str(e)}"}