"""
DocumentIQ — FastAPI Application Entry Point.
Serves the REST API for PDF invoice processing and data analytics.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes import router

app = FastAPI(
    title="DocumentIQ API",
    description="Document Data Extraction & Analytics Platform",
    version="1.0.0"
)

# CORS configuration — allow the React dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
async def root():
    return {
        "message": "DocumentIQ API is running.",
        "docs": "/docs",
        "version": "1.0.0"
    }
