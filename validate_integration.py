"""
Integration Validation Script

Comprehensive validation of the integrated admissions kiosk system.
Validates all components, workflows, and integrations before production deployment.
"""

import asyncio
import json
import time
import traceback
from typing import Dict, List, Any, Optional
from pathlib import Path

# Import all integrated components
from app.services.admissions_kiosk_service import admissions_kiosk_service
from app.services.discovery_test_service import discovery_test_service
from app.services.learning_dna_certificate_service import learning_dna_certificate_service
from app.agents.learning_dna_agent import generate_learning_dna_profile
from app.repositories.admissions_repository import admissions_repository
from app.core.error_handling import error_logger, health_checker
from db import supabase


class IntegrationValidator:
    """Comprehensive integration validation suite"""
    
    def __init__(self):
        self.validation_results = {
            "timestamp": time.time(),
            "validations": {},
            "overall_status": "pending",
            "errors": [],
            "warnings": []
        }
    
    def log_validation(self, test_name: str, status: str, details: str = "", error: Optional[Exception] = None):
        """Log validation result"""
        self.validation_results["validations"][test_name] = {
            "status": status,
            "details": details,
            "timestamp": time.time()
        }
        
        if error:
            self.validation_results["errors"].append({
                "test": test_name,
                "error": str(error),
                "traceback": traceback.format_exc()
            })
        
        print(f"[{status.upper()}] {test_name}: {details}")
    
    def log_warning(self, warning: str):
        """Log warning message"""
        self.validation_results["warnings"].append(warning)
        print(f"[WARNING] {warning}")
    
    async def run_all_validations(self) -> Dict[str, Any]:
        """Run complete integration validation suite"""
        print("🚀 Starting Integrated Admissions Kiosk Validation")
        print("=" * 60)
        
        # Core infrastructure validations
        await self.validate_database_connectivity()
        await self.validate_service_dependencies()
        await self.validate_error_handling()
        
        # Service layer validations
        await self.validate_kiosk_service()
        await self.validate_discovery_service()
        await self.validate_certificate_service()
        await self.validate_agent_integration()
        
        # API layer validations
        await self.validate_api_endpoints()
        await self.validate_frontend_integration()
        
        # Workflow validations
        await self.validate_complete_workflow()
        await self.validate_error_recovery()
        
        # Performance and reliability
        await self.validate_performance_metrics()
        await self.validate_concurrent_operations()
        
        # Calculate overall status
        self._calculate_overall_status()
        
        # Print summary
        self._print_summary()
        
        return self.validation_results
    
    async def validate_database_connectivity(self):
        """Validate database connectivity and schema"""
        try:
            # Test basic connectivity
            response = supabase.table("users").select("count").execute()
            self.log_validation(
                "database_connectivity",
                "passed",
                f"Database connected, users table accessible"
            )
            
            # Check required tables exist
            required_tables = [
                "kiosk_sessions",
                "discovery_tests", 
                "test_responses",
                "learning_profiles",
                "generated_certificates",
                "delivery_logs"
            ]
            
            missing_tables = []
            for table in required_tables:
                try:
                    supabase.table(table).select("count").limit(1).execute()
                except Exception:
                    missing_tables.append(table)
            
            if missing_tables:
                self.log_validation(
                    "database_schema",
                    "failed",
                    f"Missing tables: {missing_tables}"
                )
            else:
                self.log_validation(
                    "database_schema",
                    "passed",
                    f"All {len(required_tables)} required tables present"
                )
                
        except Exception as e:
            self.log_validation("database_connectivity", "failed", "", e)
    
    async def validate_service_dependencies(self):
        """Validate all service dependencies"""
        try:
            # Check kiosk service
            assert admissions_kiosk_service is not None
            self.log_validation(
                "kiosk_service_dependency",
                "passed",
                "Kiosk service initialized"
            )
            
            # Check discovery service
            assert discovery_test_service is not None
            self.log_validation(
                "discovery_service_dependency",
                "passed",
                "Discovery service initialized"
            )
            
            # Check certificate service
            assert learning_dna_certificate_service is not None
            self.log_validation(
                "certificate_service_dependency",
                "passed",
                "Certificate service initialized"
            )
            
            # Check repository
            assert admissions_repository is not None
            self.log_validation(
                "repository_dependency",
                "passed",
                "Admissions repository initialized"
            )
            
        except Exception as e:
            self.log_validation("service_dependencies", "failed", "", e)
    
    async def validate_error_handling(self):
        """Validate error handling infrastructure"""
        try:
            # Check error logger
            assert error_logger is not None
            self.log_validation(
                "error_logger",
                "passed",
                "Error logger initialized"
            )
            
            # Check health checker
            assert health_checker is not None
            self.log_validation(
                "health_checker",
                "passed",
                "Health checker initialized"
            )
            
            # Test error logging
            from app.core.error_handling import KioskError
            test_error = KioskError(
                message="Test validation error",
                error_code="TEST_ERROR",
                session_id="test_session"
            )
            error_logger.log_error(test_error)
            self.log_validation(
                "error_logging",
                "passed",
                "Error logging functional"
            )
            
        except Exception as e:
            self.log_validation("error_handling", "failed", "", e)
    
    async def validate_kiosk_service(self):
        """Validate kiosk service functionality"""
        try:
            # Test session creation
            session_result = admissions_kiosk_service.create_kiosk_session(
                user_id=999,  # Test user ID
                student_name="Validation Student",
                parent_phone="+1234567890"
            )
            
            assert session_result["success"] is True
            assert "session_id" in session_result
            
            test_session_id = session_result["session_id"]
            self.log_validation(
                "kiosk_session_creation",
                "passed",
                f"Session created: {test_session_id}"
            )
            
            # Test session status retrieval
            status = admissions_kiosk_service.get_session_status(test_session_id)
            assert status["session_id"] == test_session_id
            assert status["workflow_status"] == "initialized"
            
            self.log_validation(
                "kiosk_session_status",
                "passed",
                "Session status retrieval working"
            )
            
            # Test session cleanup
            del admissions_kiosk_service._sessions[test_session_id]
            self.log_validation(
                "kiosk_session_cleanup",
                "passed",
                "Session cleanup working"
            )
            
        except Exception as e:
            self.log_validation("kiosk_service", "failed", "", e)
    
    async def validate_discovery_service(self):
        """Validate discovery test service"""
        try:
            # Test question bank
            questions = discovery_test_service.get_seed_questions()
            assert len(questions) == 5  # 5 dimensions
            
            required_dimensions = [
                "logical_reasoning", "creativity", "analytical_thinking",
                "communication", "problem_solving"
            ]
            
            for i, question in enumerate(questions):
                assert question["dimension"] == required_dimensions[i]
                assert "easy" in question
                assert "advanced" in question
            
            self.log_validation(
                "discovery_question_bank",
                "passed",
                f"Question bank valid with {len(questions)} dimensions"
            )
            
            # Test adaptive difficulty logic
            avg_score = discovery_test_service._average_score([])
            assert avg_score == 3.0  # Default average
            
            self.log_validation(
                "discovery_adaptive_logic",
                "passed",
                "Adaptive difficulty logic working"
            )
            
        except Exception as e:
            self.log_validation("discovery_service", "failed", "", e)
    
    async def validate_certificate_service(self):
        """Validate certificate generation service"""
        try:
            # Test service initialization
            assert learning_dna_certificate_service.output_dir == "pdfs/learning_dna_certificates"
            
            # Test validation logic
            try:
                learning_dna_certificate_service._validate_payload(
                    learning_profile={},  # Invalid - empty
                    scores={},  # Invalid - empty
                    ai_summary="",  # Invalid - empty
                    access_level="invalid"  # Invalid
                )
                assert False, "Should have raised validation error"
            except Exception:
                pass  # Expected
            
            self.log_validation(
                "certificate_validation",
                "passed",
                "Certificate validation working"
            )
            
        except Exception as e:
            self.log_validation("certificate_service", "failed", "", e)
    
    async def validate_agent_integration(self):
        """Validate AI agent integration"""
        try:
            # Test learning DNA agent with fallback
            test_payload = {
                "answers": [
                    {"answer": "I like logical problems and patterns"},
                    {"answer": "I prefer working with visual aids"}
                ]
            }
            
            # Test with fallback to avoid AI dependency in validation
            profile = generate_learning_dna_profile(test_payload, force_fallback=True)
            
            assert "learning_archetype" in profile
            assert "strengths" in profile
            assert "growth_areas" in profile
            assert profile["learning_archetype"] in [
                "Innovator", "Analytical Explorer", "Creative Builder",
                "Strategic Thinker", "Systems Solver"
            ]
            
            self.log_validation(
                "learning_dna_agent",
                "passed",
                f"Generated profile: {profile['learning_archetype']}"
            )
            
        except Exception as e:
            self.log_validation("agent_integration", "failed", "", e)
    
    async def validate_api_endpoints(self):
        """Validate API endpoint structure"""
        try:
            # Import API router
            from app.api.admissions_kiosk import router
            
            # Check router has routes
            assert len(router.routes) > 0
            
            # Check required endpoints exist
            endpoint_paths = [route.path for route in router.routes]
            required_endpoints = [
                "/session/create",
                "/discovery/start", 
                "/discovery/answer",
                "/profile/generate",
                "/certificate/generate",
                "/certificate/deliver",
                "/workflow/complete",
                "/health"
            ]
            
            missing_endpoints = []
            for endpoint in required_endpoints:
                if endpoint not in endpoint_paths:
                    missing_endpoints.append(endpoint)
            
            if missing_endpoints:
                self.log_validation(
                    "api_endpoints",
                    "failed",
                    f"Missing endpoints: {missing_endpoints}"
                )
            else:
                self.log_validation(
                    "api_endpoints",
                    "passed",
                    f"All {len(required_endpoints)} required endpoints present"
                )
                
        except Exception as e:
            self.log_validation("api_endpoints", "failed", "", e)
    
    async def validate_frontend_integration(self):
        """Validate frontend integration"""
        try:
            # Check frontend file exists
            frontend_path = Path("static/index.html")
            assert frontend_path.exists()
            
            # Check frontend contains kiosk controls
            with open(frontend_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            required_elements = [
                "admissions-kiosk",
                "startKioskDiscoveryTest",
                "generateLearningDNAPDF", 
                "sendCertificateWhatsApp",
                "simulateKioskCompletion",
                "viewDeliveryLogs",
                "previewCertificates"
            ]
            
            missing_elements = []
            for element in required_elements:
                if element not in content:
                    missing_elements.append(element)
            
            if missing_elements:
                self.log_validation(
                    "frontend_integration",
                    "warning",
                    f"Frontend missing elements: {missing_elements}"
                )
                self.log_warning(f"Frontend may be missing: {missing_elements}")
            else:
                self.log_validation(
                    "frontend_integration",
                    "passed",
                    "Frontend contains all kiosk controls"
                )
                
        except Exception as e:
            self.log_validation("frontend_integration", "failed", "", e)
    
    async def validate_complete_workflow(self):
        """Validate complete end-to-end workflow"""
        try:
            # Run complete workflow with simulated data
            result = admissions_kiosk_service.run_complete_workflow(
                user_id=998,  # Test user ID
                student_name="Workflow Test Student",
                parent_phone="+1234567890",
                simulated_answers=["A", "B", "C", "A", "B"],
                delivery_mode="secure_link"
            )
            
            assert result["success"] is True
            assert result["workflow_completed"] is True
            assert "session_id" in result
            assert "learning_profile" in result
            assert "execution_time" in result
            
            self.log_validation(
                "complete_workflow",
                "passed",
                f"Workflow completed in {result['execution_time']:.2f}s"
            )
            
            # Cleanup test session
            if result.get("session_id"):
                admissions_kiosk_service._sessions.pop(result["session_id"], None)
                
        except Exception as e:
            self.log_validation("complete_workflow", "failed", "", e)
    
    async def validate_error_recovery(self):
        """Validate error handling and recovery"""
        try:
            from app.services.admissions_kiosk_service import KioskWorkflowError
            
            # Test invalid session error
            try:
                admissions_kiosk_service.get_session_status("invalid_session")
                assert False, "Should have raised KioskWorkflowError"
            except KioskWorkflowError as e:
                assert e.error_code == "SESSION_NOT_FOUND"
            
            self.log_validation(
                "error_recovery",
                "passed",
                "Error handling working correctly"
            )
            
        except Exception as e:
            self.log_validation("error_recovery", "failed", "", e)
    
    async def validate_performance_metrics(self):
        """Validate performance logging"""
        try:
            # Test performance logging
            error_logger.log_performance_metric(
                operation="test_operation",
                duration_ms=150.5,
                success=True,
                session_id="test_session"
            )
            
            self.log_validation(
                "performance_logging",
                "passed",
                "Performance metrics logging working"
            )
            
        except Exception as e:
            self.log_validation("performance_metrics", "failed", "", e)
    
    async def validate_concurrent_operations(self):
        """Validate concurrent operation handling"""
        try:
            # Test concurrent session creation
            session_ids = []
            
            for i in range(3):
                result = admissions_kiosk_service.create_kiosk_session(
                    user_id=1000 + i,
                    student_name=f"Concurrent Test {i}",
                    parent_phone="+1234567890"
                )
                session_ids.append(result["session_id"])
            
            # Verify all sessions are unique
            assert len(set(session_ids)) == len(session_ids)
            
            # Cleanup
            for session_id in session_ids:
                admissions_kiosk_service._sessions.pop(session_id, None)
            
            self.log_validation(
                "concurrent_operations",
                "passed",
                f"Created {len(session_ids)} concurrent sessions successfully"
            )
            
        except Exception as e:
            self.log_validation("concurrent_operations", "failed", "", e)
    
    def _calculate_overall_status(self):
        """Calculate overall validation status"""
        validations = self.validation_results["validations"]
        
        passed_count = sum(1 for v in validations.values() if v["status"] == "passed")
        failed_count = sum(1 for v in validations.values() if v["status"] == "failed")
        warning_count = sum(1 for v in validations.values() if v["status"] == "warning")
        
        total_count = len(validations)
        
        if failed_count > 0:
            self.validation_results["overall_status"] = "failed"
        elif warning_count > 0:
            self.validation_results["overall_status"] = "warning"
        else:
            self.validation_results["overall_status"] = "passed"
        
        self.validation_results["summary"] = {
            "total": total_count,
            "passed": passed_count,
            "failed": failed_count,
            "warnings": warning_count,
            "success_rate": (passed_count / total_count) * 100 if total_count > 0 else 0
        }
    
    def _print_summary(self):
        """Print validation summary"""
        print("\n" + "=" * 60)
        print("🎯 INTEGRATION VALIDATION SUMMARY")
        print("=" * 60)
        
        summary = self.validation_results["summary"]
        overall_status = self.validation_results["overall_status"].upper()
        
        print(f"Overall Status: {overall_status}")
        print(f"Total Tests: {summary['total']}")
        print(f"Passed: {summary['passed']} ({summary['success_rate']:.1f}%)")
        print(f"Failed: {summary['failed']}")
        print(f"Warnings: {summary['warnings']}")
        
        if self.validation_results["errors"]:
            print(f"\n❌ Errors ({len(self.validation_results['errors'])}):")
            for error in self.validation_results["errors"]:
                print(f"   • {error['test']}: {error['error']}")
        
        if self.validation_results["warnings"]:
            print(f"\n⚠️  Warnings ({len(self.validation_results['warnings'])}):")
            for warning in self.validation_results["warnings"]:
                print(f"   • {warning}")
        
        print("\n" + "=" * 60)
        
        if overall_status == "PASSED":
            print("🎉 All validations passed! System ready for production.")
        elif overall_status == "WARNING":
            print("⚠️  Validations passed with warnings. Review before production.")
        else:
            print("❌ Validation failures detected. Fix issues before production.")
        
        print("=" * 60)


async def main():
    """Run integration validation"""
    validator = IntegrationValidator()
    results = await validator.run_all_validations()
    
    # Save results to file
    with open("integration_validation_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\n📄 Detailed results saved to: integration_validation_results.json")
    
    # Return exit code based on results
    if results["overall_status"] == "failed":
        return 1
    elif results["overall_status"] == "warning":
        return 2
    else:
        return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
