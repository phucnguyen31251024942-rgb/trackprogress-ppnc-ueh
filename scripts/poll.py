"""Đọc sheet đã Publish to web, ghi lại thời điểm mỗi việc được tick xong vào log.json."""
import csv, io, json, os, sys, urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GID_REPORT, GID_PROG = '337437086', '809103888'
CHAPTERS = [  # (writing rows, feedback row hoặc None)
    ([5], None), ([10], 10), ([16], 16), ([21, 24, 25, 26, 28], 21),
    ([29, 30, 31, 33], 29), ([34], 34), ([39], None)]
PROG_KEYS = {9: 'proposal', 10: 'lr', 12: 'dataPII', 13: 'dataStat', 14: 'normalize',
             21: 'merge', 22: 'review', 23: 'submit'}


def fetch(sid, gid):
    url = f'https://docs.google.com/spreadsheets/d/{sid}/export?format=csv&gid={gid}'
    with urllib.request.urlopen(url, timeout=60) as r:
        return list(csv.reader(io.StringIO(r.read().decode('utf-8'))))


def cell(rows, row, col):
    try:
        return rows[row - 1][col - 1].strip()
    except IndexError:
        return ''


LABEL = {5: 'Phần trước mở đầu', 10: 'Chương 1', 16: 'Chương 2', 21: '3.1, 3.2, 3.3', 24: '3.4.1', 25: '3.4.2',
         26: '3.4.3, 3.4.4', 28: '3.5', 29: '4.1', 30: '4.2', 31: '4.3, 4.4', 33: '4.5', 34: 'Chương 5', 39: 'Tổng kết'}
CH_META = [('pre', 'Trước mở đầu'), ('c1', 'Chương 1'), ('c2', 'Chương 2'), ('c3', 'Chương 3'),
           ('c4', 'Chương 4'), ('c5', 'Chương 5'), ('end', 'Tổng kết')]


def names(s):
    return [x.strip() for x in (s or '').split(',') if x.strip()]


def write_data(rep, prog):
    tick = lambda v: v.upper() == 'TRUE'
    c = lambda r, col: cell(rep, r, col)
    chapters = []
    for (cid, name), (writing, fb) in zip(CH_META, CHAPTERS):
        chapters.append({
            'id': cid, 'name': name,
            'writing': [{'row': r, 'key': f'w:{r}', 'label': LABEL[r], 'pic': names(c(r, 6)),
                         'deadline': c(r, 7), 'done': tick(c(r, 8)),
                         **({'fixKey': f'fx:{r}', 'fixDone': tick(c(r, 14))} if fb else {})} for r in writing],
            'fb': ({'keys': [f'fb:{fb}:0', f'fb:{fb}:1'], 'pics': names(c(fb, 9)),
                    'deadline': c(fb, 10), 'done': [tick(c(fb, 11)), tick(c(fb, 12))],
                    'fixDeadline': c(fb, 13)} if fb else None)})
    pr = [{'key': k, 'lkey': f'p:{k}', 'label': cell(prog, r, 3), 'pic': names(cell(prog, r, 6)),
           'deadline': cell(prog, r, 7), 'status': cell(prog, r, 8)} for r, k in PROG_KEYS.items()]
    new = {'chapters': chapters, 'prog': pr}
    path = os.path.join(ROOT, 'data.json')
    try:
        old = json.load(open(path, encoding='utf-8'))
    except Exception:
        old = None
    if old != new:
        json.dump(new, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('data.json đã cập nhật')


def main():
    cfg = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))
    sid = (cfg.get('sheetId') or '').strip()
    if not sid:
        print('config.json chưa có sheetId, bỏ qua.')
        return
    rep, prog = fetch(sid, GID_REPORT), fetch(sid, GID_PROG)
    write_data(rep, prog)
    tick = lambda v: v.upper() == 'TRUE'
    cur = {}
    for writing, fb in CHAPTERS:
        for r in writing:
            cur[f'w:{r}'] = tick(cell(rep, r, 8))
        if fb:
            cur[f'fb:{fb}:0'] = tick(cell(rep, fb, 11))
            cur[f'fb:{fb}:1'] = tick(cell(rep, fb, 12))
            for r in writing:  # mỗi phần một ô tick riêng ở cột N
                cur[f'fx:{r}'] = tick(cell(rep, r, 14))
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
