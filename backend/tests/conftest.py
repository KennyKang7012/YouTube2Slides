"""共用測試設定：讓 pytest 從 backend/ 匯入 services 與 app。

app.py 在 import 時就 mount `../storage`，新環境沒有該目錄會直接失敗，
因此這裡先確保它存在（storage/ 為 gitignored 執行期目錄）。
"""
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

(BACKEND_DIR.parent / "storage").mkdir(exist_ok=True)
