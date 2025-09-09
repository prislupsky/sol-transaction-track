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
    """Insert single address instantly - add record immediately, fetch data in background"""
    try:
        print(f"⚡ INSTANT insert request for: {data.address[:20]}...")
        
        # Validate input
        if not data.address:
            raise HTTPException(status_code=400, detail="Address is required")
        
        if data.indicator.lower() not in ["good", "bad", "unsure"]:
            raise HTTPException(status_code=400, detail="Indicator must be 'good', 'bad', or 'unsure'")
        
        # Validate address format
        from ..utils.validators import is_valid_solana_address
        if not is_valid_solana_address(data.address):
            raise HTTPException(status_code=400, detail="Invalid Solana address format")
        
        # Use address as mother_address if not provided
        mother_addr = data.mother_address if data.mother_address else data.address
        
        # Insert record IMMEDIATELY with placeholder data
        operation = await DatabaseService.insert_address_instant(
            data.address, data.indicator, mother_addr
        )
        
        # Start background task to fetch real data
        import asyncio
        asyncio.create_task(background_fetch_and_update(data.address))
        
        print(f"✅ INSTANT {operation}: {data.address[:20]}... (background fetch started)")
        
        return DirectInsertResponse(
            message=f"Address {operation} successfully",
            status="completed",
            data={
                "address": data.address,
                "indicator": data.indicator.title(),
                "mother_address": mother_addr,
                "balance": 0.0,  # Placeholder - will be updated in background
                "last_active_time": "Fetching...",
                "last_transaction": {
                    "is_sent": False,
                    "amount": 0.0,
                    "counterpart_address": "Fetching transaction data..."
                },
                "operation": operation,
                "background_fetch": "in_progress"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Instant insert error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def background_fetch_and_update(address: str):
    """Background task to fetch real Solana data and update the record"""
    try:
        print(f"🔄 Background fetching data for: {address[:20]}...")
        
        # Fetch real data in background
        from ..services.solana_service import fetch_solana_data_immediate
        balance, last_active_time, last_transaction = await fetch_solana_data_immediate(address)
        
        # Update the record with real data
        await DatabaseService.update_address_with_real_data(
            address, balance, last_active_time, last_transaction
        )
        
        print(f"✅ Background update complete for: {address[:20]}...")
        
    except Exception as e:
        print(f"❌ Background fetch error for {address[:20]}...: {e}")

@router.post("/addresses/lookup", response_model=AddressLookupResponse)
async def lookup_address_labels(data: AddressLookupRequest):
    """Look up address labels from database and categorize by indicator"""
    try:
        print(f"🔍 Looking up labels for {len(data.addresses)} addresses...")
        
        result = await DatabaseService.lookup_address_indicators(data.addresses)
        
        print(f"📊 Lookup complete: {result['summary']['found_in_database']} found, {result['summary']['not_found_ignored']} ignored")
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
            total_pages=result["total_pages"],
            stats=result["stats"]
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
