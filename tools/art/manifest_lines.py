"""把一份清单条目（JSON 数组）写进 public/assets/manifest.art.json：已有同编号的那一行原地换掉，没有的插在 after 那一行后面。
一条一行，和手写的格式一样（只动这些行，别的行一个字不改，方便和美术会话的改动分开提交）。

    python tools/art/manifest_lines.py <条目.json> <插在哪个编号后面>
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAN = ROOT / 'public' / 'assets' / 'manifest.art.json'


def main(src, after):
    entries = json.loads(Path(src).read_text(encoding='utf-8'))
    lines = MAN.read_text(encoding='utf-8').split('\n')
    def line_of(i):
        for n, l in enumerate(lines):
            if l.lstrip().startswith('{"id": "%s"' % i):
                return n
        return None
    new = []
    for e in entries:
        n = line_of(e['id'])
        text = '    ' + json.dumps(e, ensure_ascii=False)
        if n is not None:
            lines[n] = text + (',' if lines[n].rstrip().endswith(',') else '')
        else:
            new.append(text + ',')
    if new:
        at = line_of(after)
        if at is None:
            raise SystemExit(f'没有 {after}')
        if not lines[at].rstrip().endswith(','):
            raise SystemExit(f'{after} 是最后一条，插在它后面要改逗号，换一个编号')
        lines[at + 1:at + 1] = new
    MAN.write_text('\n'.join(lines), encoding='utf-8')
    json.loads(MAN.read_text(encoding='utf-8'))
    print('换了', len(entries) - len(new), '条，新加', len(new), '条；JSON 能读')


if __name__ == '__main__':
    main(*sys.argv[1:])
