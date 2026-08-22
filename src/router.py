# import json
# import pandas as pd
# from io import BytesIO
# from datetime import datetime
# from fastapi import APIRouter, HTTPException, UploadFile, File
# from fastapi.responses import StreamingResponse
# from typing import Optional

# from schemas import TransactionRequest, PasswordRequest, MasterSaveReq, MasterDeleteReq
# from services import InventoryManager

# router = APIRouter()
# inventory = InventoryManager()

# @router.get("/api/summary")
# def get_summary():
#     return inventory.get_summary()

# @router.get("/api/history")
# def get_history():
#     return inventory.history[:100]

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
# def get_monthly_report_json(year: Optional[int] = None, month: Optional[int] = None):
#     return inventory.get_monthly_report(year, month)

# @router.post("/api/verify-admin")
# def verify_admin(req: PasswordRequest):
#     if inventory.verify_password(req.password):
#         return {"success": True}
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
#     if not inventory.verify_password(admin_password):
#         raise HTTPException(status_code=401, detail="Incorrect Admin Password.")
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
#     if not inventory.verify_password(req.admin_password):
#         raise HTTPException(status_code=401, detail="Incorrect Admin Password.")
#     res = inventory.save_master_row(material, req.row_id, req.data)
#     if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#     return res

# @router.post("/api/master/{material}/delete")
# def delete_master_row(material: str, req: MasterDeleteReq):
#     if not inventory.verify_password(req.admin_password):
#         raise HTTPException(status_code=401, detail="Incorrect Admin Password.")
#     res = inventory.delete_master_row(material, req.row_id)
#     if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
#     return res

import json
import pandas as pd
from io import BytesIO
from datetime import datetime
from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from typing import Optional

from schemas import TransactionRequest, PasswordRequest, MasterSaveReq, MasterDeleteReq
from services import InventoryManager

router = APIRouter()
inventory = InventoryManager()

@router.get("/api/summary")
def get_summary():
    return inventory.get_summary()

@router.get("/api/history")
def get_history():
    return inventory.history[:100]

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
    if inventory.verify_password(req.password):
        return {"success": True}
    return {"success": False}

@router.post("/api/use/{material}")
def consume_material(material: str, req: TransactionRequest):
    try:
        res = inventory.use_material(material, req.quantity, req.hardness, req.width, req.thickness, req.radius, req.action_date)
        if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
        return res
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/add/{material}")
def add_material(material: str, req: TransactionRequest):
    try:
        res = inventory.add_material(material, req.quantity, req.hardness, req.width, req.thickness, req.radius, req.action_date, None, req.document_no)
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
    if not inventory.verify_password(admin_password):
        raise HTTPException(status_code=401, detail="Incorrect Admin Password.")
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
    if not inventory.verify_password(req.admin_password):
        raise HTTPException(status_code=401, detail="Incorrect Admin Password.")
    res = inventory.save_master_row(material, req.row_id, req.data)
    if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@router.post("/api/master/{material}/delete")
def delete_master_row(material: str, req: MasterDeleteReq):
    if not inventory.verify_password(req.admin_password):
        raise HTTPException(status_code=401, detail="Incorrect Admin Password.")
    res = inventory.delete_master_row(material, req.row_id)
    if not res.get("success"): raise HTTPException(status_code=400, detail=res.get("message"))
    return res