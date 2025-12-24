from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

import firebase_admin
from firebase_admin import auth as firebase_auth
from firebase_admin import credentials

cred = credentials.ApplicationDefault()

try:
    firebase_admin.initialize_app(
        cred,
        {
            "projectId": "qualitative-coder",
        },
    )
except ValueError:
    pass

security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    token = credentials.credentials

    try:
        decoded = firebase_auth.verify_id_token(token)
    except Exception as e:
        raise HTTPException(
            status_code=401,
            detail=f"Firebase token verification failed: {e}",
        )

    return {
        "user_id": decoded["uid"],
        "email": decoded.get("email"),
        "name": decoded.get("name"),
    }
