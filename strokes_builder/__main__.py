"""The commands of the builder."""

import argparse
import sys

from strokes_builder import build, sources


def main() -> None:
    parser = argparse.ArgumentParser(prog="strokes_builder", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="download the pinned sources")
    commands.add_parser("build", help="make the strokes from the recipes")
    if parser.parse_args().command == "fetch":
        sources.fetch()
    else:
        build.build()


if __name__ == "__main__":
    try:
        main()
    except sources.SourceError as error:
        sys.exit(str(error))
