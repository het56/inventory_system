# from pydantic import BaseModel
# from typing import Optional, Dict, Any

# class TransactionRequest(BaseModel):
#     quantity: float
#     hardness: Optional[str] = "REGULAR"
#     width: Optional[float] = None
#     thickness: Optional[float] = None
#     material_type: Optional[str] = None 
#     dia: Optional[float] = None 
#     action_date: Optional[str] = None  
#     admin_password: Optional[str] = None 
#     document_no: Optional[str] = None 
#     location: Optional[str] = ""
#     reorder_level: Optional[float] = None
#     lead_time: Optional[str] = ""

# class PasswordRequest(BaseModel):
#     password: str

# class MasterSaveReq(BaseModel):
#     admin_password: str
#     row_id: Optional[int] = None
#     data: Dict[str, Any]

# class MasterDeleteReq(BaseModel):
#     admin_password: str
#     row_id: int


# from pydantic import BaseModel
# from typing import Optional, Dict, Any

# class TransactionRequest(BaseModel):
#     quantity: float
#     hardness: Optional[str] = "REGULAR"
#     width: Optional[float] = None
#     thickness: Optional[float] = None
#     radius: Optional[str] = None 
#     action_date: Optional[str] = None  
#     admin_password: Optional[str] = None 
#     document_no: Optional[str] = None 
#     location: Optional[str] = ""
#     reorder_level: Optional[float] = None
#     lead_time: Optional[str] = ""

# class PasswordRequest(BaseModel):
#     password: str

# class MasterSaveReq(BaseModel):
#     admin_password: str
#     row_id: Optional[int] = None
#     data: Dict[str, Any]

# class MasterDeleteReq(BaseModel):
#     admin_password: str
#     row_id: int
    

# from pydantic import BaseModel
# from typing import Optional, Dict, Any

# class TransactionRequest(BaseModel):
#     quantity: float
#     hardness: Optional[str] = "REGULAR"
#     width: Optional[float] = None
#     thickness: Optional[float] = None
#     material_type: Optional[str] = None 
#     dia: Optional[float] = None 
#     action_date: Optional[str] = None  
#     admin_password: Optional[str] = None 
#     document_no: Optional[str] = None 
#     location: Optional[str] = ""
#     reorder_level: Optional[float] = None
#     lead_time: Optional[str] = ""

# class PasswordRequest(BaseModel):
#     password: str

# class MasterSaveReq(BaseModel):
#     admin_password: str
#     row_id: Optional[int] = None
#     data: Dict[str, Any]

# class MasterDeleteReq(BaseModel):
#     admin_password: str
#     row_id: int


from pydantic import BaseModel
from typing import Optional, Dict, Any

class TransactionRequest(BaseModel):
    quantity: float
    hardness: Optional[str] = "REGULAR"
    width: Optional[float] = None
    thickness: Optional[float] = None
    radius: Optional[str] = None 
    action_date: Optional[str] = None  
    admin_password: Optional[str] = None 
    document_no: Optional[str] = None 
    location: Optional[str] = ""
    reorder_level: Optional[float] = None
    lead_time: Optional[str] = ""
    remark: Optional[str] = ""

class PasswordRequest(BaseModel):
    password: str

class MasterSaveReq(BaseModel):
    admin_password: str
    row_id: Optional[int] = None
    data: Dict[str, Any]

class MasterDeleteReq(BaseModel):
    admin_password: str
    row_id: int
    








