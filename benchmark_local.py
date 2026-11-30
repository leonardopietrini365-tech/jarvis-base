"""Benchmark opt-in con modello già installato: nessun pull, nessun cloud."""
import json
import statistics
import time
from local_ai import OllamaProvider
from impostazioni import env, OFFLINE
from hardware_info import detect

if __name__ == "__main__":
    if not OFFLINE:
        raise SystemExit("Benchmark solo locale")
    p=OllamaProvider(env)
    status=p.status()
    if not status["model_available"]:
        raise SystemExit(status["error"])
    durations=[]
    for i in range(20):
        start=time.perf_counter()
        p.generate([{"role":"user","content":f"Rispondi in italiano con una frase: quanto fa {i} più 2?"}])
        durations.append(time.perf_counter()-start)
    print(json.dumps({"hardware":detect(),"model":status,"requests":20,
                      "p50_seconds":statistics.median(durations),
                      "p95_seconds":sorted(durations)[18],
                      "ttft":None,"tokens_per_second":None,"ram_peak":None,"vram_peak":None,
                      "latencies_seconds":durations},indent=2,ensure_ascii=False))
