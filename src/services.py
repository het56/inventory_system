# import pandas as pd
# from datetime import datetime, timedelta
# import io
# import calendar
# import sqlite3
# import json
# import hashlib
# import os

# # ============================================================
# # HELPERS
# # ============================================================
# def clean_text(value):
#     if pd.isna(value) or value == "" or value is None: return ""
#     return str(value).replace("\n", "").replace("\r", "").strip().upper()

# def find_column(df, keyword):
#     keyword = keyword.lower()
#     for column in df.columns:
#         col_str = str(column).replace("\n", "").replace("\r", "").strip().lower()
#         if keyword in col_str: return column
#     return None

# def find_header_row(raw_df):
#     for row_index in range(len(raw_df)):
#         for value in raw_df.iloc[row_index]:
#             val_str = str(value).replace("\n", "").strip().lower()
#             if pd.notna(value) and (val_str == "bal" or val_str == "balance"): 
#                 return row_index
#     raise ValueError("Balance column not found.")

# def load_sheet(file_bytes, sheet_name):
#     raw_df = pd.read_excel(io.BytesIO(file_bytes), sheet_name=sheet_name, header=None)
#     header_row = find_header_row(raw_df)
#     return pd.read_excel(io.BytesIO(file_bytes), sheet_name=sheet_name, header=header_row)

# def _fmt_str(val):
#     if pd.isna(val): return ""
#     v = str(val).strip()
#     if v.endswith(".0"): v = v[:-2]
#     if v.lower() == "nan": return ""
#     return v

# def _fmt_numeric(val):
#     if pd.isna(val) or str(val).strip() == "": return 0.0
#     v_str = str(val).strip().upper()
#     if v_str in ["NA", "N/A", "-", "NONE", "NULL"]: return 0.0
#     try: return float(val)
#     except (ValueError, TypeError): return 0.0

# # ============================================================
# # INVENTORY MANAGER (SERVICE LAYER)
# # ============================================================
# class InventoryManager:
#     def __init__(self):
#         appdata_path = os.getenv('APPDATA')
#         secure_folder = os.path.join(appdata_path, "GEF_Inventory_Data")
#         os.makedirs(secure_folder, exist_ok=True)

#         self.db_path = os.path.join(secure_folder, "gef_inventory.db")
#         self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
#         self.inventory = {}
#         self.history = [] 
#         self.uploaded_dates = set() 
#         self._init_db()

#     def _reload_memory(self, material):
#         table = "cu" if material == "CU" else material.lower()
#         df = pd.read_sql(f"SELECT * FROM {table}", self.conn)
#         for col in ['width', 'thickness', 'moq', 'reorder_level', 'balance']:
#             if col in df.columns: df[col] = pd.to_numeric(df[col], errors='coerce')
#         self.inventory[material] = df

#     def _init_db(self):
#         try: self.conn.execute("ALTER TABLE history ADD COLUMN document_no TEXT")
#         except Exception: pass 
        
#         try: self.conn.execute("ALTER TABLE cu RENAME COLUMN type TO radius")
#         except Exception: pass
#         try: self.conn.execute("ALTER TABLE aluminium RENAME COLUMN type TO radius")
#         except Exception: pass
#         try: self.conn.execute("ALTER TABLE brass RENAME COLUMN dia TO width")
#         except Exception: pass

#         for table in ["cu", "aluminium", "brass"]:
#             for col, dtype in [("hardness", "TEXT"), ("width", "REAL"), ("thickness", "REAL"), ("radius", "TEXT"), ("location", "TEXT"), ("reorder_level", "REAL"), ("lead_time", "TEXT"), ("document_no", "TEXT")]:
#                 try:
#                     self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {dtype}")
#                 except Exception: pass
#         self.conn.commit()

#         universal_columns = ["document_no", "hardness", "width", "thickness", "radius", "location", "reorder_level", "lead_time", "moq", "balance"]
        
#         try: self._reload_memory("CU")
#         except Exception: self.inventory["CU"] = pd.DataFrame(columns=universal_columns)

#         try: self._reload_memory("Aluminium")
#         except Exception: self.inventory["Aluminium"] = pd.DataFrame(columns=universal_columns)

#         try: self._reload_memory("Brass")
#         except Exception: self.inventory["Brass"] = pd.DataFrame(columns=universal_columns)

#         try:
#             hist_df = pd.read_sql("SELECT * FROM history ORDER BY rowid DESC", self.conn)
#             self.history = hist_df.to_dict('records')
#         except Exception: self.history = []

#         try:
#             dates_df = pd.read_sql("SELECT date FROM tally_dates", self.conn)
#             self.uploaded_dates = set(dates_df['date'].tolist())
#         except Exception: self.uploaded_dates = set()

#         try:
#             self.conn.execute("CREATE TABLE IF NOT EXISTS admin_users (username TEXT PRIMARY KEY, password_hash TEXT)")
#             cursor = self.conn.cursor()
#             cursor.execute("SELECT COUNT(*) FROM admin_users")
#             if cursor.fetchone()[0] == 0:
#                 default_hash = hashlib.sha256("admin123".encode()).hexdigest()
#                 cursor.execute("INSERT INTO admin_users (username, password_hash) VALUES (?, ?)", ("admin", default_hash))
#                 self.conn.commit()
#         except Exception as e: print(f"Warning setting up admin users: {e}")

#     def verify_password(self, password, username="admin"):
#         if not password: return False
#         pass_hash = hashlib.sha256(password.strip().encode()).hexdigest()
#         cursor = self.conn.cursor()
#         cursor.execute("SELECT password_hash FROM admin_users WHERE username = ?", (username,))
#         row = cursor.fetchone()
#         return bool(row and row[0] == pass_hash)

#     def get_summary(self):
#         summary = {}
#         for mat in ["CU", "Aluminium", "Brass"]:
#             if mat in self.inventory and not self.inventory[mat].empty:
#                 summary[mat] = round(float(self.inventory[mat]["balance"].sum()), 2)
#             else:
#                 summary[mat] = 0.0
#         return summary

#     def get_monthly_report(self, target_year=None, target_month=None):
#         today = datetime.now()
#         if target_year and target_month:
#             target_year, target_month = int(target_year), int(target_month)
#             first_day = datetime(target_year, target_month, 1)
#             if target_year == today.year and target_month == today.month: last_day = today
#             else: last_day = datetime(target_year, target_month, calendar.monthrange(target_year, target_month)[1])
#         else:
#             first_day = today.replace(day=1)
#             last_day = today

#         date_strs = [(first_day + timedelta(days=i)).strftime("%Y-%m-%d") for i in range((last_day - first_day).days + 1)]
#         hist_df = pd.DataFrame(self.history) if self.history else pd.DataFrame(columns=["date", "material", "desc", "qty", "type"])
#         output_sheets = {}

#         for mat in ["CU", "Aluminium", "Brass"]:
#             df = self.inventory[mat].copy()
#             result_rows = []
#             for _, row in df.iterrows():
#                 h, w, t, r = row.get('hardness'), _fmt_numeric(row.get('width')), _fmt_numeric(row.get('thickness')), row.get('radius')
#                 mat_name = f"{h} | W:{w} T:{t} Rad:{r}"
#                 bal = round(float(row['balance']) if pd.notna(row['balance']) else 0.0, 2)
#                 row_data = {'Material Name': mat_name}

#                 for d_str in date_strs:
#                     ins, outs = 0.0, 0.0
#                     if not hist_df.empty:
#                         desc = f"Hard:{h} | W:{w} T:{t} Rad:{r}"
#                         day_hist = hist_df[(hist_df['date'] == d_str) & (hist_df['material'] == mat) & (hist_df['desc'] == desc)]
#                         ins = float(day_hist[day_hist['type'] == 'IN']['qty'].sum())
#                         outs = float(day_hist[day_hist['type'] == 'OUT']['qty'].sum())

#                     row_data[f"{d_str}_IN"] = ins if ins > 0 else ""
#                     row_data[f"{d_str}_OUT"] = outs if outs > 0 else ""

#                 row_data['Total Bal'] = bal
#                 result_rows.append(row_data)
#             output_sheets[mat] = result_rows

#         return {"dates": date_strs, "sheets": output_sheets}

#     def _parse_unified_sheet(self, file_bytes, sheet_name, material_name):
#         try:
#             df = load_sheet(file_bytes, sheet_name)
#             bal_col = find_column(df, "bal")
#             w_col = find_column(df, "width") or find_column(df, "dia")
#             t_col = find_column(df, "thick")
#             rad_col = find_column(df, "radius") or find_column(df, "type")
#             hard_col = find_column(df, "hardness") or find_column(df, "remarks") or find_column(df, "category")
#             moq_col = find_column(df, "moq"); loc_col = find_column(df, "loc") or find_column(df, "position")
#             reorder_col = find_column(df, "reorder"); lead_col = find_column(df, "lead")
            
#             doc_col = find_column(df, "document") or find_column(df, "order") or find_column(df, "bill") or find_column(df, "invoice")
#             if not doc_col: return {"success": False, "message": f"Document/Bill No column is missing in the {sheet_name} Master sheet."}

#             records = []
#             hist_records = []
#             today_str = datetime.now().strftime("%Y-%m-%d")
#             time_str = datetime.now().strftime("%H:%M:%S")

#             for index, row in df.iterrows():
#                 balance = row.get(bal_col) if bal_col else None
#                 if pd.isna(balance) or str(balance).strip() == "": break
#                 balance = pd.to_numeric(balance, errors="coerce")
#                 if pd.isna(balance): continue

#                 doc_val = _fmt_str(row.get(doc_col))
#                 if not doc_val: return {"success": False, "message": f"Document No is compulsory for all items! Missing in {sheet_name} sheet (Row {index+2})."}

#                 h = clean_text(row.get(hard_col)) or "REGULAR"
#                 w = _fmt_numeric(row.get(w_col))
#                 t = _fmt_numeric(row.get(t_col))
#                 r = clean_text(row.get(rad_col))

#                 records.append({ 
#                     "document_no": doc_val, "hardness": h, "width": w, "thickness": t, "radius": r, 
#                     "location": str(row.get(loc_col)).strip() if loc_col and pd.notna(row.get(loc_col)) else "",
#                     "reorder_level": _fmt_numeric(row.get(reorder_col)),
#                     "lead_time": str(row.get(lead_col)).strip() if lead_col and pd.notna(row.get(lead_col)) else "",
#                     "moq": _fmt_numeric(row.get(moq_col)), "balance": balance 
#                 })
                
#                 if balance > 0:
#                     desc = f"Hard:{h} | W:{w} T:{t} Rad:{r}"
#                     hist_records.append({"date": today_str, "time": time_str, "material": material_name, "desc": desc, "qty": balance, "type": "IN", "document_no": doc_val})

#             self.inventory[material_name] = pd.DataFrame(records)
#             self.inventory[material_name].to_sql(material_name.lower(), self.conn, if_exists="replace", index=False)
#             self._reload_memory(material_name)
#             return {"success": True, "hist": hist_records}
#         except Exception as e:
#             return {"success": False, "message": f"Failed to map {sheet_name}: {str(e)}"}

#     def process_master_sheet(self, file_bytes):
#         try:
#             all_hists = []
#             res_cu = self._parse_unified_sheet(file_bytes, "CU", "CU")
#             if not res_cu.get("success"): return res_cu
#             all_hists.extend(res_cu.get("hist", []))

#             res_al = self._parse_unified_sheet(file_bytes, "Aluminium", "Aluminium")
#             if not res_al.get("success"): return res_al
#             all_hists.extend(res_al.get("hist", []))

#             res_br = self._parse_unified_sheet(file_bytes, "Brass", "Brass")
#             if not res_br.get("success"): return res_br
#             all_hists.extend(res_br.get("hist", []))

#             if all_hists:
#                 self.history = all_hists + self.history
#                 pd.DataFrame(all_hists).to_sql("history", self.conn, if_exists="append", index=False)

#             return {"success": True, "message": "Master sheet uploaded successfully! Initial stocks logged."}
#         except Exception as e: return {"success": False, "message": f"Failed to read master file: {str(e)}"}

#     def get_master_data(self, material):
#         try:
#             table = "cu" if material == "CU" else material.lower()
#             df = pd.read_sql(f"SELECT rowid as id, * FROM {table}", self.conn)
#             df = df.where(pd.notnull(df), None) 
#             return json.loads(df.to_json(orient="records"))
#         except Exception: return []

#     def _clean_dict(self, data):
#         cleaned = {}
#         for k, v in data.items():
#             if k in ['width', 'thickness', 'moq', 'reorder_level', 'balance']: cleaned[k] = _fmt_numeric(v)
#             elif k == 'document_no': cleaned[k] = _fmt_str(v)
#             else: cleaned[k] = clean_text(v) if k not in ['location', 'lead_time'] else str(v).strip()
#         return cleaned

#     def save_master_row(self, material, row_id, data):
#         try:
#             table = "cu" if material == "CU" else material.lower()
#             valid_cols = list(self.inventory[material].columns)

#             cleaned_data = self._clean_dict(data)
#             filtered_data = {k: v for k, v in cleaned_data.items() if k in valid_cols}

#             if 'balance' in filtered_data and filtered_data['balance'] is None:
#                 filtered_data['balance'] = 0.0

#             if filtered_data.get('balance') is not None and float(filtered_data['balance']) < 0:
#                 return {"success": False, "message": "Starting balance cannot be negative."}

#             if not row_id:
#                 mask = self._match_universal(self.inventory[material], filtered_data.get('hardness'), filtered_data.get('width'), filtered_data.get('thickness'), filtered_data.get('radius'))
#                 if mask is not None and mask.any():
#                     return {"success": False, "message": "An item with these exact dimensions already exists in the Master Database. You cannot add a duplicate."}

#             cursor = self.conn.cursor()

#             if row_id: 
#                 sets = ", ".join([f"{k} = ?" for k in filtered_data.keys()])
#                 values = list(filtered_data.values()) + [row_id]
#                 cursor.execute(f"UPDATE {table} SET {sets} WHERE rowid = ?", values)
#             else:
#                 cols = ", ".join(filtered_data.keys())
#                 placeholders = ", ".join(["?"] * len(filtered_data))
#                 values = tuple(filtered_data.values())
#                 cursor.execute(f"INSERT INTO {table} ({cols}) VALUES ({placeholders})", values)
                
#                 if filtered_data.get('balance', 0) > 0:
#                     h, w, t, r = clean_text(filtered_data.get('hardness')) or "REGULAR", _fmt_numeric(filtered_data.get('width')), _fmt_numeric(filtered_data.get('thickness')), clean_text(filtered_data.get('radius'))
#                     desc = f"Hard:{h} | W:{w} T:{t} Rad:{r}"
#                     doc_no_log = filtered_data.get('document_no') or "ADMIN_ADD"
#                     hist_rec = {"date": datetime.now().strftime("%Y-%m-%d"), "time": datetime.now().strftime("%H:%M:%S"), "material": material, "desc": desc, "qty": filtered_data['balance'], "type": "IN", "document_no": doc_no_log}
#                     self.history.insert(0, hist_rec)
#                     pd.DataFrame([hist_rec]).to_sql("history", self.conn, if_exists="append", index=False)

#             self.conn.commit()
#             self._reload_memory(material)
#             return {"success": True, "message": "Master database updated successfully."}
#         except Exception as e: return {"success": False, "message": str(e)}

#     def delete_master_row(self, material, row_id):
#         try:
#             table = "cu" if material == "CU" else material.lower()
#             cursor = self.conn.cursor()
#             cursor.execute(f"DELETE FROM {table} WHERE rowid = ?", (row_id,))
#             self.conn.commit()
#             self._reload_memory(material)
#             return {"success": True, "message": "Row deleted successfully."}
#         except Exception as e: return {"success": False, "message": str(e)}

#     def _match_universal(self, df, hardness, w, t, radius):
#         hardness = clean_text(hardness) or "REGULAR"
#         radius = clean_text(radius)
#         w_val = _fmt_numeric(w)
#         t_val = _fmt_numeric(t)
        
#         m_h = df["hardness"].fillna("").str.upper() == hardness
#         m_r = df["radius"].fillna("").str.upper() == radius
#         m_w = df["width"].fillna(0.0) == w_val
#         m_t = df["thickness"].fillna(0.0) == t_val
#         return m_h & m_w & m_t & m_r

#     def use_material(self, material, quantity, hardness="REGULAR", width=None, thickness=None, radius=None, action_date=None):
#         df = self.inventory[material]
#         mask = self._match_universal(df, hardness, width, thickness, radius)
        
#         desc = f"Hard:{clean_text(hardness) or 'REGULAR'} | W:{_fmt_numeric(width)} T:{_fmt_numeric(thickness)} Rad:{clean_text(radius)}"
#         return self._consume(df, df.index[mask], quantity, {"material": material, "desc": desc}, action_date)

#     def _consume(self, df, matching_rows, quantity, details, action_date):
#         quantity = float(quantity)
#         log_date = action_date if action_date else datetime.now().strftime("%Y-%m-%d")
#         if log_date > datetime.now().strftime("%Y-%m-%d"): return {"success": False, "message": f"Cannot deduct stock for a future date ({log_date})."}

#         if len(matching_rows) == 0: return {"success": False, "message": "Item not found in Master Database.", **details}
#         available = float(df.loc[matching_rows, "balance"].sum())
#         if available < quantity: return {"success": False, "message": f"Not sufficient quantity. Only {available} available.", **details}

#         rem = quantity
#         for index in matching_rows:
#             cb = float(df.loc[index, "balance"])
#             if rem <= 0: break
#             if cb <= rem: rem -= cb; df.loc[index, "balance"] = 0
#             else: df.loc[index, "balance"] = cb - rem; rem = 0

#         # LOW STOCK POPUP MATH
#         remaining_bal = float(df.loc[matching_rows, "balance"].sum())
#         reorder_val = df.loc[matching_rows[0], "reorder_level"]
#         if pd.isna(reorder_val):
#             reorder_val = df.loc[matching_rows[0], "moq"]
#         reorder_val = float(reorder_val) if pd.notna(reorder_val) else 50.0
#         is_low_stock = bool(remaining_bal <= reorder_val)

#         self.inventory[details["material"]].to_sql(details["material"].lower(), self.conn, if_exists="replace", index=False)
#         hist_rec = {"date": log_date, "time": datetime.now().strftime("%H:%M:%S"), "material": details["material"], "desc": details["desc"], "qty": quantity, "type": "OUT", "document_no": ""}
#         self.history.insert(0, hist_rec)
#         pd.DataFrame([hist_rec]).to_sql("history", self.conn, if_exists="append", index=False)
        
#         return {"success": True, "message": "Material deducted successfully.", "is_low_stock": is_low_stock, "remaining": remaining_bal}

#     def add_material(self, material, quantity, hardness="REGULAR", width=None, thickness=None, radius=None, action_date=None, moq=None, document_no=None, location="", reorder_level=None, lead_time="", allow_new=False):
#         df = self.inventory[material]
#         mask = self._match_universal(df, hardness, width, thickness, radius)
#         h = clean_text(hardness) or "REGULAR"
#         r = clean_text(radius)
#         w = _fmt_numeric(width)
#         t = _fmt_numeric(thickness)
        
#         new_row = {"document_no": document_no, "hardness": h, "width": w, "thickness": t, "radius": r, "location": location, "reorder_level": reorder_level, "lead_time": lead_time, "moq": moq if moq is not None else "", "balance": 0.0}
#         desc = f"Hard:{h} | W:{w} T:{t} Rad:{r}"
#         return self._add_stock(material, mask, new_row, quantity, {"material": material, "desc": desc, "document_no": document_no}, action_date, allow_new)

#     def _add_stock(self, df_key, mask, new_row_dict, quantity, details, action_date, allow_new=False):
#         quantity = float(quantity)
#         log_date = action_date if action_date else datetime.now().strftime("%Y-%m-%d")
#         if log_date > datetime.now().strftime("%Y-%m-%d"): return {"success": False, "message": f"Cannot add stock for a future date ({log_date})."}

#         df = self.inventory[df_key]
#         matching_rows = df.index[mask]

#         if len(matching_rows) == 0:
#             if not allow_new: return {"success": False, "message": "Item not found in Master Database."}
#             else:
#                 new_row_dict["balance"] = quantity
#                 new_df = pd.DataFrame([new_row_dict])
#                 if not df.empty: self.inventory[df_key] = pd.concat([df, new_df], ignore_index=True)
#                 else: self.inventory[df_key] = new_df
#         else:
#             self.inventory[df_key].loc[matching_rows[0], "balance"] += quantity

#         self.inventory[df_key].to_sql(df_key.lower(), self.conn, if_exists="replace", index=False)
#         hist_rec = {"date": log_date, "time": datetime.now().strftime("%H:%M:%S"), "material": details["material"], "desc": details["desc"], "qty": quantity, "type": "IN", "document_no": details.get("document_no") or ""}
#         self.history.insert(0, hist_rec)
#         pd.DataFrame([hist_rec]).to_sql("history", self.conn, if_exists="append", index=False)
#         return {"success": True, "message": "Material added successfully.", "is_low_stock": False}

#     def process_tally_sheet(self, file_bytes):
#         try:
#             raw_df = pd.read_excel(io.BytesIO(file_bytes))
            
#             qty_col = find_column(raw_df, "inward") or find_column(raw_df, "qty")
#             date_col = find_column(raw_df, "date")
#             mat_col = find_column(raw_df, "material")
#             hard_col = find_column(raw_df, "hard") or find_column(raw_df, "remarks")
#             w_col = find_column(raw_df, "width") or find_column(raw_df, "dia")
#             t_col = find_column(raw_df, "thick")
#             rad_col = find_column(raw_df, "radius") or find_column(raw_df, "type")
#             moq_col = find_column(raw_df, "moq")
#             doc_col = find_column(raw_df, "document") or find_column(raw_df, "order") or find_column(raw_df, "bill") or find_column(raw_df, "invoice") or find_column(raw_df, "ref")
            
#             loc_col = find_column(raw_df, "loc") or find_column(raw_df, "position")
#             reorder_col = find_column(raw_df, "reorder")
#             lead_col = find_column(raw_df, "lead")

#             if not qty_col or not date_col or not mat_col or not doc_col:
#                 return {"success": False, "message": "Could not find required columns (Date, Material, Inward Qty, Document/Order No) in Excel."}

#             today_str = datetime.now().strftime("%Y-%m-%d")
#             processed_count, errors = 0, []

#             successfully_processed_dates = set()
#             skipped_future_dates, skipped_unique_dates, skipped_duplicate_dates = set(), set(), set()

#             locked_history_dates = {item["date"] for item in self.history if item.get("date")}
#             history_signatures = {
#                 (item.get("date"), item.get("material"), item.get("desc"), item.get("qty"))
#                 for item in self.history if item.get("type") == "IN"
#             }

#             for index, row in raw_df.iterrows():
#                 try:
#                     # GHOST ROW ELIMINATOR
#                     date_raw = row.get(date_col)
#                     mat_raw = row.get(mat_col)
#                     qty_raw = row.get(qty_col)

#                     is_date_empty = pd.isna(date_raw) or str(date_raw).strip() == ""
#                     is_mat_empty = pd.isna(mat_raw) or str(mat_raw).strip() == ""
#                     is_qty_empty = pd.isna(qty_raw) or str(qty_raw).strip() == ""

#                     if is_date_empty and is_mat_empty and is_qty_empty:
#                         continue 

#                     if is_date_empty:
#                         errors.append(f"Row {index+2}: Date is compulsory.")
#                         continue
                        
#                     action_date = today_str 
#                     if isinstance(date_raw, datetime): action_date = date_raw.strftime("%Y-%m-%d")
#                     else: 
#                         parsed_date = pd.to_datetime(str(date_raw).strip(), dayfirst=True, errors='coerce')
#                         if pd.isna(parsed_date):
#                             errors.append(f"Row {index+2}: Invalid Date '{date_raw}'. Skipped.")
#                             continue
#                         action_date = parsed_date.strftime("%Y-%m-%d")

#                     if action_date > today_str: 
#                         skipped_future_dates.add(action_date); continue 

#                     mat_raw_str = clean_text(mat_raw)
#                     if not mat_raw_str:
#                         errors.append(f"Row {index+2}: Material is compulsory.")
#                         continue
                        
#                     if mat_raw_str in ["ALUMINIUM", "AL"]: mat_clean = "Aluminium"
#                     elif mat_raw_str == "BRASS": mat_clean = "Brass"
#                     elif mat_raw_str in ["CU", "COPPER"]: mat_clean = "CU"
#                     else:
#                         errors.append(f"Row {index+2}: Invalid Material '{mat_raw_str}'.")
#                         continue

#                     if is_qty_empty: continue
#                     qty = _fmt_numeric(qty_raw)
#                     if qty is None or qty <= 0: continue

#                     doc_raw = row.get(doc_col) if doc_col else ""
#                     if pd.isna(doc_raw) or str(doc_raw).strip() == "":
#                         errors.append(f"Row {index+2}: Document No is compulsory.")
#                         continue
#                     doc_val = _fmt_str(doc_raw)

#                     w_raw = row.get(w_col) if w_col else ""
#                     t_raw = row.get(t_col) if t_col else ""

#                     if pd.isna(w_raw) or str(w_raw).strip() == "":
#                         errors.append(f"Row {index+2}: Width is compulsory (Enter 0 or NA if none).")
#                         continue
#                     if pd.isna(t_raw) or str(t_raw).strip() == "":
#                         errors.append(f"Row {index+2}: Thickness is compulsory (Enter 0 or NA if none).")
#                         continue

#                     width = _fmt_numeric(w_raw)
#                     thick = _fmt_numeric(t_raw)

#                     hardness_val = clean_text(row.get(hard_col)) or "REGULAR"
#                     rad_val = clean_text(row.get(rad_col))
                    
#                     moq_val = _fmt_numeric(row.get(moq_col)) if moq_col else None
#                     loc_val = str(row.get(loc_col)).strip() if loc_col and pd.notna(row.get(loc_col)) else ""
#                     reorder_val = _fmt_numeric(row.get(reorder_col)) if reorder_col else None
#                     lead_val = str(row.get(lead_col)).strip() if lead_col and pd.notna(row.get(lead_col)) else ""

#                     desc = f"Hard:{hardness_val} | W:{width} T:{thick} Rad:{rad_val}"

#                     if action_date in locked_history_dates: 
#                         signature = (action_date, mat_clean, desc, qty)
#                         if signature in history_signatures: 
#                             skipped_duplicate_dates.add(action_date); continue 
#                         else: 
#                             skipped_unique_dates.add(action_date); continue 

#                     result = self.add_material(mat_clean, qty, hardness_val, width, thick, rad_val, action_date, moq_val, doc_val, loc_val, reorder_val, lead_val, allow_new=True)

#                     if not result.get("success", True): errors.append(f"Row {index+2}: {result.get('message', 'Failed to process')}")
#                     else:
#                         processed_count += 1
#                         successfully_processed_dates.add(action_date)
#                 except Exception as e: errors.append(f"Row {index+2}: Failed to process - {str(e)}")

#             if processed_count > 0: 
#                 self.uploaded_dates.update(successfully_processed_dates)
#                 pd.DataFrame({"date": list(successfully_processed_dates)}).to_sql("tally_dates", self.conn, if_exists="append", index=False)

#             if skipped_future_dates:
#                 future_list = sorted(list(skipped_future_dates))
#                 errors.append(f"Skipped rows with future date(s): {', '.join(future_list[:3])}")
#             if skipped_unique_dates:
#                 unique_list = sorted(list(skipped_unique_dates))
#                 errors.append(f"Orders for date(s) {', '.join(unique_list[:3])} clashing with a previous upload. Add manually.")
#             if skipped_duplicate_dates:
#                 errors.append(f"Duplicate entries detected.")

#             return {"success": True, "processed": processed_count, "errors": errors}
#         except Exception as e: return {"success": False, "message": f"Failed to read file: {str(e)}"}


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

def _fmt_str(val):
    if pd.isna(val): return ""
    v = str(val).strip()
    if v.endswith(".0"): v = v[:-2]
    if v.lower() == "nan": return ""
    return v

def _fmt_numeric(val):
    if pd.isna(val) or str(val).strip() == "": return 0.0
    v_str = str(val).strip().upper()
    if v_str in ["NA", "N/A", "-", "NONE", "NULL"]: return 0.0
    try: return float(val)
    except (ValueError, TypeError): return 0.0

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
        for col in ['width', 'thickness', 'moq', 'reorder_level', 'balance']:
            if col in df.columns: df[col] = pd.to_numeric(df[col], errors='coerce')
        self.inventory[material] = df

    def _init_db(self):
        try: self.conn.execute("ALTER TABLE history ADD COLUMN document_no TEXT")
        except Exception: pass 
        
        try: self.conn.execute("ALTER TABLE cu RENAME COLUMN type TO radius")
        except Exception: pass
        try: self.conn.execute("ALTER TABLE aluminium RENAME COLUMN type TO radius")
        except Exception: pass
        try: self.conn.execute("ALTER TABLE brass RENAME COLUMN dia TO width")
        except Exception: pass

        for table in ["cu", "aluminium", "brass"]:
            for col, dtype in [("hardness", "TEXT"), ("width", "REAL"), ("thickness", "REAL"), ("radius", "TEXT"), ("location", "TEXT"), ("reorder_level", "REAL"), ("lead_time", "TEXT"), ("document_no", "TEXT")]:
                try:
                    self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {dtype}")
                except Exception: pass
        self.conn.commit()

        universal_columns = ["document_no", "hardness", "width", "thickness", "radius", "location", "reorder_level", "lead_time", "moq", "balance"]
        
        try: self._reload_memory("CU")
        except Exception: self.inventory["CU"] = pd.DataFrame(columns=universal_columns)

        try: self._reload_memory("Aluminium")
        except Exception: self.inventory["Aluminium"] = pd.DataFrame(columns=universal_columns)

        try: self._reload_memory("Brass")
        except Exception: self.inventory["Brass"] = pd.DataFrame(columns=universal_columns)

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
                h, w, t, r = row.get('hardness'), _fmt_numeric(row.get('width')), _fmt_numeric(row.get('thickness')), row.get('radius')
                mat_name = f"{h} | W:{w} T:{t} Rad:{r}"
                bal = round(float(row['balance']) if pd.notna(row['balance']) else 0.0, 2)
                row_data = {'Material Name': mat_name}

                for d_str in date_strs:
                    ins, outs = 0.0, 0.0
                    if not hist_df.empty:
                        desc = f"Hard:{h} | W:{w} T:{t} Rad:{r}"
                        day_hist = hist_df[(hist_df['date'] == d_str) & (hist_df['material'] == mat) & (hist_df['desc'] == desc)]
                        ins = float(day_hist[day_hist['type'] == 'IN']['qty'].sum())
                        outs = float(day_hist[day_hist['type'] == 'OUT']['qty'].sum())

                    row_data[f"{d_str}_IN"] = ins if ins > 0 else ""
                    row_data[f"{d_str}_OUT"] = outs if outs > 0 else ""

                row_data['Total Bal'] = bal
                result_rows.append(row_data)
            output_sheets[mat] = result_rows

        return {"dates": date_strs, "sheets": output_sheets}

    def _parse_unified_sheet(self, file_bytes, sheet_name, material_name):
        try:
            df = load_sheet(file_bytes, sheet_name)
            bal_col = find_column(df, "bal")
            w_col = find_column(df, "width") or find_column(df, "dia")
            t_col = find_column(df, "thick")
            rad_col = find_column(df, "radius") or find_column(df, "type")
            hard_col = find_column(df, "hardness") or find_column(df, "remarks") or find_column(df, "category")
            moq_col = find_column(df, "moq"); loc_col = find_column(df, "loc") or find_column(df, "position")
            reorder_col = find_column(df, "reorder"); lead_col = find_column(df, "lead")
            
            doc_col = find_column(df, "document") or find_column(df, "order") or find_column(df, "bill") or find_column(df, "invoice")
            if not doc_col: return {"success": False, "message": f"Document/Bill No column is missing in the {sheet_name} Master sheet."}

            records = []
            hist_records = []
            today_str = datetime.now().strftime("%Y-%m-%d")
            time_str = datetime.now().strftime("%H:%M:%S")

            for index, row in df.iterrows():
                balance = row.get(bal_col) if bal_col else None
                if pd.isna(balance) or str(balance).strip() == "": break
                balance = pd.to_numeric(balance, errors="coerce")
                if pd.isna(balance): continue

                doc_val = _fmt_str(row.get(doc_col))
                if not doc_val: return {"success": False, "message": f"Document No is compulsory for all items! Missing in {sheet_name} sheet (Row {index+2})."}

                h = clean_text(row.get(hard_col)) or "REGULAR"
                w = _fmt_numeric(row.get(w_col))
                t = _fmt_numeric(row.get(t_col))
                r = clean_text(row.get(rad_col))

                records.append({ 
                    "document_no": doc_val, "hardness": h, "width": w, "thickness": t, "radius": r, 
                    "location": str(row.get(loc_col)).strip() if loc_col and pd.notna(row.get(loc_col)) else "",
                    "reorder_level": _fmt_numeric(row.get(reorder_col)),
                    "lead_time": str(row.get(lead_col)).strip() if lead_col and pd.notna(row.get(lead_col)) else "",
                    "moq": _fmt_numeric(row.get(moq_col)), "balance": balance 
                })
                
                if balance > 0:
                    desc = f"Hard:{h} | W:{w} T:{t} Rad:{r}"
                    hist_records.append({"date": today_str, "time": time_str, "material": material_name, "desc": desc, "qty": balance, "type": "IN", "document_no": doc_val})

            self.inventory[material_name] = pd.DataFrame(records)
            self.inventory[material_name].to_sql(material_name.lower(), self.conn, if_exists="replace", index=False)
            self._reload_memory(material_name)
            return {"success": True, "hist": hist_records}
        except Exception as e:
            return {"success": False, "message": f"Failed to map {sheet_name}: {str(e)}"}

    def process_master_sheet(self, file_bytes):
        try:
            all_hists = []
            res_cu = self._parse_unified_sheet(file_bytes, "CU", "CU")
            if not res_cu.get("success"): return res_cu
            all_hists.extend(res_cu.get("hist", []))

            res_al = self._parse_unified_sheet(file_bytes, "Aluminium", "Aluminium")
            if not res_al.get("success"): return res_al
            all_hists.extend(res_al.get("hist", []))

            res_br = self._parse_unified_sheet(file_bytes, "Brass", "Brass")
            if not res_br.get("success"): return res_br
            all_hists.extend(res_br.get("hist", []))

            if all_hists:
                self.history = all_hists + self.history
                pd.DataFrame(all_hists).to_sql("history", self.conn, if_exists="append", index=False)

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
            if k in ['width', 'thickness', 'moq', 'reorder_level', 'balance']: cleaned[k] = _fmt_numeric(v)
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
                mask = self._match_universal(self.inventory[material], filtered_data.get('hardness'), filtered_data.get('width'), filtered_data.get('thickness'), filtered_data.get('radius'))
                if mask is not None and mask.any():
                    return {"success": False, "message": "An item with these exact dimensions already exists in the Master Database. You cannot add a duplicate."}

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
                    h, w, t, r = clean_text(filtered_data.get('hardness')) or "REGULAR", _fmt_numeric(filtered_data.get('width')), _fmt_numeric(filtered_data.get('thickness')), clean_text(filtered_data.get('radius'))
                    desc = f"Hard:{h} | W:{w} T:{t} Rad:{r}"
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

    def _match_universal(self, df, hardness, w, t, radius):
        hardness = clean_text(hardness) or "REGULAR"
        radius = clean_text(radius)
        w_val = _fmt_numeric(w)
        t_val = _fmt_numeric(t)
        
        m_h = df["hardness"].fillna("").str.upper() == hardness
        m_r = df["radius"].fillna("").str.upper() == radius
        m_w = df["width"].fillna(0.0) == w_val
        m_t = df["thickness"].fillna(0.0) == t_val
        return m_h & m_w & m_t & m_r

    def use_material(self, material, quantity, hardness="REGULAR", width=None, thickness=None, radius=None, action_date=None):
        df = self.inventory[material]
        mask = self._match_universal(df, hardness, width, thickness, radius)
        
        desc = f"Hard:{clean_text(hardness) or 'REGULAR'} | W:{_fmt_numeric(width)} T:{_fmt_numeric(thickness)} Rad:{clean_text(radius)}"
        return self._consume(df, df.index[mask], quantity, {"material": material, "desc": desc}, action_date)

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

        # LOW STOCK ALERT MATH RE-ADDED HERE
        remaining_bal = float(df.loc[matching_rows, "balance"].sum())
        
        r_val = df.loc[matching_rows[0], "reorder_level"]
        m_val = df.loc[matching_rows[0], "moq"]
        
        reorder_val = _fmt_numeric(r_val)
        if reorder_val is None or reorder_val == 0.0:
            reorder_val = _fmt_numeric(m_val)
            
        reorder_val = reorder_val if reorder_val and reorder_val > 0 else 50.0
        
        is_low_stock = bool(remaining_bal <= reorder_val)

        self.inventory[details["material"]].to_sql(details["material"].lower(), self.conn, if_exists="replace", index=False)
        hist_rec = {"date": log_date, "time": datetime.now().strftime("%H:%M:%S"), "material": details["material"], "desc": details["desc"], "qty": quantity, "type": "OUT", "document_no": ""}
        self.history.insert(0, hist_rec)
        pd.DataFrame([hist_rec]).to_sql("history", self.conn, if_exists="append", index=False)
        
        # RETURN THE ALERT VARIABLES TO THE FRONTEND
        return {"success": True, "message": "Material deducted successfully.", "is_low_stock": is_low_stock, "remaining": remaining_bal}

    def add_material(self, material, quantity, hardness="REGULAR", width=None, thickness=None, radius=None, action_date=None, moq=None, document_no=None, location="", reorder_level=None, lead_time="", allow_new=False):
        df = self.inventory[material]
        mask = self._match_universal(df, hardness, width, thickness, radius)
        h = clean_text(hardness) or "REGULAR"
        r = clean_text(radius)
        w = _fmt_numeric(width)
        t = _fmt_numeric(thickness)
        
        new_row = {"document_no": document_no, "hardness": h, "width": w, "thickness": t, "radius": r, "location": location, "reorder_level": reorder_level, "lead_time": lead_time, "moq": moq if moq is not None else "", "balance": 0.0}
        desc = f"Hard:{h} | W:{w} T:{t} Rad:{r}"
        return self._add_stock(material, mask, new_row, quantity, {"material": material, "desc": desc, "document_no": document_no}, action_date, allow_new)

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
            hard_col = find_column(raw_df, "hard") or find_column(raw_df, "remarks")
            w_col = find_column(raw_df, "width") or find_column(raw_df, "dia")
            t_col = find_column(raw_df, "thick")
            rad_col = find_column(raw_df, "radius") or find_column(raw_df, "type")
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
                    date_raw = row.get(date_col)
                    mat_raw = row.get(mat_col)
                    qty_raw = row.get(qty_col)

                    is_date_empty = pd.isna(date_raw) or str(date_raw).strip() == ""
                    is_mat_empty = pd.isna(mat_raw) or str(mat_raw).strip() == ""
                    is_qty_empty = pd.isna(qty_raw) or str(qty_raw).strip() == ""

                    if is_date_empty and is_mat_empty and is_qty_empty:
                        continue 

                    if is_date_empty:
                        errors.append(f"Row {index+2}: Date is compulsory.")
                        continue
                        
                    action_date = today_str 
                    if isinstance(date_raw, datetime): action_date = date_raw.strftime("%Y-%m-%d")
                    else: 
                        parsed_date = pd.to_datetime(str(date_raw).strip(), dayfirst=True, errors='coerce')
                        if pd.isna(parsed_date):
                            errors.append(f"Row {index+2}: Invalid Date '{date_raw}'. Skipped.")
                            continue
                        action_date = parsed_date.strftime("%Y-%m-%d")

                    if action_date > today_str: 
                        skipped_future_dates.add(action_date); continue 

                    mat_raw_str = clean_text(mat_raw)
                    if not mat_raw_str:
                        errors.append(f"Row {index+2}: Material is compulsory.")
                        continue
                        
                    if mat_raw_str in ["ALUMINIUM", "AL"]: mat_clean = "Aluminium"
                    elif mat_raw_str == "BRASS": mat_clean = "Brass"
                    elif mat_raw_str in ["CU", "COPPER"]: mat_clean = "CU"
                    else:
                        errors.append(f"Row {index+2}: Invalid Material '{mat_raw_str}'.")
                        continue

                    if is_qty_empty: continue
                    qty = _fmt_numeric(qty_raw)
                    if qty is None or qty <= 0: continue

                    doc_raw = row.get(doc_col) if doc_col else ""
                    if pd.isna(doc_raw) or str(doc_raw).strip() == "":
                        errors.append(f"Row {index+2}: Document No is compulsory.")
                        continue
                    doc_val = _fmt_str(doc_raw)

                    w_raw = row.get(w_col) if w_col else ""
                    t_raw = row.get(t_col) if t_col else ""

                    if pd.isna(w_raw) or str(w_raw).strip() == "":
                        errors.append(f"Row {index+2}: Width is compulsory (Enter 0 or NA if none).")
                        continue
                    if pd.isna(t_raw) or str(t_raw).strip() == "":
                        errors.append(f"Row {index+2}: Thickness is compulsory (Enter 0 or NA if none).")
                        continue

                    width = _fmt_numeric(w_raw)
                    thick = _fmt_numeric(t_raw)
                    
                    hardness_val = clean_text(row.get(hard_col)) or "REGULAR"
                    rad_val = clean_text(row.get(rad_col))
                    
                    moq_val = _fmt_numeric(row.get(moq_col)) if moq_col else None
                    loc_val = str(row.get(loc_col)).strip() if loc_col and pd.notna(row.get(loc_col)) else ""
                    reorder_val = _fmt_numeric(row.get(reorder_col)) if reorder_col else None
                    lead_val = str(row.get(lead_col)).strip() if lead_col and pd.notna(row.get(lead_col)) else ""

                    desc = f"Hard:{hardness_val} | W:{width} T:{thick} Rad:{rad_val}"

                    if action_date in locked_history_dates: 
                        signature = (action_date, mat_clean, desc, qty)
                        if signature in history_signatures: 
                            skipped_duplicate_dates.add(action_date); continue 
                        else: 
                            skipped_unique_dates.add(action_date); continue 

                    result = self.add_material(mat_clean, qty, hardness_val, width, thick, rad_val, action_date, moq_val, doc_val, loc_val, reorder_val, lead_val, allow_new=True)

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