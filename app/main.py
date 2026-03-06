"""
Quant Terminal Backend - FastAPI Application.
Serves real-time market data, technical analysis, NLP sentiment,
and probability calculations to the React frontend.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import FRONTEND_URL, DEBUG
from app.routes.api import router as api_router
from app.routes.websocket import router as ws_router

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Quant Terminal API",
    description=(
        "AI Financial Terminal backend - combines Technical Analysis "
        "with NLP Sentiment for probabilistic market predictions. "
        "ZERO hallucinations: all data sourced from real APIs."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS: allow the React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        FRONTEND_URL,
        "http://localhost:5173",
        "http://localhost:3000",
        "https://bloomberg-ai-terminal.netlify.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(api_router)
app.include_router(ws_router)


@app.on_event("startup")
async def startup_event():
    logger.info("=" * 60)
    logger.info("  QUANT TERMINAL BACKEND v1.0.0")
    logger.info("  Predictive Financial Terminal Engine")
    logger.info(f"  CORS origin: {FRONTEND_URL}")
    logger.info(f"  Debug mode: {DEBUG}")
    logger.info(f"  Docs: http://localhost:8000/docs")
    logger.info("=" * 60)


if __name__ == "__main__":
    import uvicorn
    from app.config import HOST, PORT

    uvicorn.run("app.main:app", host=HOST, port=PORT, reload=DEBUG)
