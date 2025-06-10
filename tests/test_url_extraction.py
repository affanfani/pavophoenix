#!/usr/bin/env python3

import re
from urllib.parse import urlparse, parse_qs

def extract_s3_object_key_from_url(url: str) -> str:
    """
    Extract S3 object key from either a presigned URL or a regular S3 URL.
    Returns the object key that can be used to generate fresh presigned URLs.
    """
    if not url:
        return url
        
    # If it's already just an object key (no protocol), return as is
    if not url.startswith(('http://', 'https://')):
        return url
        
    try:
        parsed_url = urlparse(url)
        
        # Handle s3.amazonaws.com URLs
        if 's3.amazonaws.com' in parsed_url.netloc:
            # URL format: https://bucket-name.s3.amazonaws.com/object-key
            # or https://s3.amazonaws.com/bucket-name/object-key
            path = parsed_url.path.lstrip('/')
            if parsed_url.netloc.startswith('s3.amazonaws.com'):
                # Format: https://s3.amazonaws.com/bucket-name/object-key
                parts = path.split('/', 1)
                return parts[1] if len(parts) > 1 else path
            else:
                # Format: https://bucket-name.s3.amazonaws.com/object-key
                return path
        
        # Handle s3 regional URLs
        elif '.s3.' in parsed_url.netloc:
            # URL format: https://bucket-name.s3.region.amazonaws.com/object-key
            path = parsed_url.path.lstrip('/')
            return path
            
        # Handle presigned URLs - extract the object key from the path
        elif parsed_url.path:
            # Remove leading slash and any bucket name if present
            path = parsed_url.path.lstrip('/')
            return path
            
    except Exception as e:
        print(f"Error extracting S3 object key from URL {url}: {e}")
        # If extraction fails, return the original URL
        return url
        
    return url

def test_url_extraction():
    """Test the S3 object key extraction with various URL formats"""
    
    test_cases = [
        # Test case format: (input_url, expected_output, description)
        (
            "https://my-bucket.s3.amazonaws.com/documents/file1.pdf",
            "documents/file1.pdf",
            "Standard S3 URL"
        ),
        (
            "https://s3.amazonaws.com/my-bucket/documents/file1.pdf",
            "documents/file1.pdf",
            "S3 URL with bucket in path"
        ),
        (
            "https://my-bucket.s3.us-east-1.amazonaws.com/documents/file1.pdf",
            "documents/file1.pdf",
            "Regional S3 URL"
        ),
        (
            "https://my-bucket.s3.amazonaws.com/documents/file1.pdf?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=AKIAIOSFODNN7EXAMPLE%2F20230101%2Fus-east-1%2Fs3%2Faws4_request&X-Amz-Date=20230101T000000Z&X-Amz-Expires=3600&X-Amz-SignedHeaders=host&X-Amz-Signature=examplesignature",
            "documents/file1.pdf",
            "Presigned URL"
        ),
        (
            "documents/file1.pdf",
            "documents/file1.pdf",
            "Already an object key"
        ),
        (
            "file1.pdf",
            "file1.pdf",
            "Simple filename"
        ),
        (
            "",
            "",
            "Empty string"
        ),
        (
            None,
            None,
            "None value"
        )
    ]
    
    print("Testing S3 Object Key Extraction Function")
    print("=" * 50)
    
    all_passed = True
    
    for i, (input_url, expected, description) in enumerate(test_cases, 1):
        try:
            result = extract_s3_object_key_from_url(input_url)
            passed = result == expected
            status = "✅ PASS" if passed else "❌ FAIL"
            
            print(f"\nTest {i}: {description}")
            print(f"Input:    {input_url}")
            print(f"Expected: {expected}")
            print(f"Result:   {result}")
            print(f"Status:   {status}")
            
            if not passed:
                all_passed = False
                
        except Exception as e:
            print(f"\nTest {i}: {description}")
            print(f"Input:    {input_url}")
            print(f"Expected: {expected}")
            print(f"Error:    {e}")
            print(f"Status:   ❌ FAIL (Exception)")
            all_passed = False
    
    print("\n" + "=" * 50)
    if all_passed:
        print("🎉 All tests passed!")
    else:
        print("❌ Some tests failed!")
    
    return all_passed

if __name__ == "__main__":
    test_url_extraction() 