"""
Comprehensive Error Handling and Logging System

Provides centralized error handling, logging, and monitoring for the
admissions kiosk system with production-ready features.
"""

import logging
import traceback
import time
from typing import Any, Dict, Optional, List
from functools import wraps
from datetime import datetime, timezone
from enum import Enum

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from db import supabase


class ErrorSeverity(Enum):
    """Error severity levels for categorization"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(Enum):
    """Error categories for better organization"""
    VALIDATION = "validation"
    BUSINESS_LOGIC = "business_logic"
    EXTERNAL_SERVICE = "external_service"
    DATABASE = "database"
    SYSTEM = "system"
    NETWORK = "network"
    TIMEOUT = "timeout"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"


class KioskError(Exception):
    """Base exception for kiosk system errors"""
    
    def __init__(
        self,
        message: str,
        error_code: str = "KIOSK_ERROR",
        category: ErrorCategory = ErrorCategory.SYSTEM,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        session_id: Optional[str] = None,
        user_id: Optional[int] = None,
        context: Optional[Dict[str, Any]] = None,
        cause: Optional[Exception] = None
    ):
        self.message = message
        self.error_code = error_code
        self.category = category
        self.severity = severity
        self.session_id = session_id
        self.user_id = user_id
        self.context = context or {}
        self.cause = cause
        self.timestamp = datetime.now(timezone.utc)
        
        super().__init__(self.message)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert error to dictionary for logging/API responses"""
        return {
            "error": self.message,
            "error_code": self.error_code,
            "category": self.category.value,
            "severity": self.severity.value,
            "session_id": self.session_id,
            "user_id": self.user_id,
            "context": self.context,
            "timestamp": self.timestamp.isoformat(),
            "cause": str(self.cause) if self.cause else None
        }


class ValidationError(KioskError):
    """Validation-related errors"""
    
    def __init__(self, message: str, field: str = None, **kwargs):
        context = kwargs.get('context', {})
        if field:
            context['field'] = field
        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            category=ErrorCategory.VALIDATION,
            severity=ErrorSeverity.LOW,
            context=context,
            **kwargs
        )


class BusinessLogicError(KioskError):
    """Business logic violation errors"""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message=message,
            error_code="BUSINESS_LOGIC_ERROR",
            category=ErrorCategory.BUSINESS_LOGIC,
            severity=ErrorSeverity.MEDIUM,
            **kwargs
        )


class ExternalServiceError(KioskError):
    """External service integration errors"""
    
    def __init__(self, message: str, service_name: str = None, **kwargs):
        context = kwargs.get('context', {})
        if service_name:
            context['service_name'] = service_name
        super().__init__(
            message=message,
            error_code="EXTERNAL_SERVICE_ERROR",
            category=ErrorCategory.EXTERNAL_SERVICE,
            severity=ErrorSeverity.HIGH,
            context=context,
            **kwargs
        )


class DatabaseError(KioskError):
    """Database operation errors"""
    
    def __init__(self, message: str, operation: str = None, **kwargs):
        context = kwargs.get('context', {})
        if operation:
            context['operation'] = operation
        super().__init__(
            message=message,
            error_code="DATABASE_ERROR",
            category=ErrorCategory.DATABASE,
            severity=ErrorSeverity.HIGH,
            context=context,
            **kwargs
        )


class SystemError(KioskError):
    """System-level errors"""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(
            message=message,
            error_code="SYSTEM_ERROR",
            category=ErrorCategory.SYSTEM,
            severity=ErrorSeverity.CRITICAL,
            **kwargs
        )


class ErrorLogger:
    """Enhanced error logging with database persistence"""
    
    def __init__(self):
        self.logger = logging.getLogger("kiosk_error_handler")
        self._setup_logger()
    
    def _setup_logger(self):
        """Configure structured logging"""
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)
        self.logger.setLevel(logging.INFO)
    
    def log_error(
        self,
        error: KioskError,
        request: Optional[Request] = None,
        additional_context: Optional[Dict[str, Any]] = None
    ):
        """Log error with full context and persist to database"""
        
        # Build comprehensive context
        full_context = {
            **error.context,
            **(additional_context or {}),
            "request_method": request.method if request else None,
            "request_url": str(request.url) if request else None,
            "user_agent": request.headers.get("user-agent") if request else None,
            "client_ip": self._get_client_ip(request) if request else None
        }
        
        # Log to standard logging
        log_message = f"[{error.error_code}] {error.message}"
        if error.session_id:
            log_message += f" (Session: {error.session_id})"
        if error.user_id:
            log_message += f" (User: {error.user_id})"
        
        # Choose log level based on severity
        if error.severity == ErrorSeverity.CRITICAL:
            self.logger.critical(log_message, exc_info=error.cause)
        elif error.severity == ErrorSeverity.HIGH:
            self.logger.error(log_message, exc_info=error.cause)
        elif error.severity == ErrorSeverity.MEDIUM:
            self.logger.warning(log_message, exc_info=error.cause)
        else:
            self.logger.info(log_message, exc_info=error.cause)
        
        # Persist to database
        self._persist_error_log(error, full_context)
    
    def _get_client_ip(self, request: Request) -> Optional[str]:
        """Extract client IP from request"""
        if not request:
            return None
        
        # Check for forwarded headers
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip
        
        return request.client.host if request.client else None
    
    def _persist_error_log(self, error: KioskError, context: Dict[str, Any]):
        """Persist error log to database for monitoring and analytics"""
        try:
            payload = {
                "error_code": error.error_code,
                "message": error.message,
                "category": error.category.value,
                "severity": error.severity.value,
                "session_id": error.session_id,
                "user_id": error.user_id,
                "context": context,
                "stack_trace": traceback.format_exc() if error.cause else None,
                "created_at": error.timestamp.isoformat()
            }
            
            supabase.table("error_logs").insert(payload).execute()
            
        except Exception as e:
            # Don't let logging errors break the application
            self.logger.warning(f"Failed to persist error log: {str(e)}")
    
    def log_performance_metric(
        self,
        operation: str,
        duration_ms: float,
        success: bool,
        session_id: Optional[str] = None,
        user_id: Optional[int] = None,
        additional_context: Optional[Dict[str, Any]] = None
    ):
        """Log performance metrics for monitoring"""
        try:
            payload = {
                "operation": operation,
                "duration_ms": duration_ms,
                "success": success,
                "session_id": session_id,
                "user_id": user_id,
                "context": additional_context or {},
                "created_at": datetime.now(timezone.utc).isoformat()
            }
            
            supabase.table("performance_logs").insert(payload).execute()
            
        except Exception as e:
            self.logger.warning(f"Failed to persist performance log: {str(e)}")
        
        # Always log to standard logging
        status = "SUCCESS" if success else "FAILED"
        self.logger.info(f"PERFORMANCE: {operation} - {duration_ms:.2f}ms - {status}")


# Global error logger instance
error_logger = ErrorLogger()


def handle_errors(
    error_code: str = "UNKNOWN_ERROR",
    category: ErrorCategory = ErrorCategory.SYSTEM,
    severity: ErrorSeverity = ErrorSeverity.MEDIUM,
    reraise: bool = True
):
    """Decorator for consistent error handling in functions"""
    
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                
                # Log success metric
                duration_ms = (time.time() - start_time) * 1000
                error_logger.log_performance_metric(
                    operation=func.__name__,
                    duration_ms=duration_ms,
                    success=True
                )
                
                return result
                
            except KioskError:
                # Re-raise kiosk errors as-is
                duration_ms = (time.time() - start_time) * 1000
                error_logger.log_performance_metric(
                    operation=func.__name__,
                    duration_ms=duration_ms,
                    success=False
                )
                if reraise:
                    raise
                return None
                
            except Exception as e:
                # Convert to kiosk error
                duration_ms = (time.time() - start_time) * 1000
                error_logger.log_performance_metric(
                    operation=func.__name__,
                    duration_ms=duration_ms,
                    success=False
                )
                
                kiosk_error = KioskError(
                    message=str(e),
                    error_code=error_code,
                    category=category,
                    severity=severity,
                    cause=e
                )
                
                error_logger.log_error(kiosk_error)
                
                if reraise:
                    raise kiosk_error
                return None
                
        return wrapper
    return decorator


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for global error handling"""
    
    async def dispatch(self, request: Request, call_next):
        try:
            response = await call_next(request)
            return response
            
        except KioskError as e:
            # Handle known kiosk errors
            error_logger.log_error(e, request)
            
            return JSONResponse(
                status_code=self._get_status_code(e),
                content=e.to_dict()
            )
            
        except HTTPException as e:
            # Handle FastAPI HTTP exceptions
            error = KioskError(
                message=e.detail,
                error_code="HTTP_EXCEPTION",
                category=ErrorCategory.VALIDATION,
                severity=ErrorSeverity.LOW
            )
            error_logger.log_error(error, request)
            
            return JSONResponse(
                status_code=e.status_code,
                content=error.to_dict()
            )
            
        except Exception as e:
            # Handle unexpected errors
            error = SystemError(
                message="An unexpected error occurred",
                cause=e
            )
            error_logger.log_error(error, request)
            
            return JSONResponse(
                status_code=500,
                content=error.to_dict()
            )
    
    def _get_status_code(self, error: KioskError) -> int:
        """Map error severity to HTTP status codes"""
        if error.category == ErrorCategory.VALIDATION:
            return 400
        elif error.category == ErrorCategory.AUTHENTICATION:
            return 401
        elif error.category == ErrorCategory.AUTHORIZATION:
            return 403
        elif error.category == ErrorCategory.BUSINESS_LOGIC:
            return 422
        elif error.severity == ErrorSeverity.CRITICAL:
            return 500
        else:
            return 500


class CircuitBreaker:
    """Circuit breaker pattern for external service protection"""
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: type = Exception
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        
        self.failure_count = 0
        self.last_failure_time = None
        self.state = 'CLOSED'  # CLOSED, OPEN, HALF_OPEN
    
    def __call__(self, func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if self.state == 'OPEN':
                if self._should_attempt_reset():
                    self.state = 'HALF_OPEN'
                else:
                    raise ExternalServiceError(
                        "Service temporarily unavailable (circuit breaker open)",
                        service_name=func.__name__
                    )
            
            try:
                result = func(*args, **kwargs)
                
                if self.state == 'HALF_OPEN':
                    self._reset()
                
                return result
                
            except self.expected_exception as e:
                self._record_failure()
                
                if self.state == 'OPEN':
                    raise ExternalServiceError(
                        "Service failure detected (circuit breaker open)",
                        service_name=func.__name__,
                        cause=e
                    )
                
                raise e
                
        return wrapper
    
    def _should_attempt_reset(self) -> bool:
        """Check if circuit breaker should attempt reset"""
        return (
            self.last_failure_time and
            time.time() - self.last_failure_time >= self.recovery_timeout
        )
    
    def _record_failure(self):
        """Record a failure and potentially open circuit"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = 'OPEN'
    
    def _reset(self):
        """Reset circuit breaker after successful call"""
        self.failure_count = 0
        self.last_failure_time = None
        self.state = 'CLOSED'


# Retry decorator with exponential backoff
def retry(
    max_attempts: int = 3,
    backoff_factor: float = 1.0,
    exceptions: tuple = (Exception,)
):
    """Retry decorator with exponential backoff"""
    
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    if attempt == max_attempts - 1:
                        raise e
                    
                    wait_time = backoff_factor * (2 ** attempt)
                    time.sleep(wait_time)
                    
        return wrapper
    return decorator


# Health check utilities
class HealthChecker:
    """System health monitoring"""
    
    def __init__(self):
        self.checks = {}
    
    def add_check(self, name: str, check_func):
        """Add a health check function"""
        self.checks[name] = check_func
    
    async def run_checks(self) -> Dict[str, Any]:
        """Run all health checks"""
        results = {}
        overall_healthy = True
        
        for name, check_func in self.checks.items():
            try:
                start_time = time.time()
                result = check_func()
                duration = (time.time() - start_time) * 1000
                
                results[name] = {
                    "status": "healthy" if result else "unhealthy",
                    "duration_ms": duration,
                    "details": result if isinstance(result, dict) else {}
                }
                
                if not result:
                    overall_healthy = False
                    
            except Exception as e:
                results[name] = {
                    "status": "error",
                    "error": str(e),
                    "duration_ms": 0
                }
                overall_healthy = False
        
        return {
            "status": "healthy" if overall_healthy else "unhealthy",
            "checks": results,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }


# Global health checker instance
health_checker = HealthChecker()
