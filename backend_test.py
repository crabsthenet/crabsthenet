#!/usr/bin/env python3
"""
Comprehensive Backend API Testing for Website Monitoring System
Tests all CRUD operations, dashboard statistics, and monitoring functionality
"""

import requests
import json
import time
import os
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv('/app/frontend/.env')

# Get backend URL from frontend environment
BACKEND_URL = os.getenv('REACT_APP_BACKEND_URL', 'http://localhost:8001')
API_BASE = f"{BACKEND_URL}/api"

print(f"Testing backend at: {API_BASE}")

class WebsiteMonitoringTester:
    def __init__(self):
        self.session = requests.Session()
        self.created_websites = []
        self.test_results = {
            'crud_operations': False,
            'dashboard_api': False,
            'monitoring_history': False,
            'background_monitoring': False
        }
        
    def log_test(self, test_name, success, message=""):
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        return success
    
    def test_api_root(self):
        """Test the root API endpoint"""
        try:
            response = self.session.get(f"{API_BASE}/")
            if response.status_code == 200:
                data = response.json()
                return self.log_test("API Root", True, f"Response: {data.get('message', 'OK')}")
            else:
                return self.log_test("API Root", False, f"Status: {response.status_code}")
        except Exception as e:
            return self.log_test("API Root", False, f"Error: {str(e)}")
    
    def test_create_website(self):
        """Test POST /api/websites - Create new websites"""
        test_websites = [
            {
                "name": "Google Search",
                "url": "https://www.google.com",
                "check_interval": 60
            },
            {
                "name": "GitHub",
                "url": "https://github.com",
                "check_interval": 120
            },
            {
                "name": "Stack Overflow",
                "url": "https://stackoverflow.com",
                "check_interval": 90
            }
        ]
        
        success_count = 0
        for website_data in test_websites:
            try:
                response = self.session.post(
                    f"{API_BASE}/websites",
                    json=website_data,
                    headers={"Content-Type": "application/json"}
                )
                
                if response.status_code == 200:
                    website = response.json()
                    self.created_websites.append(website)
                    self.log_test(f"Create Website '{website_data['name']}'", True, 
                                f"ID: {website['id']}")
                    success_count += 1
                else:
                    self.log_test(f"Create Website '{website_data['name']}'", False, 
                                f"Status: {response.status_code}, Response: {response.text}")
            except Exception as e:
                self.log_test(f"Create Website '{website_data['name']}'", False, f"Error: {str(e)}")
        
        return success_count == len(test_websites)
    
    def test_list_websites(self):
        """Test GET /api/websites - List all websites"""
        try:
            response = self.session.get(f"{API_BASE}/websites")
            if response.status_code == 200:
                websites = response.json()
                return self.log_test("List Websites", True, 
                                   f"Found {len(websites)} websites")
            else:
                return self.log_test("List Websites", False, 
                                   f"Status: {response.status_code}")
        except Exception as e:
            return self.log_test("List Websites", False, f"Error: {str(e)}")
    
    def test_get_single_website(self):
        """Test GET /api/websites/{id} - Get specific website"""
        if not self.created_websites:
            return self.log_test("Get Single Website", False, "No websites created to test")
        
        website = self.created_websites[0]
        try:
            response = self.session.get(f"{API_BASE}/websites/{website['id']}")
            if response.status_code == 200:
                fetched_website = response.json()
                return self.log_test("Get Single Website", True, 
                                   f"Retrieved: {fetched_website['name']}")
            else:
                return self.log_test("Get Single Website", False, 
                                   f"Status: {response.status_code}")
        except Exception as e:
            return self.log_test("Get Single Website", False, f"Error: {str(e)}")
    
    def test_update_website(self):
        """Test PUT /api/websites/{id} - Update website"""
        if not self.created_websites:
            return self.log_test("Update Website", False, "No websites created to test")
        
        website = self.created_websites[0]
        update_data = {
            "name": "Google Search - Updated",
            "check_interval": 180
        }
        
        try:
            response = self.session.put(
                f"{API_BASE}/websites/{website['id']}",
                json=update_data,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                updated_website = response.json()
                # Update our local copy
                self.created_websites[0] = updated_website
                return self.log_test("Update Website", True, 
                                   f"Updated name: {updated_website['name']}")
            else:
                return self.log_test("Update Website", False, 
                                   f"Status: {response.status_code}")
        except Exception as e:
            return self.log_test("Update Website", False, f"Error: {str(e)}")
    
    def test_dashboard_api(self):
        """Test GET /api/dashboard - Dashboard statistics"""
        try:
            response = self.session.get(f"{API_BASE}/dashboard")
            if response.status_code == 200:
                dashboard_data = response.json()
                self.log_test("Dashboard API", True, 
                            f"Retrieved stats for {len(dashboard_data)} websites")
                
                # Validate dashboard data structure
                if dashboard_data:
                    sample_stat = dashboard_data[0]
                    required_fields = ['website_id', 'website_name', 'website_url', 
                                     'current_status', 'uptime_percentage', 'total_checks']
                    
                    missing_fields = [field for field in required_fields if field not in sample_stat]
                    if missing_fields:
                        return self.log_test("Dashboard Data Structure", False, 
                                           f"Missing fields: {missing_fields}")
                    else:
                        self.log_test("Dashboard Data Structure", True, "All required fields present")
                
                return True
            else:
                return self.log_test("Dashboard API", False, 
                                   f"Status: {response.status_code}")
        except Exception as e:
            return self.log_test("Dashboard API", False, f"Error: {str(e)}")
    
    def test_website_history(self):
        """Test GET /api/websites/{id}/history - Website monitoring history"""
        if not self.created_websites:
            return self.log_test("Website History", False, "No websites created to test")
        
        website = self.created_websites[0]
        try:
            # Test with default 24 hours
            response = self.session.get(f"{API_BASE}/websites/{website['id']}/history")
            if response.status_code == 200:
                history = response.json()
                self.log_test("Website History (24h)", True, 
                            f"Retrieved {len(history)} monitoring records")
                
                # Test with custom hours parameter
                response = self.session.get(f"{API_BASE}/websites/{website['id']}/history?hours=1")
                if response.status_code == 200:
                    recent_history = response.json()
                    return self.log_test("Website History (1h)", True, 
                                       f"Retrieved {len(recent_history)} recent records")
                else:
                    return self.log_test("Website History (1h)", False, 
                                       f"Status: {response.status_code}")
            else:
                return self.log_test("Website History", False, 
                                   f"Status: {response.status_code}")
        except Exception as e:
            return self.log_test("Website History", False, f"Error: {str(e)}")
    
    def test_background_monitoring(self):
        """Test background monitoring system by waiting and checking for results"""
        if not self.created_websites:
            return self.log_test("Background Monitoring", False, "No websites created to test")
        
        print("⏳ Waiting 35 seconds for background monitoring to run...")
        time.sleep(35)  # Wait for monitoring cycle (30s + buffer)
        
        # Check if monitoring results were created
        website = self.created_websites[0]
        try:
            response = self.session.get(f"{API_BASE}/websites/{website['id']}/history?hours=1")
            if response.status_code == 200:
                history = response.json()
                if history:
                    latest_check = history[0]
                    return self.log_test("Background Monitoring", True, 
                                       f"Latest check status: {latest_check.get('status', 'unknown')}")
                else:
                    return self.log_test("Background Monitoring", False, 
                                       "No monitoring results found after waiting")
            else:
                return self.log_test("Background Monitoring", False, 
                                   f"Status: {response.status_code}")
        except Exception as e:
            return self.log_test("Background Monitoring", False, f"Error: {str(e)}")
    
    def test_delete_website(self):
        """Test DELETE /api/websites/{id} - Delete website"""
        if not self.created_websites:
            return self.log_test("Delete Website", False, "No websites created to test")
        
        # Delete the last website to keep some for other tests
        website = self.created_websites[-1]
        try:
            response = self.session.delete(f"{API_BASE}/websites/{website['id']}")
            if response.status_code == 200:
                self.created_websites.pop()  # Remove from our list
                return self.log_test("Delete Website", True, 
                                   f"Deleted: {website['name']}")
            else:
                return self.log_test("Delete Website", False, 
                                   f"Status: {response.status_code}")
        except Exception as e:
            return self.log_test("Delete Website", False, f"Error: {str(e)}")
    
    def test_error_handling(self):
        """Test error handling for invalid requests"""
        tests_passed = 0
        total_tests = 3
        
        # Test 1: Get non-existent website
        try:
            response = self.session.get(f"{API_BASE}/websites/non-existent-id")
            if response.status_code == 404:
                self.log_test("Error Handling - Non-existent Website", True, "404 returned correctly")
                tests_passed += 1
            else:
                self.log_test("Error Handling - Non-existent Website", False, 
                            f"Expected 404, got {response.status_code}")
        except Exception as e:
            self.log_test("Error Handling - Non-existent Website", False, f"Error: {str(e)}")
        
        # Test 2: Create website with invalid data
        try:
            response = self.session.post(
                f"{API_BASE}/websites",
                json={"name": ""},  # Missing required fields
                headers={"Content-Type": "application/json"}
            )
            if response.status_code in [400, 422]:  # FastAPI returns 422 for validation errors
                self.log_test("Error Handling - Invalid Data", True, f"Validation error returned correctly")
                tests_passed += 1
            else:
                self.log_test("Error Handling - Invalid Data", False, 
                            f"Expected 400/422, got {response.status_code}")
        except Exception as e:
            self.log_test("Error Handling - Invalid Data", False, f"Error: {str(e)}")
        
        # Test 3: Update non-existent website
        try:
            response = self.session.put(
                f"{API_BASE}/websites/non-existent-id",
                json={"name": "Updated Name"},
                headers={"Content-Type": "application/json"}
            )
            if response.status_code == 404:
                self.log_test("Error Handling - Update Non-existent", True, "404 returned correctly")
                tests_passed += 1
            else:
                self.log_test("Error Handling - Update Non-existent", False, 
                            f"Expected 404, got {response.status_code}")
        except Exception as e:
            self.log_test("Error Handling - Update Non-existent", False, f"Error: {str(e)}")
        
        return tests_passed == total_tests
    
    def run_all_tests(self):
        """Run all backend tests in sequence"""
        print("=" * 60)
        print("🚀 Starting Website Monitoring Backend API Tests")
        print("=" * 60)
        
        # Test API connectivity
        if not self.test_api_root():
            print("❌ Cannot connect to API. Stopping tests.")
            return False
        
        print("\n📝 Testing CRUD Operations...")
        crud_success = True
        crud_success &= self.test_create_website()
        crud_success &= self.test_list_websites()
        crud_success &= self.test_get_single_website()
        crud_success &= self.test_update_website()
        self.test_results['crud_operations'] = crud_success
        
        print("\n📊 Testing Dashboard API...")
        dashboard_success = self.test_dashboard_api()
        self.test_results['dashboard_api'] = dashboard_success
        
        print("\n📈 Testing Monitoring History API...")
        history_success = self.test_website_history()
        self.test_results['monitoring_history'] = history_success
        
        print("\n🔄 Testing Background Monitoring...")
        monitoring_success = self.test_background_monitoring()
        self.test_results['background_monitoring'] = monitoring_success
        
        print("\n🛡️ Testing Error Handling...")
        error_handling_success = self.test_error_handling()
        
        print("\n🗑️ Testing Delete Operation...")
        delete_success = self.test_delete_website()
        
        # Print final results
        print("\n" + "=" * 60)
        print("📋 FINAL TEST RESULTS")
        print("=" * 60)
        
        for test_name, success in self.test_results.items():
            status = "✅ PASS" if success else "❌ FAIL"
            print(f"{status} {test_name.replace('_', ' ').title()}")
        
        if delete_success:
            print("✅ PASS Delete Operations")
        else:
            print("❌ FAIL Delete Operations")
            
        if error_handling_success:
            print("✅ PASS Error Handling")
        else:
            print("❌ FAIL Error Handling")
        
        # Overall success
        all_critical_tests = [
            self.test_results['crud_operations'],
            self.test_results['dashboard_api'],
            self.test_results['monitoring_history'],
            self.test_results['background_monitoring']
        ]
        
        overall_success = all(all_critical_tests)
        print(f"\n🎯 OVERALL RESULT: {'✅ ALL CRITICAL TESTS PASSED' if overall_success else '❌ SOME CRITICAL TESTS FAILED'}")
        
        return overall_success

if __name__ == "__main__":
    tester = WebsiteMonitoringTester()
    success = tester.run_all_tests()
    exit(0 if success else 1)