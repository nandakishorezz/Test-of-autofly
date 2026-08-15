import logging
import os
import psutil
import shutil
import time
from typing import Optional

from models.diagnostics import (
    DiagnosticStatus,
    AgentDiagnostics,
    NetworkDiagnostics,
    TransportDiagnostics,
    AuthDiagnostics,
    MavlinkDiagnostics,
    PixhawkDiagnostics,
    CameraDiagnostics,
    StorageDiagnostics,
    SyncDiagnostics,
    MissionDiagnostics,
    SystemDiagnostics
)
from config import settings
from mavlink.connection import connection, drone_state
from services.auth_service import auth_service
from services.camera_service import camera_service
from services.sync_service import sync_worker
from services.mission_runner import mission_runner

logger = logging.getLogger(__name__)

STARTUP_TIME = time.monotonic()

class DiagnosticsService:
    def __init__(self):
        pass

    def _get_agent_status(self) -> AgentDiagnostics:
        uptime = time.monotonic() - STARTUP_TIME
        return AgentDiagnostics(
            status=DiagnosticStatus.HEALTHY,
            uptime_s=round(uptime, 1),
            version="1.0.0" # Hardcoded for now unless we read from pyproject.toml
        )

    def _get_network_status(self) -> NetworkDiagnostics:
        try:
            stats = psutil.net_if_stats()
            # If we have at least one UP interface that is not loopback
            for name, stat in stats.items():
                if name != "lo" and stat.isup:
                    return NetworkDiagnostics(status=DiagnosticStatus.HEALTHY, message=f"Interface {name} is UP")
            return NetworkDiagnostics(status=DiagnosticStatus.DISCONNECTED, message="No active network interfaces")
        except Exception as e:
            return NetworkDiagnostics(status=DiagnosticStatus.UNKNOWN, message=str(e))

    def _get_transport_status(self) -> TransportDiagnostics:
        try:
            addrs = psutil.net_if_addrs()
            if "tailscale0" in addrs:
                return TransportDiagnostics(status=DiagnosticStatus.HEALTHY, message="tailscale0 interface present")
            return TransportDiagnostics(status=DiagnosticStatus.NOT_CONFIGURED, message="tailscale0 not found")
        except Exception as e:
            return TransportDiagnostics(status=DiagnosticStatus.UNKNOWN, message=str(e))

    def _get_auth_status(self) -> AuthDiagnostics:
        is_provisioned = auth_service.bootstrap_pin is None
        return AuthDiagnostics(
            status=DiagnosticStatus.HEALTHY if is_provisioned else DiagnosticStatus.NOT_CONFIGURED,
            registered_clients=len(auth_service.registered_clients),
            active_sessions=len(auth_service.active_sessions),
            is_provisioned=is_provisioned
        )

    def _get_mavlink_status(self) -> MavlinkDiagnostics:
        status = DiagnosticStatus.HEALTHY if drone_state.connected else DiagnosticStatus.DISCONNECTED
        return MavlinkDiagnostics(
            status=status,
            heartbeat_ok=drone_state.heartbeat_ok,
            last_heartbeat_ago_s=round(drone_state.last_heartbeat_ago_s, 1)
        )

    def _get_pixhawk_status(self) -> PixhawkDiagnostics:
        if not drone_state.connected:
            return PixhawkDiagnostics(
                status=DiagnosticStatus.DISCONNECTED,
                system_id=0, flight_mode="UNKNOWN", armed=False,
                gps_fix_type=0, battery_voltage=0.0
            )
            
        status = DiagnosticStatus.HEALTHY
        if drone_state.battery_voltage < 10.0 and drone_state.battery_voltage > 0:
            status = DiagnosticStatus.DEGRADED
            
        return PixhawkDiagnostics(
            status=status,
            system_id=drone_state.system_id,
            flight_mode=drone_state.flight_mode,
            armed=drone_state.armed,
            gps_fix_type=drone_state.gps_fix_type,
            battery_voltage=drone_state.battery_voltage
        )

    def _get_camera_status(self) -> CameraDiagnostics:
        running = camera_service._thread is not None and camera_service._thread.is_alive()
        status = DiagnosticStatus.HEALTHY if running else DiagnosticStatus.DISCONNECTED
        last_cap = camera_service._latest_frame_ts
        ago = time.monotonic() - last_cap if last_cap is not None else None
        
        return CameraDiagnostics(
            status=status,
            capture_service_running=running,
            last_capture_ago_s=round(ago, 1) if ago is not None else None
        )

    def get_storage_status(self) -> StorageDiagnostics:
        try:
            usage = shutil.disk_usage(settings.DATA_DIR)
            status = DiagnosticStatus.HEALTHY
            if usage.free < settings.STORAGE_DEGRADED_BYTES:
                status = DiagnosticStatus.DEGRADED
            if usage.free < settings.STORAGE_CRITICAL_BYTES:
                status = DiagnosticStatus.CRITICAL
                
            return StorageDiagnostics(
                status=status,
                free_space_bytes=usage.free,
                mission_storage_accessible=settings.MISSIONS_DIR.exists()
            )
        except Exception as e:
            return StorageDiagnostics(status=DiagnosticStatus.UNKNOWN, free_space_bytes=0, mission_storage_accessible=False)

    def _get_sync_status(self) -> SyncDiagnostics:
        running = sync_worker._thread is not None and sync_worker._thread.is_alive()
        status = DiagnosticStatus.HEALTHY if running else DiagnosticStatus.IDLE
        return SyncDiagnostics(
            status=status,
            queued_files=-1, # Skipped expensive scan
            sync_worker_running=running
        )

    def _get_mission_status(self) -> MissionDiagnostics:
        s = mission_runner.get_status()
        state = s.get("state", "IDLE")
        
        status = DiagnosticStatus.IDLE
        if state == "ACTIVE":
            status = DiagnosticStatus.ACTIVE
        elif state == "COMPLETED":
            status = DiagnosticStatus.HEALTHY
        elif state == "ERROR":
            status = DiagnosticStatus.ERROR
        elif state == "RECOVERY_REQUIRED":
            status = DiagnosticStatus.RECOVERY_REQUIRED
            
        return MissionDiagnostics(
            status=status,
            current_mission=s.get("mission_folder"),
            waypoint_count=drone_state.waypoint_count,
            current_waypoint=drone_state.current_waypoint
        )

    def get_system_diagnostics(self) -> SystemDiagnostics:
        return SystemDiagnostics(
            agent=self._get_agent_status(),
            network=self._get_network_status(),
            transport=self._get_transport_status(),
            authentication=self._get_auth_status(),
            mavlink=self._get_mavlink_status(),
            pixhawk=self._get_pixhawk_status(),
            camera=self._get_camera_status(),
            storage=self.get_storage_status(),
            synchronization=self._get_sync_status(),
            mission=self._get_mission_status()
        )

diagnostics_service = DiagnosticsService()
