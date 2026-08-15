from enum import Enum
from pydantic import BaseModel
from typing import Optional

class DiagnosticStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    CRITICAL = "CRITICAL"
    DISCONNECTED = "DISCONNECTED"
    ERROR = "ERROR"
    UNKNOWN = "UNKNOWN"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    IDLE = "IDLE"
    ACTIVE = "ACTIVE"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"

class AgentDiagnostics(BaseModel):
    status: DiagnosticStatus
    uptime_s: float
    version: str

class NetworkDiagnostics(BaseModel):
    status: DiagnosticStatus
    message: Optional[str] = None

class TransportDiagnostics(BaseModel):
    status: DiagnosticStatus
    message: Optional[str] = None

class AuthDiagnostics(BaseModel):
    status: DiagnosticStatus
    registered_clients: int
    active_sessions: int
    is_provisioned: bool

class MavlinkDiagnostics(BaseModel):
    status: DiagnosticStatus
    heartbeat_ok: bool
    last_heartbeat_ago_s: float

class PixhawkDiagnostics(BaseModel):
    status: DiagnosticStatus
    system_id: int
    flight_mode: str
    armed: bool
    gps_fix_type: int
    battery_voltage: float

class CameraDiagnostics(BaseModel):
    status: DiagnosticStatus
    capture_service_running: bool
    last_capture_ago_s: Optional[float] = None

class StorageDiagnostics(BaseModel):
    status: DiagnosticStatus
    free_space_bytes: int
    mission_storage_accessible: bool

class SyncDiagnostics(BaseModel):
    status: DiagnosticStatus
    queued_files: int
    sync_worker_running: bool

class MissionDiagnostics(BaseModel):
    status: DiagnosticStatus
    current_mission: Optional[str]
    waypoint_count: int
    current_waypoint: int

class SystemDiagnostics(BaseModel):
    agent: AgentDiagnostics
    network: NetworkDiagnostics
    transport: TransportDiagnostics
    authentication: AuthDiagnostics
    mavlink: MavlinkDiagnostics
    pixhawk: PixhawkDiagnostics
    camera: CameraDiagnostics
    storage: StorageDiagnostics
    synchronization: SyncDiagnostics
    mission: MissionDiagnostics
