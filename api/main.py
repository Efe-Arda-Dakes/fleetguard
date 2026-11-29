from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="FleetGuard API", version="0.1.0")
