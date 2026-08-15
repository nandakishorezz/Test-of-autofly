import os
import re

API_DIR = "c:/Users/nanda/Downloads/DronAi_Main/DronAi/server/api"

RULES = {
    "telemetry.py": {"GET": "READ_ONLY"},
    "debug.py": {"GET": "ADMIN", "POST": "ADMIN"},
    "commands.py": {"POST": "FLIGHT_OPERATOR"},
    "connect.py": {"GET": "READ_ONLY", "POST": "ADMIN"},
    "camera.py": {"GET": "READ_ONLY", "POST": "FLIGHT_OPERATOR"},
    "operation_planner.py": {"GET": "READ_ONLY", "POST": "MISSION_OPERATOR", "/record-execution": "FLIGHT_OPERATOR"},
    "mission_library.py": {"GET": "READ_ONLY", "POST": "MISSION_OPERATOR", "PATCH": "MISSION_OPERATOR", "DELETE": "MISSION_OPERATOR"},
    "missions.py": {"GET": "READ_ONLY", "POST": "MISSION_OPERATOR", "DELETE": "MISSION_OPERATOR"},
    "mission.py": {"GET": "READ_ONLY", "POST": "FLIGHT_OPERATOR"},
    "asset_manager.py": {"GET": "READ_ONLY", "PUT": "MISSION_OPERATOR"},
    "analysis.py": {"GET": "READ_ONLY", "POST": "MISSION_OPERATOR"}
}

def process_file(filename):
    if filename not in RULES:
        return
        
    filepath = os.path.join(API_DIR, filename)
    with open(filepath, "r") as f:
        lines = f.readlines()
        
    rules = RULES[filename]
    
    # Check if we need to add imports
    has_auth_import = any("from api.dependencies.auth import" in line for line in lines)
    if not has_auth_import:
        # Add imports after first from fastapi import APIRouter
        for i, line in enumerate(lines):
            if "from fastapi import APIRouter" in line or "fastapi import" in line:
                if "Depends" not in line:
                    lines[i] = line.replace("import", "import Depends,")
                lines.insert(i + 1, "from api.dependencies.auth import require_role\n")
                lines.insert(i + 2, "from services.auth_service import Role\n")
                break
                
    new_lines = []
    for line in lines:
        match = re.match(r"^@router\.(get|post|put|delete|patch)\((['\"])(.*?)\2(.*)\)$", line.strip())
        if match:
            method = match.group(1).upper()
            path = match.group(3)
            
            # Determine role
            role = rules.get(method)
            # overrides
            if filename == "operation_planner.py" and path == "/record-execution":
                role = "FLIGHT_OPERATOR"
                
            if role:
                # Add dependency
                # Check if dependencies already exist
                if "dependencies=[" in line:
                    new_lines.append(line)
                    continue
                    
                # rewrite the decorator
                rest = match.group(4)
                new_line = f'@router.{method.lower()}("{path}"{rest}, dependencies=[Depends(require_role(Role.{role}))])\n'
                # Preserve original indentation if any (none usually for decorators)
                indent = line[:len(line) - len(line.lstrip())]
                new_lines.append(indent + new_line)
            else:
                new_lines.append(line)
        else:
            new_lines.append(line)
            
    with open(filepath, "w") as f:
        f.writelines(new_lines)

for fn in os.listdir(API_DIR):
    if fn.endswith(".py"):
        process_file(fn)

print("Dependencies added.")
