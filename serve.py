"""Local demo helper: starts uvicorn for the Credit app."""
import os

import uvicorn

if __name__ == "__main__":
    port = int(os.getenv("MVT_CREDIT_PORT", "8008"))
    uvicorn.run("main:app", host="127.0.0.1", port=port, reload=False, log_level="info")
