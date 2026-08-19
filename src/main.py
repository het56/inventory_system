from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from router import router

app = FastAPI(title="Inventory MVP")

# Include all the routes from router.py
app.include_router(router)

# Mount the static folder so index.html can be served cleanly
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def serve_frontend():
    return FileResponse("static/index.html")