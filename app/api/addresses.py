"""
Address-related API endpoints
"""

import json
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from ..models.schemas import (
    AddressInsert, AddressLookupRequest, AddressLookupResponse, 
    PaginatedResponse, DirectInsertResponse, AddressRecord
)
from ..services.database_service import DatabaseService
from ..services.solana_service import fetch_solana_data_immediate

router = APIRouter()

@router.post("/address", response_model=DirectInsertResponse)
async def insert_address_direct(data: AddressInsert):
    """Insert single address with immediate processing (no rate limiting delays)"""
    try:
        print(f"🚀 Direct insert request for: {data.address[:20]}...")
        
        # Validate input
        if not data.address:
            raise HTTPException(status_code=400, detail="Address is required")
        
        if data.indicator.lower() not in ["good", "bad", "unsure"]:
            raise HTTPException(status_code=400, detail="Indicator must be 'good', 'bad', or 'unsure'")
        
        # Use address as mother_address if not provided
        mother_addr = data.mother_address if data.mother_address else data.address
        
        # Fetch data immediately
        balance, last_active_time, last_transaction = await fetch_solana_data_immediate(data.address)
        
        # Insert/Update database
        operation = await DatabaseService.insert_or_update_address(
            data.address, data.indicator, mother_addr, balance, last_active_time, last_transaction
        )
        
        # Parse transaction for response
        try:
            tx_data = json.loads(last_transaction)
        except:
            tx_data = {"is_sent": False, "amount": 0.0, "counterpart_address": "Parse error"}
        
        return DirectInsertResponse(
            message=f"Address {operation} successfully",
            status="completed",
            data={
                "address": data.address,
                "indicator": data.indicator.title(),
                "mother_address": mother_addr,
                "balance": balance,
                "last_active_time": last_active_time,
                "last_transaction": tx_data,
                "operation": operation
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Direct insert error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/addresses/lookup", response_model=AddressLookupResponse)
async def lookup_address_labels(data: AddressLookupRequest):
    """Look up address labels from database and categorize by indicator"""
    try:
        print(f"🔍 Looking up labels for {len(data.addresses)} addresses...")
        
        result = await DatabaseService.lookup_address_indicators(data.addresses)
        
        print(f"📊 Lookup complete: {result['summary']['found_in_database']} found, {result['summary']['not_found_added_as_unsure']} added as unsure")
        print(f"   🟢 Good: {result['summary']['good_count']}")
        print(f"   🔴 Bad: {result['summary']['bad_count']}")
        print(f"   🟡 Unsure: {result['summary']['unsure_count']}")
        
        return AddressLookupResponse(**result)
        
    except Exception as e:
        print(f"❌ Lookup error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/addresses", response_model=PaginatedResponse)
async def get_addresses(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    indicator: Optional[str] = Query(None),
    balance_min: Optional[float] = Query(None),
    balance_max: Optional[float] = Query(None),
    transaction_type: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None)
):
    """Get paginated addresses with optional search and filters"""
    try:
        result = DatabaseService.get_paginated_addresses(
            page, page_size, search, indicator, balance_min, balance_max,
            transaction_type, date_from, date_to
        )
        
        # Convert to AddressRecord objects
        records = []
        for record_data in result["data"]:
            records.append(AddressRecord(**record_data))
        
        return PaginatedResponse(
            data=records,
            total=result["total"],
            page=result["page"],
            page_size=result["page_size"],
            total_pages=result["total_pages"]
        )
        
    except Exception as e:
        print(f"❌ Get addresses error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/addresses/{address_id}/status")
async def update_address_status(address_id: int):
    """Update address status to false (soft delete)"""
    try:
        success = DatabaseService.update_address_status(address_id, False)
        
        if not success:
            raise HTTPException(status_code=404, detail="Address not found")
        
        return {"message": "Status updated successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Status update error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
