"""Run from the project root with python -m avhw."""

import argparse
import json
import os
import tempfile
from pathlib import Path

def parser():
    cli = argparse.ArgumentParser(prog="python -m avhw", description="Offline AV handwriting pilot")
    commands = cli.add_subparsers(dest="mode", required=True)
    for name in ("init", "annotate", "prepare", "analyze", "score", "demo"):
        sub = commands.add_parser(name)
        if name in ("init", "annotate", "prepare"):
            sub.add_argument("source", type=Path)
        if name == "init":
            sub.add_argument("--frame", type=int, default=0)
        if name == "annotate":
            sub.add_argument("--labels", type=Path, required=True, help="init output directory")
            sub.add_argument("--start", type=int, default=0)
        if name in ("prepare", "analyze"):
            sub.add_argument("--config", type=Path, required=True)
        if name == "analyze":
            sub.add_argument("processed", type=Path)
            sub.add_argument("--movie", action="store_true")
        if name == "score":
            sub.add_argument("truth", type=Path)
            sub.add_argument("prediction", type=Path)
            sub.add_argument("--plane", type=Path)
            sub.add_argument("--tolerance-ms", type=float, default=50.)
        if name != "annotate":
            sub.add_argument("--out", type=Path, required=True, help="new output folder")
    return cli


def execute(args, out):
    from .common import read_json
    if args.mode == "prepare":
        from .media import prepare
        return prepare(args.source, read_json(args.config), out)
    if args.mode == "analyze":
        from .analysis import analyze
        return analyze(args.processed, read_json(args.config), out, args.movie)
    if args.mode == "init":
        from .annotations import initialize
        return initialize(args.source, out, args.frame)
    if args.mode == "score":
        from .annotations import evaluate
        return evaluate(args.truth, args.prediction, args.plane, args.tolerance_ms, out)
    from .demo import demo
    return demo(out)


def main():
    cli = parser()
    args = cli.parse_args()
    os.environ.setdefault("MPLCONFIGDIR", str(Path("outputs/.mpl").resolve()))
    try:
        if args.mode == "annotate":
            from .annotations import annotate
            return annotate(args.source, args.labels, args.start)
        if args.out.exists():
            cli.error("Choose a new --out directory to preserve earlier results")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=str(args.out.parent)) as tmp:
            stage = Path(tmp) / "result"
            stage.mkdir()
            result = execute(args, stage)
            stage.rename(args.out)
        print(json.dumps({k: v for k, v in result.items() if k != "environment"}, indent=2))
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
