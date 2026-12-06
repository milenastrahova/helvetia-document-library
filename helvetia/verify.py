"""Verify release files against a manifest. Not a digital-signature check."""
import argparse
import json
from pathlib import Path
import sys
from .compose import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    try:
        manifest = verify(args.directory)
    except (OSError, ValueError) as exc:
        print(f'Release verification failed: {exc}', file=sys.stderr)
        return 1
    print(json.dumps({'status': 'verified', 'artifacts': manifest['artifacts']}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
