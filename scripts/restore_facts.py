"""저장소에 커밋된 대표 백테스트 결과(outputs/canonical_runs.json)를 Fact Store에 다시 적재.
새 환경(예약 실행)에서는 data/가 비어 있으므로 월간 실행 첫 단계로 돈다. 백테스트를 다시 돌리지 않는다(홀드아웃 1회 원칙)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mra.factstore import FactStore

if __name__ == "__main__":
    Path("data").mkdir(exist_ok=True)
    st = FactStore("data/factstore.sqlite")
    runs = json.loads(Path("outputs/canonical_runs.json").read_text())
    n = 0
    for period, run_id in runs.items():
        summ = json.loads((Path("outputs") / run_id / "summary.json").read_text())
        for k, v in summ["facts"].items():
            st.put_fact(k, v, "", k, f"outputs/{run_id}/summary.json", {"run_id": run_id}, run_id)
            n += 1
    print(f"대표 백테스트 숫자 {n}개 복원")
