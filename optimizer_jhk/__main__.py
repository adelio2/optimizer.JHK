import argparse
import json
import sys
import time
from dataclasses import asdict

from .live_metrics import LiveSampler


def main():
    parser = argparse.ArgumentParser(description="optimizer.JHK: optimización segura de Windows 11.")
    parser.add_argument("--read-only", action="store_true", help="Consultar métricas reales una vez en consola")
    args = parser.parse_args()
    if args.read_only:
        try:
            sampler = LiveSampler()
            sampler.sample()
            time.sleep(0.4)
            snapshot = sampler.sample()
        except (OSError, ValueError) as error:
            print(f"No se pudo obtener el diagnóstico: {error}", file=sys.stderr)
            return 1
        print(json.dumps(asdict(snapshot), ensure_ascii=False, indent=2))
        return 0
    from .ui import launch
    launch()
    return 0


if __name__ == "__main__":
    sys.exit(main())
