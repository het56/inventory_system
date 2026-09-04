# import json
# import pandas as pd
# from io import BytesIO
# from datetime import datetime
# from fastapi import APIRouter, HTTPException, UploadFile, File
# from fastapi.responses import StreamingResponse
# from typing import Optional
# from pydantic import BaseModel

# from schemas import TransactionRequest, PasswordRequest, MasterSaveReq, MasterDeleteReq
# from services import InventoryManager
# from fastapi import APIRouter, HTTPException, UploadFile, File, Request
# from raw_material_service import RawMaterialManager
# from datetime import datetime, timedelta


# router = APIRouter()
# inventory = InventoryManager()
# raw_inventory = RawMaterialManager()

# # --- SCHEMA FOR RAW MATERIALS ---
# class RMTransactionRequest(BaseModel):
#     quantity: float
#     item: str
#     material: str
#     make: str
#     action_date: str
#     document_no: str
# # --------------------------------

# @router.get("/api/summary")
# def get_summary():
#     return inventory.get_summary()

# @router.get("/api/history")
# def get_history():
#     return inventory.history[:10000]

# @router.get("/api/inventory/{material}")
# def get_inventory(material: str):
#     if material not in inventory.inventory: raise HTTPException(status_code=404, detail="Material not found")
#     df = inventory.inventory[material]
#     return json.loads(df.to_json(orient="records"))

# @router.get("/api/export/monthly/excel")
# def export_monthly_excel(year: Optional[int] = None, month: Optional[int] = None):
#     report_data = inventory.get_monthly_report(year, month)
#     sheets = report_data["sheets"]
    
#     output = BytesIO()
#     with pd.ExcelWriter(output, engine='openpyxl') as writer:
#         for mat, rows in sheets.items():
#             df = pd.DataFrame(rows)
#             if df.empty:
#                 df.to_excel(writer, index=False, sheet_name=mat)
#                 continue
            
#             top_header, sub_header = [], []
#             for c in df.columns:
#                 if c == "Material Name":
#                     top_header.append("Material Details"); sub_header.append("Material Name")
#                 elif c == "Total Bal":
#                     top_header.append("Summary"); sub_header.append("Total Bal")
#                 elif c.endswith("_IN"):
#                     top_header.append(c.replace("_IN", "")); sub_header.append("Inward")
#                 elif c.endswith("_OUT"):
#                     top_header.append(c.replace("_OUT", "")); sub_header.append("Outward")
#                 else:
#                     top_header.append(""); sub_header.append(c)
            
#             header_df = pd.DataFrame([top_header, sub_header], columns=df.columns)
#             final_df = pd.concat([header_df, df], ignore_index=True)
#             final_df.to_excel(writer, index=False, header=False, sheet_name=mat)
            
#     output.seek(0)
#     month_name = datetime(year, month, 1).strftime("%B_%Y") if year and month else datetime.now().strftime("%B_%Y")
#     headers = {'Content-Disposition': f'attachment; filename="Monthly_Report_{month_name}.xlsx"'}
#     return StreamingResponse(output, headers=headers, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

# @router.get("/api/export/{material}/excel")
# def export_excel(material: str):
#     if material not in inventory.inventory: raise HTTPException(status_code=404, detail="Material not found")
#     df = inventory.inventory[material]
#     export_df = df.drop(columns=['id', 'document_no'], errors='ignore')
#     output = BytesIO()
#     with pd.ExcelWriter(output, engine='openpyxl') as writer: export_df.to_excel(writer, index=False, sheet_name=material)
#     output.seek(0)
#     headers = {'Content-Disposition': f'attachment; filename="{material}_Inventory.xlsx"'}
#     return StreamingResponse(output, headers=headers, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

# @router.get("/api/report/monthly")
# def api_get_monthly_report(year: int = None, month: int = None, start_date: str = None, end_date: str = None):
#     return inventory.get_monthly_report(target_year=year, target_month=month, start_date=start_date, end_date=end_date)

# @router.post("/api/verify-admin")
# def verify_admin(req: PasswordRequest):
#     is_admin = inventory.verify_password(req.password, username="admin")
#     is_super = inventory.verify_password(req.password, username="superadmin")
#     if is_admin or is_super: return {"success": True}
#     return {"success": False}

# @router.post("/api/use/{material}")
# def consume_material(material: str, req: TransactionRequest):
#     try:
#         res = inventory.use_material(material, req.quantity, req.hardness, req.width, req.thickness, req.radius, req.action_date)
#         if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#         return res
#     except Exception as e: raise HTTPException(status_code=500, detail=str(e))

# @router.post("/api/add/{material}")
# def add_material(material: str, req: TransactionRequest):
#     try:
#         res = inventory.add_material(material, req.quantity, req.hardness, req.width, req.thickness, req.radius, req.action_date, None, req.document_no)
#         if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#         return res
#     except Exception as e: raise HTTPException(status_code=500, detail=str(e))

# @router.post("/api/upload/tally")
# async def upload_tally_sheet(file: UploadFile = File(...)):
#     try:
#         contents = await file.read()
#         result = inventory.process_tally_sheet(contents)
#         if not result.get("success"): raise HTTPException(status_code=400, detail=result.get("message"))
#         return result
#     except Exception as e: raise HTTPException(status_code=500, detail=str(e))

# @router.post("/api/upload/master")
# async def upload_master_sheet(file: UploadFile = File(...), admin_password: Optional[str] = None):
#     if not inventory.verify_password(admin_password, username="superadmin"):
#         raise HTTPException(status_code=401, detail="Access Denied: Only the Super Admin can wipe the database and perform a Master Reset.")
#     try:
#         contents = await file.read()
#         result = inventory.process_master_sheet(contents)
#         if not result.get("success"): raise HTTPException(status_code=400, detail=result.get("message"))
#         return result
#     except Exception as e: raise HTTPException(status_code=500, detail=str(e))

# @router.get("/api/master/{material}")
# def get_master_data(material: str):
#     return inventory.get_master_data(material)

# @router.post("/api/master/{material}/save")
# def save_master_row(material: str, req: MasterSaveReq):
#     if not (inventory.verify_password(req.admin_password, username="admin") or inventory.verify_password(req.admin_password, username="superadmin")):
#         raise HTTPException(status_code=401, detail="Incorrect Password.")
#     res = inventory.save_master_row(material, req.row_id, req.data)
#     if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#     return res

# @router.post("/api/master/{material}/delete")
# def delete_master_row(material: str, req: MasterDeleteReq):
#     if not (inventory.verify_password(req.admin_password, username="admin") or inventory.verify_password(req.admin_password, username="superadmin")):
#         raise HTTPException(status_code=401, detail="Incorrect Password.")
#     res = inventory.delete_master_row(material, req.row_id)
#     if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#     return res

# # --- RAW MATERIALS ROUTES ---
# @router.get("/api/rm/inventory")
# def get_rm_inventory():
#     return inventory.get_rm_inventory()

# @router.get("/api/rm/history")
# def get_rm_history():
#     return inventory.get_rm_history()

# @router.post("/api/rm/transaction/{trans_type}")
# def rm_transaction(trans_type: str, req: RMTransactionRequest):
#     if trans_type not in ["IN", "OUT"]:
#         raise HTTPException(status_code=400, detail="Invalid transaction type")
#     res = inventory.process_rm_transaction(trans_type, req.item, req.material, req.make, req.quantity, req.document_no, req.action_date)
#     if not res.get("success"):
#         raise HTTPException(status_code=400, detail=res.get("message"))
#     return res



# # ==========================================
# # RAW MATERIAL ROUTES
# # ==========================================


# @router.get("/api/raw/inventory")
# def get_raw_inventory():
#     return raw_inventory.get_inventory()

# @router.get("/api/raw/history")
# def get_raw_history():
#     return raw_inventory.get_history()

# @router.post("/api/raw/add")
# async def raw_add(req: Request):
#     data = await req.json()
#     res = raw_inventory.add_material(data['item'], data['quantity'], data['action_date'], data.get('document_no'))
#     if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#     return res

# @router.post("/api/raw/use")
# async def raw_use(req: Request):
#     data = await req.json()
#     res = raw_inventory.use_material(data['item'], data['quantity'], data['action_date'])
#     if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#     return res

# @router.post("/api/raw/upload/master")
# async def raw_upload_master(file: UploadFile = File(...), admin_password: Optional[str] = None):
#     if not inventory.verify_password(admin_password): raise HTTPException(status_code=401, detail="Incorrect Password.")
#     contents = await file.read()
#     res = raw_inventory.process_master_sheet(contents)
#     if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#     return res

# @router.post("/api/raw/upload/tally")
# async def raw_upload_tally(file: UploadFile = File(...)):
#     contents = await file.read()
#     res = raw_inventory.process_tally_sheet(contents)
#     if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#     return res


# @router.get("/api/raw/report/monthly")
# def get_raw_monthly_report(start_date: str = None, end_date: str = None):
#     return raw_inventory.get_monthly_report(start_date=start_date, end_date=end_date)


# @router.get("/api/raw/master")
# def get_raw_master():
    
#     return raw_inventory.get_master_data()

# @router.post("/api/raw/master/save")
# def save_raw_master_row(req: MasterSaveReq):
#     if not inventory.verify_password(req.admin_password): raise HTTPException(status_code=401, detail="Incorrect Password.")
#     res = raw_inventory.save_master_row(req.row_id, req.data)
#     if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#     return res

# @router.post("/api/raw/master/delete")
# def delete_raw_master_row(req: MasterDeleteReq):
#     if not inventory.verify_password(req.admin_password): raise HTTPException(status_code=401, detail="Incorrect Password.")
#     res = raw_inventory.delete_master_row(req.row_id)
#     if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#     return res


# @router.get("/api/history/daily-balances")
# def get_daily_balances(days: int = 30):
#     # 1. Get current live balances
#     core_summary = inventory.get_summary()
#     try:
#         raw_master = raw_inventory.get_inventory()
#         raw_total = sum((float(r.get("balance", 0)) for r in raw_master))
#     except Exception:
#         raw_total = 0.0

#     running_bal = {
#         "CU": core_summary.get("CU", 0.0),
#         "Aluminium": core_summary.get("Aluminium", 0.0),
#         "Brass": core_summary.get("Brass", 0.0),
#         "Raw": raw_total
#     }

#     # 2. Get history logs
#     core_hist = inventory.history 
#     raw_hist = raw_inventory.get_history()

#     today = datetime.now().date()
#     daily_records = []

#     # 3. Walk backwards in time to reconstruct the balances
#     for i in range(days):
#         target_date = (today - timedelta(days=i)).strftime("%Y-%m-%d")
        
#         # Save the balance for the current target date
#         daily_records.append({
#             "date": target_date,
#             "CU": round(running_bal["CU"], 3),
#             "Aluminium": round(running_bal["Aluminium"], 3),
#             "Brass": round(running_bal["Brass"], 3),
#             "Raw": round(running_bal["Raw"], 3)
#         })

#         # Reverse engineering: Undo the transactions of the current target date 
#         # so the next loop has the previous day's closing balance.
#         for h in [x for x in core_hist if x.get("date") == target_date]:
#             mat = h.get("material")
#             qty = float(h.get("qty", 0))
#             if mat in running_bal:
#                 if h.get("type") == "IN": running_bal[mat] -= qty
#                 elif h.get("type") == "OUT": running_bal[mat] += qty

#         for h in [x for x in raw_hist if x.get("date") == target_date]:
#             qty = float(h.get("qty", 0))
#             if h.get("type") == "IN": running_bal["Raw"] -= qty
#             elif h.get("type") == "OUT": running_bal["Raw"] += qty

#     return daily_records

import json
import pandas as pd
from io import BytesIO
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from schemas import TransactionRequest, PasswordRequest, MasterSaveReq, MasterDeleteReq
from services import InventoryManager
from raw_material_service import RawMaterialManager

router = APIRouter()
inventory = InventoryManager()
raw_inventory = RawMaterialManager()

# --- SCHEMA FOR RAW MATERIALS ---
class RMTransactionRequest(BaseModel):
    quantity: float
    item: str
    material: str
    make: str
    action_date: str
    document_no: str
# --------------------------------

@router.get("/api/summary")
def get_summary():
    return inventory.get_summary()

@router.get("/api/history")
def get_history():
    return inventory.history[:10000]

@router.get("/api/inventory/{material}")
def get_inventory(material: str):
    if material not in inventory.inventory: raise HTTPException(status_code=404, detail="Material not found")
    df = inventory.inventory[material]
    return json.loads(df.to_json(orient="records"))

@router.get("/api/export/monthly/excel")
def export_monthly_excel(year: Optional[int] = None, month: Optional[int] = None):
    report_data = inventory.get_monthly_report(year, month)
    sheets = report_data["sheets"]
    
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        for mat, rows in sheets.items():
            df = pd.DataFrame(rows)
            if df.empty:
                df.to_excel(writer, index=False, sheet_name=mat)
                continue
            
            top_header, sub_header = [], []
            for c in df.columns:
                if c == "Material Name":
                    top_header.append("Material Details"); sub_header.append("Material Name")
                elif c == "Total Bal":
                    top_header.append("Summary"); sub_header.append("Total Bal")
                elif c.endswith("_IN"):
                    top_header.append(c.replace("_IN", "")); sub_header.append("Inward")
                elif c.endswith("_OUT"):
                    top_header.append(c.replace("_OUT", "")); sub_header.append("Outward")
                else:
                    top_header.append(""); sub_header.append(c)
            
            header_df = pd.DataFrame([top_header, sub_header], columns=df.columns)
            final_df = pd.concat([header_df, df], ignore_index=True)
            final_df.to_excel(writer, index=False, header=False, sheet_name=mat)
            
    output.seek(0)
    month_name = datetime(year, month, 1).strftime("%B_%Y") if year and month else datetime.now().strftime("%B_%Y")
    headers = {'Content-Disposition': f'attachment; filename="Monthly_Report_{month_name}.xlsx"'}
    return StreamingResponse(output, headers=headers, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@router.get("/api/export/{material}/excel")
def export_excel(material: str):
    if material not in inventory.inventory: raise HTTPException(status_code=404, detail="Material not found")
    df = inventory.inventory[material]
    export_df = df.drop(columns=['id', 'document_no'], errors='ignore')
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer: export_df.to_excel(writer, index=False, sheet_name=material)
    output.seek(0)
    headers = {'Content-Disposition': f'attachment; filename="{material}_Inventory.xlsx"'}
    return StreamingResponse(output, headers=headers, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@router.get("/api/report/monthly")
def api_get_monthly_report(year: int = None, month: int = None, start_date: str = None, end_date: str = None):
    return inventory.get_monthly_report(target_year=year, target_month=month, start_date=start_date, end_date=end_date)

@router.post("/api/verify-admin")
def verify_admin(req: PasswordRequest):
    # Check superadmin, admin, or fallback generic verify
    if inventory.verify_password(req.password, username="superadmin") or \
       inventory.verify_password(req.password, username="admin") or \
       inventory.verify_password(req.password):
        return {"success": True}
    return {"success": False}

@router.post("/api/use/{material}")
def consume_material(material: str, req: TransactionRequest):
    try:
        remark = getattr(req, 'remark', None)
        res = inventory.use_material(material, req.quantity, req.hardness, req.width, req.thickness, req.radius, req.action_date, remark)
        if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
        return res
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/add/{material}")
def add_material(material: str, req: TransactionRequest):
    try:
        remark = getattr(req, 'remark', None)
        res = inventory.add_material(material, req.quantity, req.hardness, req.width, req.thickness, req.radius, req.action_date, None, req.document_no, "", None, "", False, remark)
        if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
        return res
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/upload/tally")
async def upload_tally_sheet(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        result = inventory.process_tally_sheet(contents)
        if not result.get("success"): raise HTTPException(status_code=400, detail=result.get("message"))
        return result
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/upload/master")
async def upload_master_sheet(file: UploadFile = File(...), admin_password: Optional[str] = None):
    if not (inventory.verify_password(admin_password, username="superadmin") or inventory.verify_password(admin_password)):
        raise HTTPException(status_code=401, detail="Access Denied: Only the Admin can perform a Master Reset.")
    try:
        contents = await file.read()
        result = inventory.process_master_sheet(contents)
        if not result.get("success"): raise HTTPException(status_code=400, detail=result.get("message"))
        return result
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/master/{material}")
def get_master_data(material: str):
    return inventory.get_master_data(material)

@router.post("/api/master/{material}/save")
def save_master_row(material: str, req: MasterSaveReq):
    if not (inventory.verify_password(req.admin_password, username="admin") or inventory.verify_password(req.admin_password, username="superadmin") or inventory.verify_password(req.admin_password)):
        raise HTTPException(status_code=401, detail="Incorrect Password.")
    res = inventory.save_master_row(material, req.row_id, req.data)
    if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@router.post("/api/master/{material}/delete")
def delete_master_row(material: str, req: MasterDeleteReq):
    if not (inventory.verify_password(req.admin_password, username="admin") or inventory.verify_password(req.admin_password, username="superadmin") or inventory.verify_password(req.admin_password)):
        raise HTTPException(status_code=401, detail="Incorrect Password.")
    res = inventory.delete_master_row(material, req.row_id)
    if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
    return res

# ==========================================
# RAW MATERIAL ROUTES
# ==========================================

@router.get("/api/raw/inventory")
def get_raw_inventory():
    return raw_inventory.get_inventory()

@router.get("/api/raw/history")
def get_raw_history():
    return raw_inventory.get_history()

@router.post("/api/raw/add")
async def raw_add(req: Request):
    data = await req.json()
    res = raw_inventory.add_material(data['item'], data['quantity'], data['action_date'], data.get('document_no'))
    if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@router.post("/api/raw/use")
async def raw_use(req: Request):
    data = await req.json()
    res = raw_inventory.use_material(data['item'], data['quantity'], data['action_date'])
    if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@router.post("/api/raw/upload/master")
async def raw_upload_master(file: UploadFile = File(...), admin_password: Optional[str] = None):
    if not (inventory.verify_password(admin_password) or inventory.verify_password(admin_password, username="superadmin")):
        raise HTTPException(status_code=401, detail="Incorrect Password.")
    contents = await file.read()
    res = raw_inventory.process_master_sheet(contents)
    if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@router.post("/api/raw/upload/tally")
async def raw_upload_tally(file: UploadFile = File(...)):
    contents = await file.read()
    res = raw_inventory.process_tally_sheet(contents)
    if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@router.get("/api/raw/report/monthly")
def get_raw_monthly_report(start_date: str = None, end_date: str = None):
    return raw_inventory.get_monthly_report(start_date=start_date, end_date=end_date)

@router.get("/api/raw/master")
def get_raw_master():
    return raw_inventory.get_master_data()

@router.post("/api/raw/master/save")
def save_raw_master_row(req: MasterSaveReq):
    if not (inventory.verify_password(req.admin_password) or inventory.verify_password(req.admin_password, username="superadmin")):
        raise HTTPException(status_code=401, detail="Incorrect Password.")
    res = raw_inventory.save_master_row(req.row_id, req.data)
    if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@router.post("/api/raw/master/delete")
def delete_raw_master_row(req: MasterDeleteReq):
    if not (inventory.verify_password(req.admin_password) or inventory.verify_password(req.admin_password, username="superadmin")):
        raise HTTPException(status_code=401, detail="Incorrect Password.")
    res = raw_inventory.delete_master_row(req.row_id)
    if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@router.get("/api/history/daily-balances")
@router.get("/api/history/daily-balances")
def get_daily_balances(days: int = 30):
    # 1. Get current live balances
    core_summary = inventory.get_summary()
    try:
        raw_master = raw_inventory.get_inventory()
        raw_total = sum((float(r.get("balance", 0)) for r in raw_master))
    except Exception:
        raw_total = 0.0

    running_bal = {
        "CU": core_summary.get("CU", 0.0),
        "Aluminium": core_summary.get("Aluminium", 0.0),
        "Brass": core_summary.get("Brass", 0.0),
        "Raw": raw_total
    }

    # 2. Get history logs
    core_hist = inventory.history 
    raw_hist = raw_inventory.get_history()

    today = datetime.now().date()
    daily_records = []

    # 3. Walk backwards in time to reconstruct the balances
    for i in range(days):
        target_date = (today - timedelta(days=i)).strftime("%Y-%m-%d")
        
        # Save the balance for the current target date, PREVENTING NEGATIVE NUMBERS
        daily_records.append({
            "date": target_date,
            "CU": max(0.0, round(running_bal["CU"], 3)),
            "Aluminium": max(0.0, round(running_bal["Aluminium"], 3)),
            "Brass": max(0.0, round(running_bal["Brass"], 3)),
            "Raw": max(0.0, round(running_bal["Raw"], 3))
        })

        # Reverse engineering: Undo the transactions of the current target date 
        # so the next loop has the previous day's closing balance.
        for h in [x for x in core_hist if x.get("date") == target_date]:
            mat = h.get("material")
            qty = float(h.get("qty", 0))
            if mat in running_bal:
                if h.get("type") == "IN": running_bal[mat] -= qty
                elif h.get("type") == "OUT": running_bal[mat] += qty

        for h in [x for x in raw_hist if x.get("date") == target_date]:
            qty = float(h.get("qty", 0))
            if h.get("type") == "IN": running_bal["Raw"] -= qty
            elif h.get("type") == "OUT": running_bal["Raw"] += qty

    return daily_records