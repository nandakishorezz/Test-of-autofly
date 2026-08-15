import sys
import os
from MissionAnalysis.engine import MissionAnalysisEngine

def main():
    if len(sys.argv) < 2:
        print("Usage: python run_mission_analysis.py <path_to_zip> [output_directory]")
        print("Example: python run_mission_analysis.py MissionPackage.zip ./AnalysisResults")
        sys.exit(1)
        
    zip_path = sys.argv[1]
    if not os.path.exists(zip_path):
        print(f"Error: Could not find file '{zip_path}'")
        sys.exit(1)
        
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "./Results"
    
    print(f"[*] Starting Mission Analysis Engine...")
    print(f"[*] Input ZIP : {zip_path}")
    print(f"[*] Output Dir: {out_dir}")
    
    try:
        MissionAnalysisEngine.run(zip_path, out_dir)
        print(f"\n[+] Analysis Complete!")
        print(f"[+] Results saved to: {os.path.abspath(out_dir)}")
        print(f"[+] Output ZIP: {os.path.abspath(os.path.join(out_dir, 'Analysis_Result.zip'))}")
    except Exception as e:
        print(f"\n[-] Analysis Failed: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
