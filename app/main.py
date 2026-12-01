"""Ma Nissan Leaf — serveur web (dashboard PWA + API REST)."""
import hmac
import logging
import os
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .nissan import NissanAuthError, create_service

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("app")

EMAIL = os.getenv("NISSAN_EMAIL")
PASSWORD = os.getenv("NISSAN_PASSWORD")
REGION = os.getenv("NISSAN_REGION", "EU")
VIN = os.getenv("NISSAN_VIN")
APP_PASSWORD = os.getenv("APP_PASSWORD")
PORT = int(os.getenv("PORT", "8080"))

app = FastAPI(title="Ma Nissan Leaf", docs_url=None, redoc_url=None)
service = create_service(EMAIL, PASSWORD, REGION, VIN)
STATIC_DIR = Path(__file__).parent / "static"


class ClimateCommand(BaseModel):
    temperature: int = 21


class LoginCommand(BaseModel):
    password: str


def check_auth(authorization):
    if not APP_PASSWORD:
        return
    token = (authorization or "").removeprefix("Bearer ").strip()
    if not token or not hmac.compare_digest(token, APP_PASSWORD):
        raise HTTPException(status_code=401, detail="Mot de passe requis")


@app.on_event("startup")
def startup():
    try:
        service.connect()
    except Exception as error:
        log.error("Connexion Nissan impossible : %s", error)
        if not service.demo:
            raise


@app.get("/api/health")
def health():
    return {"status": "ok", "demo": service.demo}


@app.post("/api/login")
def login(command: LoginCommand):
    if not APP_PASSWORD:
        return {"ok": True, "required": False}
    if hmac.compare_digest(command.password, APP_PASSWORD):
        return {"ok": True, "token": APP_PASSWORD}
    raise HTTPException(status_code=401, detail="Mot de passe incorrect")


@app.get("/api/status")
def status(authorization: str = Header(default=None)):
    check_auth(authorization)
    try:
        return service.get_status()
    except Exception as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.post("/api/climate/start")
def climate_start(command: ClimateCommand, authorization: str = Header(default=None)):
    check_auth(authorization)
    if not 16 <= command.temperature <= 26:
        raise HTTPException(status_code=422, detail="Température entre 16 et 26 °C")
    try:
        service.start_climate(command.temperature)
    except NissanAuthError as error:
        raise HTTPException(status_code=401, detail="Session Nissan expirée, redémarrez le serveur") from error
    except Exception as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {"ok": True, "hvac_status": True, "target_temperature": command.temperature}


@app.post("/api/climate/stop")
def climate_stop(authorization: str = Header(default=None)):
    check_auth(authorization)
    try:
        service.stop_climate()
    except NissanAuthError as error:
        raise HTTPException(status_code=401, detail="Session Nissan expirée, redémarrez le serveur") from error
    except Exception as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {"ok": True, "hvac_status": False}


@app.post("/api/refresh")
def refresh(authorization: str = Header(default=None)):
    check_auth(authorization)
    try:
        service.refresh()
    except NissanAuthError as error:
        raise HTTPException(status_code=401, detail="Session Nissan expirée, redémarrez le serveur") from error
    except Exception as error:
        return JSONResponse(status_code=502, content={"ok": False, "detail": str(error)})
    return service.get_status()


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/", StaticFiles(directory=STATIC_DIR), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=PORT)
