import uuid
import time
from typing import Dict, Any

from db.database import get_connection
from vegetation.operation.intelligence import MissionIntelligence
from vegetation.operation.optimizer import NearestNeighborOptimizer
from vegetation.operation.builder import MissionBuilder
from vegetation.operation.validator import MissionValidator, MissionValidationError
from vegetation.operation.export import OperationExport

class OperationPlanner:
    """Orchestrates the autonomous operation planning pipeline."""
    
    @staticmethod
    def plan_operation(purpose: str = "Automated Revisit", location: str = "Farm", start_pos: tuple[float, float] = (0.0, 0.0)) -> Dict[str, Any]:
        # 1. Intelligence
        candidates = MissionIntelligence.evaluate_assets()
        if not candidates:
            return {"status": "error", "message": "No valid assets require visitation."}
            
        # 2. Optimizer
        optimizer = NearestNeighborOptimizer()
        ordered_assets = optimizer.optimize(start_pos, candidates)
        
        # 3. Builder
        missions_data = MissionBuilder.build_operation_missions(ordered_assets, start_pos)
        
        # 4. Validator
        try:
            for m in missions_data:
                MissionValidator.validate(m['mission_model'])
        except MissionValidationError as e:
            return {"status": "error", "message": f"Validation failed: {str(e)}"}
            
        # 5. Database Save & Export
        op_id = str(uuid.uuid4())
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("INSERT INTO Operations (operation_id, date, location, purpose, status) VALUES (?, ?, ?, ?, ?)",
                       (op_id, time.time(), location, purpose, "PLANNED"))
                       
        for m_data in missions_data:
            m_id = m_data['mission_id']
            cursor.execute("INSERT INTO Missions (mission_id, operation_id, date, status) VALUES (?, ?, ?, ?)",
                           (m_id, op_id, time.time(), "DRAFT"))
                           
            # Save targets
            for idx, a in enumerate(m_data['assets_visited']):
                # Find the existing mission_target or create if doesn't exist
                # If we're operating autonomously, Intelligence might have grabbed existing mt
                cursor.execute("UPDATE MissionTargets SET mission_id = ?, reason_for_visit = ?, action = ? WHERE asset_id = ?",
                               (m_id, a.get('reason_for_visit', ''), a.get('action', 'hover_capture'), a['asset_id']))
                               
        conn.commit()
        conn.close()
        
        op_info = {"purpose": purpose, "location": location}
        OperationExport.export(op_id, missions_data, op_info)
        
        return {
            "status": "success",
            "operation_id": op_id,
            "missions": [m['mission_model'].model_dump() for m in missions_data],
            "total_flights": len(missions_data),
            "total_assets": len(ordered_assets)
        }
