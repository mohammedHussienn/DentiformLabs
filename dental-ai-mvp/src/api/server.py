"""
FastAPI server for dental AI pipeline REST API.

Exposes endpoints for processing dental restoration designs.
"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from pathlib import Path
from typing import Optional, Dict, Any
import uvicorn

from ..pipeline.pipeline import DentalAIPipeline
from ..utils.logging_config import setup_logging


# Request/Response models
class DesignRequest(BaseModel):
    """Request model for design endpoint."""
    input_stl: str = Field(..., description="Path to input STL file")
    output_stl: Optional[str] = Field(None, description="Path to output STL file (optional)")
    config_path: Optional[str] = Field(None, description="Path to config file (optional)")


class DesignResponse(BaseModel):
    """Response model for design endpoint."""
    status: str = Field(..., description="Status: 'success' or 'error'")
    output_stl: Optional[str] = Field(None, description="Path to output STL file")
    rule_report: Optional[Dict[str, Any]] = Field(None, description="Final validation report")
    error: Optional[str] = Field(None, description="Error message if status is 'error'")
    intermediate_files: Optional[list] = Field(None, description="List of intermediate file paths")


# Initialize FastAPI app
app = FastAPI(
    title="Dental AI Pipeline API",
    description="REST API for dental restoration design pipeline",
    version="0.1.0"
)

# Global pipeline instance (initialized on startup)
pipeline: Optional[DentalAIPipeline] = None


@app.on_event("startup")
async def startup_event():
    """Initialize pipeline on server startup."""
    global pipeline
    try:
        # Load default config or allow override via environment
        config_path = Path(__file__).parent.parent.parent / "configs" / "config.yaml"
        pipeline = DentalAIPipeline(config_path=config_path)
        print("Pipeline initialized successfully")
    except Exception as e:
        print(f"Warning: Failed to initialize pipeline: {e}")
        print("Pipeline will be initialized per-request")


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Dental AI Pipeline API",
        "version": "0.1.0",
        "endpoints": {
            "POST /design": "Process dental restoration design",
            "GET /health": "Health check endpoint"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "pipeline_initialized": pipeline is not None
    }


@app.post("/design", response_model=DesignResponse)
async def design_restoration(request: DesignRequest) -> DesignResponse:
    """
    Process dental restoration design from input STL.
    
    Args:
        request: DesignRequest with input_stl path and optional parameters
        
    Returns:
        DesignResponse with status, output path, and validation report
    """
    try:
        # Validate input file exists
        input_path = Path(request.input_stl)
        if not input_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Input STL file not found: {request.input_stl}"
            )
        
        # Initialize pipeline if not already initialized
        if pipeline is None:
            config_path = None
            if request.config_path:
                config_path = Path(request.config_path)
            current_pipeline = DentalAIPipeline(config_path=config_path)
        else:
            current_pipeline = pipeline
        
        # Run pipeline
        result = current_pipeline.run(
            input_stl=input_path,
            output_stl=request.output_stl
        )
        
        # Convert result to response
        if result["status"] == "success":
            return DesignResponse(
                status="success",
                output_stl=result["output_stl"],
                rule_report=result["rule_report"],
                intermediate_files=result.get("intermediate_files", [])
            )
        else:
            return DesignResponse(
                status="error",
                error=result.get("error", "Unknown error"),
                intermediate_files=result.get("intermediate_files", [])
            )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Pipeline error: {str(e)}"
        )


def run_server(host: str = "0.0.0.0", port: int = 8000, config_path: Optional[str] = None):
    """
    Run the FastAPI server.
    
    Args:
        host: Host to bind to
        port: Port to listen on
        config_path: Path to config file (optional)
    """
    # Setup logging
    if config_path:
        import yaml
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
            setup_logging(config.get("logging", {}))
    
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    # Run server with default settings
    # Can be overridden via command line or environment variables
    import os
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", 8000))
    
    run_server(host=host, port=port)

