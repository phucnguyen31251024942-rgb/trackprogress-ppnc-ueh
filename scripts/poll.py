"""Đọc sheet đã Publish to web, ghi lại thời điểm mỗi việc được tick xong vào log.json."""
import csv, io, json, os, sys, urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GID_REPORT, GID_PROG = '337437086', '809103888'
CHAPTERS = [  # (writing rows, feedback row hoặc None)
    ([5], None), ([10], 10), ([16], 16), ([21, 24, 25, 26, 28], 21),
    ([29, 30, 31, 33], 29), ([34], 34), ([39], None)]
PROG_KEYS = {9: 'proposal', 10: 'lr', 12: 'dataPII', 13: 'dataStat', 14: 'fixNum',
             15: 'normalize', 22: 'merge', 23: 'review', 25: 'submit'}


def fetch(pub, gid):
    url = f'{pub}?gid={gid}&single=true&output=csv'
    with urllib.request.urlopen(url, timeout=60) as r:
        return list(csv.reader(io.StringIO(r.read().decode('utf-8'))))


def cell(rows, row, col):
    try:
        return rows[row - 1][col - 1].strip()
    except IndexError:
        return ''


def main():
    cfg = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))
    pub = (cfg.get('pub') or '').strip()
    if not pub:
        print('config.json chưa có link pub, bỏ qua.')
        return
    rep, prog = fetch(pub, GID_REPORT), fetch(pub, GID_PROG)
    tick = lambda v: v.upper() == 'TRUE'
    cur = {}
    for writing, fb in CHAPTERS:
        for r in writing:
            cur[f'w:{r}'] = tick(cell(rep, r, 8))
        if fb:
            cur[f'fb:{fb}:0'] = tick(cell(rep, fb, 11))
            cur[f'fb:{fb}:1'] = tick(cell(rep, fb, 12))
            cur[f'fx:{fb}'] = tick(cell(rep, fb, 14))
    for r, k in PROG_KEYS.items():
        cur[f'p:{k}'] = cell(prog, r, 8) == 'Hoàn thành'

    path = os.path.join(ROOT, 'log.json')
    log = json.load(open(path, encoding='utf-8'))
    tasks = log.setdefault('tasks', {})
    first_run = not tasks
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    changed = False
    for k, done in cur.items():
        e = tasks.get(k)
        if done and (e is None or not e.get('doneAt')):
            # lần chạy đầu: việc đã xong từ trước, không biết xong lúc nào -> seed (không tính trễ)
            tasks[k] = {'doneAt': now, **({'seed': True} if first_run else {})}
            changed = True
        elif not done and e and e.get('doneAt'):
            tasks[k] = {'doneAt': None}
            changed = True
        elif not done and e is None:
            tasks[k] = {'doneAt': None}
            changed = True
    if changed:
        log['updated'] = now
        json.dump(log, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
        print('log.json đã cập nhật')
    else:
        print('Không có thay đổi')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print('Lỗi:', e)
        sys.exit(1)
