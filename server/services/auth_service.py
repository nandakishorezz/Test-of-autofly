import json
import logging
import os
import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from pathlib import Path
from pydantic import BaseModel
from enum import Enum

from config import BASE_DIR

logger = logging.getLogger(__name__)

class Role(str, Enum):
    PUBLIC = "PUBLIC"
    READ_ONLY = "READ_ONLY"
    MISSION_OPERATOR = "MISSION_OPERATOR"
    FLIGHT_OPERATOR = "FLIGHT_OPERATOR"
    ADMIN = "ADMIN"
    DEMO_OPERATOR = "DEMO_OPERATOR"

class Session(BaseModel):
    client_id: str
    role: Role
    expires_at: float

class AuthService:
    def __init__(self):
        self.data_dir = BASE_DIR / "data"
        self.security_path = self.data_dir / "security.json"
        
        self.bootstrap_pin: Optional[str] = None
        self.registered_clients: Dict[str, dict] = {}
        
        self.active_sessions: Dict[str, Session] = {}  # In-memory access tokens
        self.rate_limit_records: Dict[str, dict] = {}
        
        self._load_or_init_security()
        
    def _hash_token(self, token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
        
    def _load_or_init_security(self):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if self.security_path.exists():
            try:
                with open(self.security_path, "r") as f:
                    data = json.load(f)
                self.bootstrap_pin = data.get("bootstrap_pin")
                self.registered_clients = data.get("registered_clients", {})
            except Exception as e:
                logger.error("Failed to parse security file: %s", e)
                raise RuntimeError("Security configuration is malformed. Halting for safety.")
        else:
            # First boot
            self.bootstrap_pin = secrets.token_hex(4).upper()  # e.g., 8-char hex
            self.registered_clients = {}
            logger.warning("=====================================================")
            logger.warning("DRONAI FIRST BOOT PROVISIONING")
            logger.warning("Your bootstrap PIN is: %s", self.bootstrap_pin)
            logger.warning("Use this to pair your first device as ADMIN.")
            logger.warning("=====================================================")
            self._save_security()
            
    def _save_security(self):
        tmp_path = self.security_path.with_suffix(".tmp")
        data = {
            "bootstrap_pin": self.bootstrap_pin,
            "registered_clients": self.registered_clients
        }
        with open(tmp_path, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp_path, self.security_path)

    def pair_device(self, pin: str, requested_client_id: str, client_ip: str) -> Optional[dict]:
        """Validates bootstrap PIN, registers device, invalidates PIN if first."""
        if not self.bootstrap_pin:
            return None # Provisioning closed
            
        import time
        from fastapi import HTTPException
        
        now = time.monotonic()
        record = self.rate_limit_records.get(client_ip, {"attempts": 0, "lockout_until": 0})
        
        if record["lockout_until"] > now:
            raise HTTPException(status_code=429, detail="Too many failed attempts. Try again later.")
            
        # Constant-time comparison
        if not secrets.compare_digest(self.bootstrap_pin, pin):
            record["attempts"] += 1
            if record["attempts"] >= 5:
                record["lockout_until"] = now + 300  # 5 minutes lockout
                logger.warning(f"IP {client_ip} locked out of PIN provisioning for 5 minutes.")
            self.rate_limit_records[client_ip] = record
            return None
            
        # Success, reset rate limit for this IP
        if client_ip in self.rate_limit_records:
            del self.rate_limit_records[client_ip]
            
        # First device becomes ADMIN
        role = Role.ADMIN
        
        refresh_token = secrets.token_urlsafe(64)
        hashed_refresh = self._hash_token(refresh_token)
        
        client_id = f"client-{secrets.token_hex(4)}" if not requested_client_id else requested_client_id
        
        self.registered_clients[client_id] = {
            "hashed_refresh_token": hashed_refresh,
            "role": role.value,
            "paired_at": datetime.utcnow().isoformat()
        }
        
        # Invalidate bootstrap PIN immediately
        self.bootstrap_pin = None
        self._save_security()
        
        logger.info("Device paired successfully. Role: %s. Bootstrap PIN invalidated.", role)
        return {"client_id": client_id, "refresh_token": refresh_token, "role": role}

    def login_with_refresh(self, client_id: str, refresh_token: str) -> Optional[str]:
        """Validates refresh token and issues an access token."""
        client_record = self.registered_clients.get(client_id)
        if not client_record:
            return None
            
        expected_hash = client_record.get("hashed_refresh_token")
        if not expected_hash:
            return None
            
        actual_hash = self._hash_token(refresh_token)
        if not secrets.compare_digest(expected_hash, actual_hash):
            return None
            
        # Issue new access token (valid for 1 hour)
        access_token = secrets.token_urlsafe(32)
        self.active_sessions[access_token] = Session(
            client_id=client_id,
            role=Role(client_record["role"]),
            expires_at=(datetime.utcnow() + timedelta(hours=1)).timestamp()
        )
        return access_token

    def create_demo_session(self) -> str:
        """Creates an isolated demo session. Does not persist a client record."""
        access_token = secrets.token_urlsafe(32)
        self.active_sessions[access_token] = Session(
            client_id="demo-client",
            role=Role.DEMO_OPERATOR,
            expires_at=(datetime.utcnow() + timedelta(hours=24)).timestamp()
        )
        return access_token

    def validate_access_token(self, access_token: str) -> Optional[Session]:
        session = self.active_sessions.get(access_token)
        if not session:
            return None
        if datetime.utcnow().timestamp() > session.expires_at:
            del self.active_sessions[access_token]
            return None
        return session

    def logout(self, access_token: str):
        if access_token in self.active_sessions:
            del self.active_sessions[access_token]

    def add_client(self, admin_access_token: str, new_client_id: str, role: Role) -> Optional[dict]:
        """Admin can explicitly authorize future clients."""
        session = self.validate_access_token(admin_access_token)
        if not session or session.role != Role.ADMIN:
            return None
            
        refresh_token = secrets.token_urlsafe(64)
        self.registered_clients[new_client_id] = {
            "hashed_refresh_token": self._hash_token(refresh_token),
            "role": role.value,
            "paired_at": datetime.utcnow().isoformat()
        }
        self._save_security()
        return {"client_id": new_client_id, "refresh_token": refresh_token, "role": role}

auth_service = AuthService()
