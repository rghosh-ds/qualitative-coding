from fastapi import FastAPI, Depends
from fastapi.security import HTTPBearer
from app.auth import get_current_user

security = HTTPBearer()

app = FastAPI(
    title="Qualitative Coder API",
    description="Backend API for qualitative coding"
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/me", dependencies=[Depends(security)])
def me(user=Depends(get_current_user)):
    return user
