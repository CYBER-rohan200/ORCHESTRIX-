"""
Comprehensive Tests for Integrated Admissions Kiosk System

Tests cover:
- Complete workflow integration
- Error handling and recovery
- API validation
- Database interactions
- WhatsApp delivery simulation
- Frontend integration scenarios
"""

import pytest
import asyncio
import time
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from typing import Dict, Any

# Import the integrated system
from app.services.admissions_kiosk_service import (
    AdmissionsKioskService,
    KioskWorkflowStatus,
    KioskWorkflowError,
    KioskSession
)
from app.api.admissions_kiosk import router
from main import app


class TestAdmissionsKioskService:
    """Test suite for the core kiosk service"""
    
    @pytest.fixture
    def kiosk_service(self):
        """Create fresh kiosk service instance for each test"""
        return AdmissionsKioskService()
    
    @pytest.fixture
    def sample_student_data(self):
        """Sample data for testing"""
        return {
            "user_id": 123,
            "student_name": "Test Student",
            "parent_phone": "+1234567890"
        }
    
    def test_create_kiosk_session_success(self, kiosk_service, sample_student_data):
        """Test successful kiosk session creation"""
        result = kiosk_service.create_kiosk_session(**sample_student_data)
        
        assert result["success"] is True
        assert "session_id" in result
        assert result["status"] == "initialized"
        assert result["session_id"] in kiosk_service._sessions
        
        # Verify session object
        session = kiosk_service._sessions[result["session_id"]]
        assert session.user_id == sample_student_data["user_id"]
        assert session.student_name == sample_student_data["student_name"]
        assert session.parent_phone == sample_student_data["parent_phone"]
        assert session.workflow_status == KioskWorkflowStatus.INITIALIZED
    
    def test_create_kiosk_session_invalid_data(self, kiosk_service):
        """Test session creation with invalid data"""
        with pytest.raises(KioskWorkflowError) as exc_info:
            kiosk_service.create_kiosk_session(
                user_id=-1,  # Invalid user_id
                student_name="",  # Empty name
                parent_phone="invalid"  # Invalid phone
            )
        
        assert exc_info.value.error_code == "SESSION_CREATION_FAILED"
    
    @patch('app.services.admissions_kiosk_service.discovery_test_service')
    def test_start_discovery_test_success(self, mock_discovery, kiosk_service, sample_student_data):
        """Test successful discovery test start"""
        # Mock discovery service response
        mock_discovery.start_test.return_value = {
            "session_id": "discovery_123",
            "user_id": sample_student_data["user_id"],
            "status": "started"
        }
        
        # Create session first
        session_result = kiosk_service.create_kiosk_session(**sample_student_data)
        session_id = session_result["session_id"]
        
        # Start discovery test
        result = kiosk_service.start_discovery_test(session_id)
        
        assert result["success"] is True
        assert "discovery_session_id" in result
        assert result["discovery_session_id"] == "discovery_123"
        
        # Verify session state
        session = kiosk_service._sessions[session_id]
        assert session.discovery_session_id == "discovery_123"
        assert session.workflow_status == KioskWorkflowStatus.TEST_STARTED
    
    def test_start_discovery_test_no_session(self, kiosk_service):
        """Test discovery test start without valid session"""
        with pytest.raises(KioskWorkflowError) as exc_info:
            kiosk_service.start_discovery_test("invalid_session")
        
        assert exc_info.value.error_code == "SESSION_NOT_FOUND"
    
    @patch('app.services.admissions_kiosk_service.discovery_test_service')
    def test_submit_discovery_answer_success(self, mock_discovery, kiosk_service, sample_student_data):
        """Test successful answer submission"""
        # Mock discovery service responses
        mock_discovery.start_test.return_value = {
            "session_id": "discovery_123",
            "user_id": sample_student_data["user_id"]
        }
        mock_discovery.submit_answer.return_value = {
            "session_id": "discovery_123",
            "completed": False,
            "current_question": {
                "question_id": "q2",
                "question": "Test question 2",
                "options": [{"id": "A", "text": "Option A"}]
            }
        }
        
        # Setup session
        session_result = kiosk_service.create_kiosk_session(**sample_student_data)
        session_id = session_result["session_id"]
        kiosk_service.start_discovery_test(session_id)
        
        # Submit answer
        result = kiosk_service.submit_discovery_answer(
            session_id=session_id,
            question_id="q1",
            selected_option_id="A"
        )
        
        assert result["success"] is True
        assert result["test_completed"] is False
        assert "next_question" in result
    
    @patch('app.services.admissions_kiosk_service.discovery_test_service')
    @patch('app.services.admissions_kiosk_service.generate_learning_dna_profile')
    def test_generate_learning_profile_success(self, mock_profile, mock_discovery, kiosk_service, sample_student_data):
        """Test successful learning profile generation"""
        # Mock services
        mock_discovery.start_test.return_value = {"session_id": "discovery_123"}
        mock_discovery.submit_answer.return_value = {"completed": True}
        mock_discovery.get_session_context.return_value = {
            "session_id": "discovery_123",
            "answers": [{"question_id": "q1", "answer": "Test answer"}],
            "final_result": {"scores": {"logical_reasoning": 80}}
        }
        mock_profile.return_value = {
            "learning_archetype": "Analytical Explorer",
            "strengths": ["Logical Reasoning", "Problem Solving"],
            "growth_areas": ["Creativity"],
            "subject_recommendations": ["Mathematics", "Science"],
            "aptitude_narrative_summary": "Test summary",
            "confidence_score": 0.85
        }
        
        # Setup completed session
        session_result = kiosk_service.create_kiosk_session(**sample_student_data)
        session_id = session_result["session_id"]
        kiosk_service.start_discovery_test(session_id)
        
        # Complete test
        kiosk_service.submit_discovery_answer(session_id, "q1", "A")
        
        # Generate profile
        result = kiosk_service.generate_learning_profile(session_id)
        
        assert result["success"] is True
        assert "learning_profile" in result
        assert result["learning_profile"]["learning_archetype"] == "Analytical Explorer"
        
        # Verify session state
        session = kiosk_service._sessions[session_id]
        assert session.learning_profile is not None
        assert session.workflow_status == KioskWorkflowStatus.PROFILE_GENERATED
    
    @patch('app.services.admissions_kiosk_service.learning_dna_certificate_service')
    @patch('app.services.admissions_kiosk_service.discovery_test_service')
    @patch('app.services.admissions_kiosk_service.generate_learning_dna_profile')
    def test_generate_certificate_success(self, mock_profile, mock_discovery, mock_cert, kiosk_service, sample_student_data):
        """Test successful certificate generation"""
        # Mock all services
        mock_discovery.start_test.return_value = {"session_id": "discovery_123"}
        mock_discovery.submit_answer.return_value = {"completed": True}
        mock_discovery.get_session_context.return_value = {
            "final_result": {"scores": {"logical_reasoning": 80}}
        }
        mock_profile.return_value = {
            "learning_archetype": "Analytical Explorer",
            "strengths": ["Logical Reasoning"],
            "growth_areas": ["Creativity"],
            "subject_recommendations": ["Mathematics"],
            "aptitude_narrative_summary": "Test summary",
            "confidence_score": 0.85
        }
        mock_cert.generate_certificate.return_value = {
            "file_name": "test_certificate.pdf",
            "file_path": "/path/to/test_certificate.pdf",
            "download_url": "http://localhost:8000/test_certificate.pdf",
            "access_level": "public"
        }
        
        # Setup session with profile
        session_result = kiosk_service.create_kiosk_session(**sample_student_data)
        session_id = session_result["session_id"]
        kiosk_service.start_discovery_test(session_id)
        kiosk_service.submit_discovery_answer(session_id, "q1", "A")
        kiosk_service.generate_learning_profile(session_id)
        
        # Generate certificate
        result = kiosk_service.generate_certificate(session_id)
        
        assert result["success"] is True
        assert "certificate" in result
        assert result["certificate"]["file_name"] == "test_certificate.pdf"
        
        # Verify session state
        session = kiosk_service._sessions[session_id]
        assert session.certificate_data is not None
        assert session.workflow_status == KioskWorkflowStatus.CERTIFICATE_GENERATED
    
    @patch('app.services.admissions_kiosk_service.send_certificate_delivery')
    @patch('app.services.admissions_kiosk_service.learning_dna_certificate_service')
    @patch('app.services.admissions_kiosk_service.discovery_test_service')
    @patch('app.services.admissions_kiosk_service.generate_learning_dna_profile')
    def test_deliver_certificate_success(self, mock_profile, mock_discovery, mock_cert, mock_whatsapp, kiosk_service, sample_student_data):
        """Test successful certificate delivery"""
        # Mock all services
        mock_discovery.start_test.return_value = {"session_id": "discovery_123"}
        mock_discovery.submit_answer.return_value = {"completed": True}
        mock_discovery.get_session_context.return_value = {"final_result": {"scores": {}}}
        mock_profile.return_value = {
            "learning_archetype": "Analytical Explorer",
            "strengths": ["Logical Reasoning"],
            "growth_areas": ["Creativity"],
            "subject_recommendations": ["Mathematics"],
            "aptitude_narrative_summary": "Test summary",
            "confidence_score": 0.85
        }
        mock_cert.generate_certificate.return_value = {
            "file_name": "test_certificate.pdf",
            "download_url": "http://localhost:8000/test_certificate.pdf"
        }
        mock_whatsapp.return_value = {
            "success": True,
            "sid": "whatsapp_123"
        }
        
        # Setup complete session
        session_result = kiosk_service.create_kiosk_session(**sample_student_data)
        session_id = session_result["session_id"]
        kiosk_service.start_discovery_test(session_id)
        kiosk_service.submit_discovery_answer(session_id, "q1", "A")
        kiosk_service.generate_learning_profile(session_id)
        kiosk_service.generate_certificate(session_id)
        
        # Deliver certificate
        result = kiosk_service.deliver_certificate(session_id, "secure_link")
        
        assert result["success"] is True
        assert "delivery" in result
        assert result["delivery"]["sid"] == "whatsapp_123"
        
        # Verify session state
        session = kiosk_service._sessions[session_id]
        assert session.delivery_data is not None
        assert session.workflow_status == KioskWorkflowStatus.DELIVERY_COMPLETED
    
    @patch('app.services.admissions_kiosk_service.send_certificate_delivery')
    @patch('app.services.admissions_kiosk_service.learning_dna_certificate_service')
    @patch('app.services.admissions_kiosk_service.discovery_test_service')
    @patch('app.services.admissions_kiosk_service.generate_learning_dna_profile')
    def test_complete_workflow_success(self, mock_profile, mock_discovery, mock_cert, mock_whatsapp, kiosk_service, sample_student_data):
        """Test complete end-to-end workflow"""
        # Mock all services for complete workflow
        mock_discovery.start_test.return_value = {"session_id": "discovery_123"}
        mock_discovery.submit_answer.return_value = {"completed": True}
        mock_discovery.get_session_context.return_value = {"final_result": {"scores": {"logical_reasoning": 80}}}
        mock_profile.return_value = {
            "learning_archetype": "Analytical Explorer",
            "strengths": ["Logical Reasoning"],
            "growth_areas": ["Creativity"],
            "subject_recommendations": ["Mathematics"],
            "aptitude_narrative_summary": "Test summary",
            "confidence_score": 0.85
        }
        mock_cert.generate_certificate.return_value = {
            "file_name": "test_certificate.pdf",
            "download_url": "http://localhost:8000/test_certificate.pdf"
        }
        mock_whatsapp.return_value = {"success": True, "sid": "whatsapp_123"}
        
        # Run complete workflow
        result = kiosk_service.run_complete_workflow(
            user_id=sample_student_data["user_id"],
            student_name=sample_student_data["student_name"],
            parent_phone=sample_student_data["parent_phone"],
            simulated_answers=["A", "B", "C", "A", "B"],
            delivery_mode="secure_link"
        )
        
        assert result["success"] is True
        assert result["workflow_completed"] is True
        assert "session_id" in result
        assert "learning_profile" in result
        assert "certificate" in result
        assert "delivery" in result
        assert "execution_time" in result
        
        # Verify final session state
        session = kiosk_service._sessions[result["session_id"]]
        assert session.workflow_status == KioskWorkflowStatus.DELIVERY_COMPLETED
    
    def test_cleanup_expired_sessions(self, kiosk_service):
        """Test session cleanup functionality"""
        # Create sessions
        result1 = kiosk_service.create_kiosk_session(1, "Student 1")
        result2 = kiosk_service.create_kiosk_session(2, "Student 2")
        
        assert len(kiosk_service._sessions) == 2
        
        # Mock expired sessions by setting old timestamps
        old_time = time.time() - 7200  # 2 hours ago
        kiosk_service._sessions[result1["session_id"]].created_at = old_time
        kiosk_service._sessions[result1["session_id"]].updated_at = old_time
        
        # Run cleanup
        cleaned_count = kiosk_service.cleanup_expired_sessions()
        
        assert cleaned_count == 1
        assert len(kiosk_service._sessions) == 1
        assert result2["session_id"] in kiosk_service._sessions
        assert result1["session_id"] not in kiosk_service._sessions


class TestAdmissionsKioskAPI:
    """Test suite for kiosk API endpoints"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        return TestClient(app)
    
    @pytest.fixture
    def sample_session_data(self):
        """Sample session creation data"""
        return {
            "user_id": 123,
            "student_name": "Test Student",
            "parent_phone": "+1234567890"
        }
    
    def test_health_check(self, client):
        """Test health check endpoint"""
        response = client.get("/admissions-kiosk/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] is True
        assert "active_sessions" in data["data"]
        assert "service_status" in data["data"]
    
    @patch('app.services.admissions_kiosk_service.admissions_kiosk_service')
    def test_create_session_api(self, mock_service, client, sample_session_data):
        """Test session creation API endpoint"""
        mock_service.create_kiosk_session.return_value = {
            "success": True,
            "session_id": "test_session_123",
            "status": "initialized"
        }
        
        response = client.post("/admissions-kiosk/session/create", json=sample_session_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] is True
        assert data["data"]["session_id"] == "test_session_123"
        
        mock_service.create_kiosk_session.assert_called_once_with(**sample_session_data)
    
    def test_create_session_api_validation(self, client):
        """Test session creation API validation"""
        # Test invalid data
        invalid_data = {
            "user_id": -1,  # Invalid
            "student_name": "",  # Invalid
            "parent_phone": "invalid"  # Invalid
        }
        
        response = client.post("/admissions-kiosk/session/create", json=invalid_data)
        assert response.status_code == 422  # Validation error
    
    @patch('app.services.admissions_kiosk_service.admissions_kiosk_service')
    def test_start_discovery_test_api(self, mock_service, client):
        """Test discovery test start API endpoint"""
        mock_service.start_discovery_test.return_value = {
            "success": True,
            "discovery_session_id": "discovery_123",
            "kiosk_session_id": "kiosk_123",
            "status": "test_started",
            "test_data": {"question": "Test question"}
        }
        
        response = client.post("/admissions-kiosk/discovery/start?session_id=test_session")
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] is True
        assert data["data"]["discovery_session_id"] == "discovery_123"
        
        mock_service.start_discovery_test.assert_called_once_with("test_session")
    
    @patch('app.services.admissions_kiosk_service.admissions_kiosk_service')
    def test_submit_answer_api(self, mock_service, client):
        """Test answer submission API endpoint"""
        mock_service.submit_discovery_answer.return_value = {
            "success": True,
            "session_id": "test_session",
            "test_completed": False,
            "next_question": {"question_id": "q2"}
        }
        
        answer_data = {
            "session_id": "test_session",
            "question_id": "q1",
            "selected_option_id": "A"
        }
        
        response = client.post("/admissions-kiosk/discovery/answer", json=answer_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] is True
        assert data["data"]["test_completed"] is False
        
        mock_service.submit_discovery_answer.assert_called_once_with(
            session_id="test_session",
            question_id="q1",
            selected_option_id="A"
        )
    
    @patch('app.services.admissions_kiosk_service.admissions_kiosk_service')
    def test_complete_workflow_api(self, mock_service, client):
        """Test complete workflow API endpoint"""
        mock_service.run_complete_workflow.return_value = {
            "success": True,
            "session_id": "workflow_session_123",
            "workflow_completed": True,
            "final_status": "delivery_completed",
            "student_name": "Test Student",
            "learning_profile": {"learning_archetype": "Analytical Explorer"},
            "certificate": {"file_name": "certificate.pdf"},
            "delivery": {"sid": "whatsapp_123"},
            "execution_time": 15.5
        }
        
        workflow_data = {
            "user_id": 123,
            "student_name": "Test Student",
            "parent_phone": "+1234567890",
            "simulated_answers": ["A", "B", "C", "A", "B"],
            "delivery_mode": "secure_link"
        }
        
        response = client.post("/admissions-kiosk/workflow/complete", json=workflow_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] is True
        assert data["data"]["workflow_completed"] is True
        assert data["data"]["execution_time"] == 15.5
        
        mock_service.run_complete_workflow.assert_called_once_with(**workflow_data)
    
    @patch('app.services.admissions_kiosk_service.admissions_kiosk_service')
    def test_session_status_api(self, mock_service, client):
        """Test session status API endpoint"""
        mock_service.get_session_status.return_value = {
            "session_id": "test_session",
            "user_id": 123,
            "student_name": "Test Student",
            "workflow_status": "delivery_completed",
            "created_at": 1640995200.0,
            "updated_at": 1640995800.0,
            "has_discovery_session": True,
            "has_learning_profile": True,
            "has_certificate": True,
            "has_delivery": True,
            "error_count": 0,
            "metadata": {}
        }
        
        response = client.get("/admissions-kiosk/session/test_session/status")
        assert response.status_code == 200
        
        data = response.json()
        assert data["session_id"] == "test_session"
        assert data["workflow_status"] == "delivery_completed"
        assert data["has_certificate"] is True
        
        mock_service.get_session_status.assert_called_once_with("test_session")
    
    @patch('app.services.admissions_kiosk_service.admissions_kiosk_service')
    def test_delivery_logs_api(self, mock_service, client):
        """Test delivery logs API endpoint"""
        mock_service.get_delivery_logs.return_value = [
            {
                "id": 1,
                "to_number": "+1234567890",
                "status": "sent",
                "message_sid": "whatsapp_123",
                "created_at": "2023-01-01T12:00:00Z"
            }
        ]
        
        response = client.get("/admissions-kiosk/session/test_session/delivery-logs")
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] is True
        assert len(data["data"]["logs"]) == 1
        assert data["data"]["logs"][0]["message_sid"] == "whatsapp_123"
        
        mock_service.get_delivery_logs.assert_called_once_with("test_session")


class TestErrorHandling:
    """Test error handling and recovery scenarios"""
    
    @pytest.fixture
    def kiosk_service(self):
        return AdmissionsKioskService()
    
    def test_kiosk_workflow_error_creation(self):
        """Test KioskWorkflowError creation and properties"""
        error = KioskWorkflowError(
            message="Test error",
            session_id="test_session",
            error_code="TEST_ERROR"
        )
        
        assert str(error) == "Test error"
        assert error.session_id == "test_session"
        assert error.error_code == "TEST_ERROR"
    
    def test_session_not_found_error(self, kiosk_service):
        """Test session not found error handling"""
        with pytest.raises(KioskWorkflowError) as exc_info:
            kiosk_service.get_session_status("nonexistent_session")
        
        assert exc_info.value.error_code == "SESSION_NOT_FOUND"
        assert exc_info.value.session_id == "nonexistent_session"
    
    @patch('app.services.admissions_kiosk_service.discovery_test_service')
    def test_discovery_service_failure_handling(self, mock_discovery, kiosk_service):
        """Test handling of discovery service failures"""
        mock_discovery.start_test.side_effect = Exception("Discovery service unavailable")
        
        # Create session first
        result = kiosk_service.create_kiosk_session(123, "Test Student")
        session_id = result["session_id"]
        
        # Attempt to start discovery test should fail gracefully
        with pytest.raises(KioskWorkflowError) as exc_info:
            kiosk_service.start_discovery_test(session_id)
        
        assert exc_info.value.error_code == "DISCOVERY_TEST_START_FAILED"
        
        # Verify session has error logged
        session = kiosk_service._sessions[session_id]
        assert len(session.error_log) > 0
        assert "Discovery test start failed" in session.error_log[0]
    
    @patch('app.services.admissions_kiosk_service.send_certificate_delivery')
    def test_whatsapp_delivery_failure_handling(self, mock_whatsapp, kiosk_service):
        """Test handling of WhatsApp delivery failures"""
        mock_whatsapp.side_effect = Exception("WhatsApp service unavailable")
        
        # Setup session with certificate
        result = kiosk_service.create_kiosk_session(123, "Test Student", "+1234567890")
        session_id = result["session_id"]
        session = kiosk_service._sessions[session_id]
        session.workflow_status = KioskWorkflowStatus.CERTIFICATE_GENERATED
        session.certificate_data = {"download_url": "http://test.com/cert.pdf"}
        
        # Attempt delivery should fail gracefully
        with pytest.raises(KioskWorkflowError) as exc_info:
            kiosk_service.deliver_certificate(session_id)
        
        assert exc_info.value.error_code == "DELIVERY_FAILED"
        
        # Verify error is logged
        assert len(session.error_log) > 0
        assert "Certificate delivery failed" in session.error_log[-1]


# Integration Tests

class TestFrontendIntegration:
    """Test frontend integration scenarios"""
    
    @pytest.fixture
    def client(self):
        return TestClient(app)
    
    def test_frontend_static_serving(self, client):
        """Test that frontend static files are served correctly"""
        response = client.get("/static/index.html")
        assert response.status_code == 200
        assert "Admissions Kiosk Controls" in response.text
    
    @patch('app.services.admissions_kiosk_service.admissions_kiosk_service')
    def test_frontend_api_compatibility(self, mock_service, client):
        """Test that frontend API calls work correctly"""
        # Mock complete workflow response
        mock_service.run_complete_workflow.return_value = {
            "success": True,
            "session_id": "test_session",
            "workflow_completed": True,
            "final_status": "delivery_completed",
            "student_name": "Test Student",
            "learning_profile": {
                "learning_archetype": "Analytical Explorer",
                "strengths": ["Logical Reasoning"],
                "growth_areas": ["Creativity"],
                "subject_recommendations": ["Mathematics"],
                "aptitude_narrative_summary": "Test summary",
                "confidence_score": 0.85
            },
            "certificate": {
                "file_name": "learning_dna_123_Test_Student_1640995200.pdf",
                "download_url": "http://localhost:8000/pdfs/learning_dna_certificates/learning_dna_123_Test_Student_1640995200.pdf",
                "access_level": "public"
            },
            "delivery": {
                "success": True,
                "sid": "whatsapp_123456",
                "attempt": 1
            },
            "execution_time": 12.5
        }
        
        # Test the complete workflow endpoint that frontend calls
        workflow_data = {
            "user_id": 123,
            "student_name": "Test Student",
            "parent_phone": "+1234567890",
            "simulated_answers": ["A", "B", "C", "A", "B"],
            "delivery_mode": "secure_link"
        }
        
        response = client.post("/admissions-kiosk/workflow/complete", json=workflow_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] is True
        assert data["data"]["learning_profile"]["learning_archetype"] == "Analytical Explorer"
        assert data["data"]["certificate"]["file_name"].endswith(".pdf")
        assert data["data"]["delivery"]["sid"].startswith("whatsapp_")
        
        # Verify the data structure matches what frontend expects
        assert "session_id" in data["data"]
        assert "workflow_completed" in data["data"]
        assert "final_status" in data["data"]
        assert "execution_time" in data["data"]


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "--tb=short"])
