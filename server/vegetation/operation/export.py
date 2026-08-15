import json
from pathlib import Path
from typing import Dict, Any

from config import settings
from parser.plan_writer import mission_to_plan_dict

class OperationExport:
    """Exports validated operations to disk in Pixhawk .plan format and Markdown summaries."""
    
    @staticmethod
    def export(operation_id: str, missions_data: list, operation_info: dict) -> Path:
        op_dir = settings.MISSIONS_DIR / f"op_{operation_id}"
        op_dir.mkdir(parents=True, exist_ok=True)
        
        # Markdown summary
        md_lines = [
            f"# Operation Report: {operation_info.get('purpose', 'Inspection')}",
            f"**Operation ID**: `{operation_id}`",
            f"**Location**: {operation_info.get('location', 'Unknown')}",
            f"**Total Flights (Missions)**: {len(missions_data)}",
            "",
            "## Flight Details"
        ]
        
        for i, m_data in enumerate(missions_data):
            m = m_data['mission_model']
            
            # Export .plan
            plan_path = op_dir / m.filename
            plan_dict = mission_to_plan_dict(m, cruise_speed_ms=5.0)
            with open(plan_path, "w") as f:
                json.dump(plan_dict, f, indent=2)
                
            md_lines.extend([
                f"### Flight {i+1}: {m.filename}",
                f"- **Assets Visited**: {len(m_data['assets_visited'])}",
                f"- **Distance**: {m.total_distance_km} km",
                f"- **Est. Duration**: {m.estimated_duration_minutes} min",
                f"- **Est. Battery**: {m.estimated_battery_percent}%",
                ""
            ])
            
        summary_path = op_dir / "operation_summary.md"
        with open(summary_path, "w") as f:
            f.write("\n".join(md_lines))
            
        return op_dir
