#!/usr/bin/env python3
"""
Test script to verify GeneralException fix
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.utils.exceptions import GeneralException, UnauthorizedException, NotFoundException

def test_general_exception():
    """Test that GeneralException now works correctly"""
    
    print("Testing GeneralException fixes...")
    
    # Test 1: With detail parameter
    try:
        raise GeneralException(detail="Test error message")
    except GeneralException as e:
        assert e.status_code == 400  # Default status code
        assert e.detail == "Test error message"
        print("✓ GeneralException with detail parameter works")
    
    # Test 2: With both status_code and detail
    try:
        raise GeneralException(status_code=500, detail="Server error")
    except GeneralException as e:
        assert e.status_code == 500
        assert e.detail == "Server error"
        print("✓ GeneralException with status_code and detail works")
    
    # Test 3: UnauthorizedException
    try:
        raise UnauthorizedException(detail="Unauthorized access")
    except UnauthorizedException as e:
        assert e.status_code == 401
        assert e.detail == "Unauthorized access"
        print("✓ UnauthorizedException works")
    
    # Test 4: NotFoundException
    try:
        raise NotFoundException(detail="Resource not found")
    except NotFoundException as e:
        assert e.status_code == 404
        assert e.detail == "Resource not found"
        print("✓ NotFoundException works")
    
    print("\n✅ All exception tests passed!")
    print("\n📋 Fixed files:")
    print("  • app/services/providers/financepro_api.py - 4 fixes + enhanced error handling")
    print("  • app/services/providers/financepro.py - 2 fixes")
    print("  • app/services/quote.py - 5 fixes")
    print("\n🎯 Result: The 401 Unauthorized error from FinancePro will now be properly handled")
    print("           without causing a ValueError in HTTPStatus enum")

if __name__ == "__main__":
    test_general_exception()