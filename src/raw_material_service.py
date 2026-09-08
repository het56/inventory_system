import pandas as pd
from datetime import datetime, timedelta
import io
import sqlite3
import os
import re

def _fmt_numeric(val):
    if pd.isna(val) or str(val).strip() == "": return 0.0
    v_str = str(val).strip().upper()
    if v_str in ["NA", "N/A", "-", "NONE", "NULL"]: return 0.0
    match = re.search(r"[-+]?(?:\d*\.\d+|\d+)", v_str)
    if match:
        try: return round(float(match.group()), 3)
        except: pass
    return 0.0

def _fmt_str(val):
    if pd.isna(val): return ""
    v = str(val).strip()
    if v.endswith(".0"): v = v[:-2]
    if v.lower() == "nan": return ""
    return v

def clean_text(value):
    if pd.isna(value) or value == "" or value is None: return ""
    return str(value).replace("\n", "").replace("\r", "").strip().upper()

class RawMaterialManager:
    def __init__(self):
        appdata_path = os.getenv('APPDATA')
        self.db_path = os.path.join(appdata_path, "GEF_Inventory_Data", "gef_raw_material.db")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._init_db()

    def _init_db(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS master (
                item TEXT PRIMARY KEY, 
                article_no TEXT, 
                make TEXT,
                description TEXT,
                moq REAL,
                reorder_level REAL,
                balance REAL,
                document_no TEXT
            )
        """)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS history (
                date TEXT, 
                time TEXT, 
                entry_timestamp TEXT, 
                item TEXT, 
                article_no TEXT, 
                make TEXT, 
                qty REAL, 
                type TEXT, 
                doc_no TEXT
            )
        """)
        # Safe migration for older DB versions if they exist
        try: self.conn.execute("ALTER TABLE master ADD COLUMN moq REAL")
        except Exception: pass
        try: self.conn.execute("ALTER TABLE master ADD COLUMN reorder_level REAL")
        except Exception: pass
        try: self.conn.execute("ALTER TABLE master ADD COLUMN document_no TEXT")
        except Exception: pass
        try: self.conn.execute("ALTER TABLE master ADD COLUMN description TEXT")
        except Exception: pass
        try: self.conn.execute("ALTER TABLE master ADD COLUMN article_no TEXT")
        except Exception: pass
        try: self.conn.execute("ALTER TABLE history ADD COLUMN article_no TEXT")
        except Exception: pass
            
        self.conn.commit()
        
    def get_master_data(self):
        try:
            import json
            df = pd.read_sql("SELECT rowid as id, * FROM master ORDER BY item ASC", self.conn)
            df = df.where(pd.notnull(df), None)
            return json.loads(df.to_json(orient="records"))
        except Exception: return []

    def save_master_row(self, row_id, data):
        try:
            item = clean_text(data.get('item'))
            article_no = clean_text(data.get('article_no'))
            make = clean_text(data.get('make'))
            description = clean_text(data.get('description'))
            moq = _fmt_numeric(data.get('moq'))
            reorder_level = _fmt_numeric(data.get('reorder_level'))
            balance = _fmt_numeric(data.get('balance'))
            doc_no = _fmt_str(data.get('document_no'))

            if balance < 0: return {"success": False, "message": "Balance cannot be negative."}
            if not item: return {"success": False, "message": "Item No is required."}

            cursor = self.conn.cursor()
            if row_id:
                cursor.execute("UPDATE master SET item=?, article_no=?, make=?, description=?, moq=?, reorder_level=?, balance=?, document_no=? WHERE rowid=?", 
                               (item, article_no, make, description, moq, reorder_level, balance, doc_no, row_id))
            else:
                cursor.execute("SELECT item FROM master WHERE item=?", (item,))
                if cursor.fetchone(): return {"success": False, "message": "This Item No already exists!"}
                cursor.execute("INSERT INTO master (item, article_no, make, description, moq, reorder_level, balance, document_no) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", 
                               (item, article_no, make, description, moq, reorder_level, balance, doc_no))
            
            self.conn.commit()
            return {"success": True, "message": "Raw Material updated successfully."}
        except Exception as e: return {"success": False, "message": str(e)}

    def delete_master_row(self, row_id):
        try:
            cursor = self.conn.cursor()
            cursor.execute("DELETE FROM master WHERE rowid = ?", (row_id,))
            self.conn.commit()
            return {"success": True, "message": "Row deleted successfully."}
        except Exception as e: return {"success": False, "message": str(e)}
        
    def get_monthly_report(self, start_date=None, end_date=None):
        today = datetime.now()
        if start_date and end_date:
            first_day = datetime.strptime(start_date, "%Y-%m-%d")
            last_day = datetime.strptime(end_date, "%Y-%m-%d")
        else:
            first_day = today.replace(day=1)
            last_day = today

        import calendar
        delta = (last_day - first_day).days
        if delta > 31: last_day = first_day + timedelta(days=31)
        elif delta < 0: last_day = first_day

        date_strs = [(first_day + timedelta(days=i)).strftime("%Y-%m-%d") for i in range((last_day - first_day).days + 1)]
        
        try: hist_df = pd.read_sql("SELECT * FROM history", self.conn)
        except: hist_df = pd.DataFrame(columns=["date", "item", "qty", "type"])
        
        df = pd.read_sql("SELECT * FROM master ORDER BY item ASC", self.conn)
        result_rows = []
        
        for _, row in df.iterrows():
            item = row['item']
            art = row.get('article_no', '')
            if not art and row.get('material'): art = row.get('material') # Fallback for old data
            make = row.get('make', '')
            desc = row.get('description', '')
            
            bal = round(float(row.get('balance', 0.0)), 3)
            row_data = { 'Item': item, 'Article No': art, 'Make': make, 'Description': desc }
            
            for d_str in date_strs:
                ins, outs = 0.0, 0.0
                if not hist_df.empty:
                    day_hist = hist_df[(hist_df['date'] == d_str) & (hist_df['item'] == item)]
                    ins = round(float(day_hist[day_hist['type'] == 'IN']['qty'].sum()), 3)
                    outs = round(float(day_hist[day_hist['type'] == 'OUT']['qty'].sum()), 3)
                row_data[f"{d_str}_IN"] = ins if ins > 0 else ""
                row_data[f"{d_str}_OUT"] = outs if outs > 0 else ""
                
            row_data['Total Bal'] = bal
            result_rows.append(row_data)
            
        return {"dates": date_strs, "sheets": {"Raw Material": result_rows}}

    def get_inventory(self):
        try:
            df = pd.read_sql("SELECT * FROM master ORDER BY item ASC", self.conn)
            return df.to_dict('records')
        except: return []

    def get_history(self):
        try:
            df = pd.read_sql("SELECT * FROM history ORDER BY rowid DESC LIMIT 5000", self.conn)
            return df.to_dict('records')
        except: return []

    def process_master_sheet(self, file_bytes):
        try:
            df = pd.read_excel(io.BytesIO(file_bytes))
            col_map = {str(c).lower().strip(): c for c in df.columns}
            
            item_col = next((col_map[k] for k in col_map if "item" in k or "part" in k), None)
            art_col = next((col_map[k] for k in col_map if "article" in k or "mat" in k), None)
            make_col = next((col_map[k] for k in col_map if "make" in k), None)
            desc_col = next((col_map[k] for k in col_map if "desc" in k or "discr" in k), None) # Handles 'Discription'
            moq_col = next((col_map[k] for k in col_map if "moq" in k), None)
            reorder_col = next((col_map[k] for k in col_map if "reorder" in k or "min" in k), None)
            
            bal_col = next((col_map[k] for k in col_map if "bal" in k or "qty" in k), None)
            if not bal_col and len(df.columns) > 0:
                # If balance isn't explicitly named "bal", assume it's the date column at the end
                bal_col = df.columns[-1] 
                
            doc_col = next((col_map[k] for k in col_map if "doc" in k or "bill" in k or "inv" in k), None)

            if not item_col: return {"success": False, "message": "Could not find 'Item' column in Master Sheet."}

            today_str = datetime.now().strftime("%Y-%m-%d")
            time_str = datetime.now().strftime("%H:%M:%S")
            entry_ts = f"{today_str} {time_str}"

            cursor = self.conn.cursor()
            for index, row in df.iterrows():
                item = clean_text(row.get(item_col))
                if not item: continue
                
                art = clean_text(row.get(art_col)) if art_col else ""
                make = clean_text(row.get(make_col)) if make_col else ""
                desc = clean_text(row.get(desc_col)) if desc_col else ""
                moq = _fmt_numeric(row.get(moq_col)) if moq_col else 0.0
                reorder = _fmt_numeric(row.get(reorder_col)) if reorder_col else 0.0
                bal = _fmt_numeric(row.get(bal_col))
                doc = _fmt_str(row.get(doc_col)) if doc_col else "MASTER_UPLOAD"
                
                cursor.execute("SELECT balance FROM master WHERE item = ?", (item,))
                exists = cursor.fetchone()
                if exists:
                    cursor.execute("UPDATE master SET article_no=?, make=?, description=?, moq=?, reorder_level=?, balance=?, document_no=? WHERE item=?",
                                   (art, make, desc, moq, reorder, bal, doc, item))
                else:
                    cursor.execute("INSERT INTO master (item, article_no, make, description, moq, reorder_level, balance, document_no) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                   (item, art, make, desc, moq, reorder, bal, doc))

                if bal > 0:
                    cursor.execute(
                        "INSERT INTO history (date, time, entry_timestamp, item, article_no, make, qty, type, doc_no) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (today_str, time_str, entry_ts, item, art, make, bal, "IN", doc)
                    )
            self.conn.commit()
            return {"success": True, "message": "Raw Material Master Uploaded Successfully!"}
        except Exception as e:
            return {"success": False, "message": f"Error parsing Raw Material Master: {str(e)}"}

    def process_tally_sheet(self, file_bytes):
        try:
            df = pd.read_excel(io.BytesIO(file_bytes))
            col_map = {str(c).lower().strip(): c for c in df.columns}
            
            date_col = next((col_map[k] for k in col_map if "date" in k), None)
            item_col = next((col_map[k] for k in col_map if "part" in k or "item" in k), None)
            qty_col = next((col_map[k] for k in col_map if "qty" in k or "quantity" in k), None)
            doc_col = next((col_map[k] for k in col_map if "inv" in k or "vouch" in k or "doc" in k), None)

            if not item_col or not qty_col:
                return {"success": False, "message": "Could not find 'Item' or 'Quantity' columns."}

            if date_col: df[date_col] = df[date_col].replace(r'^\s*$', pd.NA, regex=True).ffill()
            if doc_col: df[doc_col] = df[doc_col].replace(r'^\s*$', pd.NA, regex=True).ffill()

            success_count, errors = 0, []
            today_str = datetime.now().strftime("%Y-%m-%d")

            for index, row in df.iterrows():
                qty = _fmt_numeric(row.get(qty_col))
                if qty <= 0: continue

                item_raw = clean_text(row.get(item_col))
                if not item_raw: continue

                doc_val = _fmt_str(row.get(doc_col)) if doc_col else "TALLY_UPLOAD"
                if not doc_val: doc_val = "TALLY_UPLOAD"
                
                date_val = today_str
                if date_col and pd.notna(row.get(date_col)):
                    try:
                        if isinstance(row.get(date_col), datetime): date_val = row.get(date_col).strftime("%Y-%m-%d")
                        else: date_val = pd.to_datetime(str(row.get(date_col)).strip(), errors='coerce').strftime("%Y-%m-%d")
                    except: pass
                
                if date_val > today_str: continue

                res = self.add_material(item_raw, qty, date_val, doc_val)
                if res.get("success"): 
                    success_count += 1
                else: 
                    errors.append(f"Row {index+2} ({item_raw}): {res.get('message')}")

            msg = f"Processed {success_count} Raw Material items."
            if errors: msg += " Errors: " + " | ".join(errors)
            return {"success": True if success_count > 0 else False, "processed": success_count, "message": msg, "errors": errors}

        except Exception as e: return {"success": False, "message": f"Tally Upload Error: {str(e)}"}
        
    def add_material(self, item, qty, action_date, doc_no):
        cursor = self.conn.cursor()
        cursor.execute("SELECT article_no, make, balance FROM master WHERE item = ?", (clean_text(item),))
        row = cursor.fetchone()
        
        if not row:
            return {"success": False, "message": f"Item '{item}' not found. You need to generate the item no in the Raw Material Master first."}
        
        art, make, balance = row
        new_bal = round(balance + float(qty), 3)
        action_date = action_date or datetime.now().strftime("%Y-%m-%d")
        time_str = datetime.now().strftime("%H:%M:%S")

        cursor.execute("UPDATE master SET balance = ? WHERE item = ?", (new_bal, clean_text(item)))
        cursor.execute(
            "INSERT INTO history (date, time, entry_timestamp, item, article_no, make, qty, type, doc_no) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (action_date, time_str, f"{action_date} {time_str}", clean_text(item), art, make, float(qty), "IN", doc_no)
        )
        self.conn.commit()
        return {"success": True, "message": "Stock added successfully."}

    def use_material(self, item, qty, action_date):
        cursor = self.conn.cursor()
        cursor.execute("SELECT article_no, make, reorder_level, moq, balance FROM master WHERE item = ?", (clean_text(item),))
        row = cursor.fetchone()
        
        if not row: return {"success": False, "message": f"Item '{item}' not found. Please add it to Master first."}
        
        art, make, reorder, moq, balance = row
        qty = float(qty)
        if balance < qty:
            return {"success": False, "message": f"Insufficient stock for '{item}'. Only {balance} available."}

        new_bal = round(balance - qty, 3)
        action_date = action_date or datetime.now().strftime("%Y-%m-%d")
        time_str = datetime.now().strftime("%H:%M:%S")

        cursor.execute("UPDATE master SET balance = ? WHERE item = ?", (new_bal, clean_text(item)))
        cursor.execute(
            "INSERT INTO history (date, time, entry_timestamp, item, article_no, make, qty, type, doc_no) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (action_date, time_str, f"{action_date} {time_str}", clean_text(item), art, make, qty, "OUT", "")
        )
        self.conn.commit()
        
        threshold = reorder if reorder and reorder > 0 else (moq if moq and moq > 0 else 0)
        is_low = new_bal <= threshold if threshold > 0 else False
        
        return {"success": True, "message": "Stock deducted successfully.", "remaining": new_bal, "is_low_stock": is_low}
