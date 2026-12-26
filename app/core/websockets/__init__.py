"""WebSocket module for real-time communication"""

from app.core.websockets.manager import manager, ConnectionManager, EventType, Connection
from app.core.websockets.router import router as websocket_router

__all__ = ["manager", "ConnectionManager", "EventType", "Connection", "websocket_router"]
