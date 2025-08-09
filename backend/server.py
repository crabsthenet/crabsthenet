from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import asyncio
import aiohttp
import time
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime, timedelta

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Global monitoring task
monitoring_task = None

# Define Models
class Website(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    url: str
    check_interval: int = 60  # seconds
    created_at: datetime = Field(default_factory=datetime.utcnow)
    is_active: bool = True

class WebsiteCreate(BaseModel):
    name: str
    url: str
    check_interval: int = 60

class WebsiteUpdate(BaseModel):
    name: Optional[str] = None
    url: Optional[str] = None
    check_interval: Optional[int] = None
    is_active: Optional[bool] = None

class MonitoringResult(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    website_id: str
    status: str  # "up", "down", "error"
    response_time: Optional[float] = None
    status_code: Optional[int] = None
    error_message: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class WebsiteStats(BaseModel):
    website_id: str
    website_name: str
    website_url: str
    current_status: str
    uptime_percentage: float
    avg_response_time: Optional[float]
    last_check: Optional[datetime]
    total_checks: int
    failed_checks: int

# Monitoring functions
async def check_website(website: dict) -> MonitoringResult:
    """Check if a website is up and measure response time"""
    start_time = time.time()
    
    try:
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(website['url']) as response:
                response_time = (time.time() - start_time) * 1000  # Convert to milliseconds
                
                if response.status < 400:
                    result = MonitoringResult(
                        website_id=website['id'],
                        status="up",
                        response_time=response_time,
                        status_code=response.status
                    )
                else:
                    result = MonitoringResult(
                        website_id=website['id'],
                        status="down",
                        response_time=response_time,
                        status_code=response.status,
                        error_message=f"HTTP {response.status}"
                    )
                    
    except asyncio.TimeoutError:
        result = MonitoringResult(
            website_id=website['id'],
            status="down",
            error_message="Request timeout"
        )
    except Exception as e:
        result = MonitoringResult(
            website_id=website['id'],
            status="error",
            error_message=str(e)
        )
    
    return result

async def monitor_websites():
    """Background task to monitor all active websites"""
    while True:
        try:
            # Get all active websites
            websites = await db.websites.find({"is_active": True}).to_list(1000)
            
            if websites:
                logger.info(f"Monitoring {len(websites)} websites")
                
                # Check all websites concurrently
                tasks = [check_website(website) for website in websites]
                results = await asyncio.gather(*tasks)
                
                # Store results in database
                for result in results:
                    await db.monitoring_results.insert_one(result.dict())
                
                logger.info(f"Completed monitoring cycle, stored {len(results)} results")
            
        except Exception as e:
            logger.error(f"Error in monitoring cycle: {e}")
        
        # Wait before next cycle (minimum interval)
        await asyncio.sleep(30)

# API Routes
@api_router.get("/")
async def root():
    return {"message": "Website Monitoring API"}

@api_router.post("/websites", response_model=Website)
async def create_website(website_data: WebsiteCreate):
    """Add a new website to monitor"""
    website = Website(**website_data.dict())
    await db.websites.insert_one(website.dict())
    return website

@api_router.get("/websites", response_model=List[Website])
async def get_websites():
    """Get all websites"""
    websites = await db.websites.find().to_list(1000)
    return [Website(**website) for website in websites]

@api_router.get("/websites/{website_id}", response_model=Website)
async def get_website(website_id: str):
    """Get a specific website"""
    website = await db.websites.find_one({"id": website_id})
    if not website:
        raise HTTPException(status_code=404, detail="Website not found")
    return Website(**website)

@api_router.put("/websites/{website_id}", response_model=Website)
async def update_website(website_id: str, update_data: WebsiteUpdate):
    """Update a website"""
    website = await db.websites.find_one({"id": website_id})
    if not website:
        raise HTTPException(status_code=404, detail="Website not found")
    
    update_dict = {k: v for k, v in update_data.dict().items() if v is not None}
    if update_dict:
        await db.websites.update_one({"id": website_id}, {"$set": update_dict})
        website.update(update_dict)
    
    return Website(**website)

@api_router.delete("/websites/{website_id}")
async def delete_website(website_id: str):
    """Delete a website"""
    result = await db.websites.delete_one({"id": website_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Website not found")
    
    # Also delete monitoring results for this website
    await db.monitoring_results.delete_many({"website_id": website_id})
    
    return {"message": "Website deleted successfully"}

@api_router.get("/websites/{website_id}/history")
async def get_website_history(website_id: str, hours: int = 24):
    """Get monitoring history for a website"""
    cutoff_time = datetime.utcnow() - timedelta(hours=hours)
    
    results = await db.monitoring_results.find({
        "website_id": website_id,
        "timestamp": {"$gte": cutoff_time}
    }).sort("timestamp", -1).to_list(1000)
    
    return [MonitoringResult(**result) for result in results]

@api_router.get("/dashboard", response_model=List[WebsiteStats])
async def get_dashboard():
    """Get dashboard statistics for all websites"""
    websites = await db.websites.find().to_list(1000)
    stats = []
    
    for website in websites:
        # Get recent results (last 24 hours)
        cutoff_time = datetime.utcnow() - timedelta(hours=24)
        results = await db.monitoring_results.find({
            "website_id": website['id'],
            "timestamp": {"$gte": cutoff_time}
        }).to_list(1000)
        
        if results:
            total_checks = len(results)
            failed_checks = len([r for r in results if r['status'] != 'up'])
            uptime_percentage = ((total_checks - failed_checks) / total_checks) * 100
            
            # Calculate average response time for successful checks
            successful_results = [r for r in results if r['status'] == 'up' and r.get('response_time')]
            avg_response_time = None
            if successful_results:
                avg_response_time = sum(r['response_time'] for r in successful_results) / len(successful_results)
            
            # Get latest result for current status
            latest_result = max(results, key=lambda x: x['timestamp'])
            current_status = latest_result['status']
            last_check = latest_result['timestamp']
        else:
            total_checks = 0
            failed_checks = 0
            uptime_percentage = 0
            avg_response_time = None
            current_status = "unknown"
            last_check = None
        
        stats.append(WebsiteStats(
            website_id=website['id'],
            website_name=website['name'],
            website_url=website['url'],
            current_status=current_status,
            uptime_percentage=uptime_percentage,
            avg_response_time=avg_response_time,
            last_check=last_check,
            total_checks=total_checks,
            failed_checks=failed_checks
        ))
    
    return stats

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    """Start the monitoring task when the app starts"""
    global monitoring_task
    monitoring_task = asyncio.create_task(monitor_websites())
    logger.info("Started website monitoring background task")

@app.on_event("shutdown")
async def shutdown_db_client():
    """Clean shutdown"""
    global monitoring_task
    if monitoring_task:
        monitoring_task.cancel()
    client.close()