import subprocess
import sys

scripts = [
    "src/01_generate_data.py",
    "src/02_clean_data.py",
    "src/03_load_sql.py",
    "src/04_analysis_charts.py"
]

for script in scripts:
    print(f"\nRunning {script}...")
    subprocess.run([sys.executable, script], check=True)

print("\nAll scripts executed successfully!")