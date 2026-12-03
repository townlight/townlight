"""Stage the third-party notice into a Windows runtime payload.

The notice is checked into the repository at ``desktop/runtime/THIRD-PARTY-NOTICES.md``.
This script copies it to ``<payload>/THIRD-PARTY-NOTICES.md`` so the Tauri MSI
resource rule (``../runtime/payload/``) ships it inside the installed product.
"""
import argparse
import hashlib
import sys
from pathlib import Path

NOTICE_NAME = 'THIRD-PARTY-NOTICES.md'
MANIFEST_MARKER = '<!-- BEGIN TOWNLIGHT PAYLOAD MANIFEST -->'


def resolve_payload(root):
    """Accept either the payload root or an extracted MSI folder."""
    root = Path(root)
    candidates = [
        root,
        root / 'PFiles/Townlight/_up_/runtime/payload',
        root / 'runtime/payload',
        root / '_up_/runtime/payload',
    ]
    for candidate in candidates:
        if (candidate / 'python/Lib/site-packages').is_dir():
            return candidate
    for candidate in root.glob('*/PFiles/Townlight/_up_/runtime/payload'):
        if (candidate / 'python/Lib/site-packages').is_dir():
            return candidate
    raise ValueError(f'No runtime payload with python/Lib/site-packages under {root}')


def stage(payload, notice):
    payload_root = resolve_payload(payload)
    notice = Path(notice)
    content = notice.read_bytes()
    text = content.decode('utf-8')
    if MANIFEST_MARKER not in text or '<!-- END TOWNLIGHT PAYLOAD MANIFEST -->' not in text:
        raise ValueError('Notice has no machine-readable payload manifest block')
    target = payload_root / NOTICE_NAME
    target.write_bytes(content)
    return target, hashlib.sha256(content).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--payload', type=Path, required=True,
                        help='Runtime payload root or an extracted MSI folder')
    parser.add_argument('--notice', type=Path,
                        default=Path(__file__).resolve().parents[1] / 'runtime' / NOTICE_NAME)
    args = parser.parse_args()
    try:
        target, digest = stage(args.payload, args.notice)
    except ValueError as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)
    print(f'Staged {target} sha256={digest}')


if __name__ == '__main__':
    main()
