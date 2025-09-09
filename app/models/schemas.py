"""
Pydantic models for request/response schemas
"""

from pydantic import BaseModel
from typing import Optional, List

# Request models
class AddressInsert(BaseModel):
    address: str
    indicator: str
    mother_address: Optional[str] = None

class BatchAddressItem(BaseModel):
    address: str
    mother_address: Optional[str] = None

class BatchInsert(BaseModel):
    good: Optional[List[BatchAddressItem]] = []
    bad: Optional[List[BatchAddressItem]] = []

class AddressLookupRequest(BaseModel):
    addresses: List[str]

# Response models
class AddressRecord(BaseModel):
    id: int
    address: str
    last_active_time: str
    indicator: str
    current_money: float
    status: bool
    mother_address: str
    last_transaction: str
    created_at: str
    updated_at: str

class PaginatedResponse(BaseModel):
    data: List[AddressRecord]
    total: int
    page: int
    page_size: int
    total_pages: int
    stats: Optional[dict] = None

class BatchProcessingResult(BaseModel):
    address: str
    status: str
    mother_address: Optional[str]
    validation: str
    error: Optional[str] = None

class BatchResponse(BaseModel):
    batch_id: str
    summary: dict
    results: dict
    processing_info: dict

class AddressLookupResponse(BaseModel):
    good: List[str]
    bad: List[str]
    unsure: List[str]
    summary: dict  # Contains: total_addresses_requested, found_in_database, not_found_ignored, etc.

class DirectInsertResponse(BaseModel):
    message: str
    status: str
    data: dict

class ApiUsageResponse(BaseModel):
    quicknode_endpoint: str
    rate_limit: int
    total_credits_used: int
    monthly_limit: int
    usage_percentage: float
    usage_by_activity: List[dict]
    cache_statistics: List[dict]
    refresh_intervals: dict
    cache_durations: dict
