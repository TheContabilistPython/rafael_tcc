#!/usr/bin/env python3
"""
Simple Python backend (stdlib only) to serve analytics from the CSV.
Endpoints:
 - /api/summary      -> JSON summary
 - /api/last10        -> JSON list of last 10 loans
 - /api/topworks      -> JSON list of top works (param: limit)

The server watches the CSV file mtime and reloads automatically.
"""

import csv
import json
import os
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Use the selected CSV file for analysis. Updated to the 2023_4_5 report as requested.
CSV_PATH = r'C:\Users\Eduardo Piaia\Documents\rafael_tcc\Relatorio_Emprestimos_SegundoSemestre2023_4_5.csv'
# data directory (project root) where multiple CSVs may live
DATA_DIR = os.path.abspath(os.path.join(BASE_DIR, '..'))


def list_csv_files():
    """Return a list of CSV filenames in the data directory."""
    try:
        names = [f for f in os.listdir(DATA_DIR) if f.lower().endswith('.csv')]
        return sorted(names)
    except Exception:
        return []


def read_rows_from_file(abs_path):
    """Read a single CSV file and return list of normalized dict rows."""
    rows = []
    try:
        with open(abs_path, 'r', encoding='utf-8', errors='replace') as f:
            reader = csv.DictReader(f, delimiter=';')
            cols = reader.fieldnames or []
            for r in reader:
                row = {k.strip(): (v.strip() if v is not None else '') for k, v in r.items()}
                rows.append(row)
    except Exception:
        # ignore file read errors and return what we have
        pass
    return rows


def read_rows_from_sources(source_list):
    """Given a list of filenames (not paths), return concatenated rows from those CSVs.
    Filenames are validated to exist in DATA_DIR and must end with .csv.
    """
    valid = list_csv_files()
    out = []
    for name in source_list:
        # sanitize name
        if not name or '/' in name or '\\' in name:
            continue
        if name not in valid:
            continue
        abs_path = os.path.join(DATA_DIR, name)
        out.extend(read_rows_from_file(abs_path))
    return out

_lock = threading.Lock()
_cache = {
    'mtime': None,
    'rows': [],
    'loaded_at': None,
    'columns': []
}

# Helper: try multiple date formats
DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%d %H:%M:%S",
    "%d/%m/%Y",
    "%d/%m/%Y %H:%M:%S",
]


def try_parse_date(s):
    if not s:
        return None
    s = s.strip()
    if not s:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            continue
    # try to clean trailing .0
    if s.endswith('.0'):
        return try_parse_date(s[:-2])
    return None


def load_csv():
    """Load CSV into memory (list of dicts)."""
    global _cache
    with _lock:
        try:
            mtime = os.path.getmtime(CSV_PATH)
        except FileNotFoundError:
            _cache['rows'] = []
            _cache['mtime'] = None
            _cache['loaded_at'] = None
            _cache['columns'] = []
            return
        if _cache['mtime'] == mtime:
            return
        rows = []
        with open(CSV_PATH, 'r', encoding='utf-8', errors='replace') as f:
            # file uses ';' as delimiter
            reader = csv.DictReader(f, delimiter=';')
            cols = reader.fieldnames or []
            for r in reader:
                # normalize keys by stripping spaces
                row = {k.strip(): (v.strip() if v is not None else '') for k, v in r.items()}
                rows.append(row)
        _cache['rows'] = rows
        _cache['mtime'] = mtime
        _cache['loaded_at'] = datetime.utcnow().isoformat() + 'Z'
        _cache['columns'] = cols


def get_summary(rows_override=None):
    # If rows_override is provided, use it (supports multiple CSV sources);
    # otherwise use the cached single CSV behavior.
    if rows_override is not None:
        rows = rows_override
    else:
        load_csv()
        with _lock:
            rows = _cache['rows']
    total_loans = len(rows)
    # note: we'll detect the correct column names dynamically from header
    # (common candidates are tested below)
    # simpler: try common names present in header
    def pick_key(candidates):
        for k in candidates:
            if k in rows[0] if rows else False:
                return k
        # fallback to any key that contains the substring
        if rows:
            keys = list(rows[0].keys())
            for cand in candidates:
                for k in keys:
                    if cand.lower().strip() in k.lower():
                        return k
        return None

    # if there are no rows, return an empty summary to avoid referencing
    # an uninitialized `summary` variable later on
    if not rows:
        summary = {
            'total_loans': 0,
            'current_borrowed': 0,
            'unique_borrowers_overall': 0,
            'unique_borrowers_current': 0,
            'top_borrower': None,
            'last_update': _cache.get('loaded_at'),
            'columns': _cache.get('columns', []),
            'top_works_sample': []
        }
        return summary

    # detection
    name_key = None
    title_key = None
    date_dev_key = None
    date_emp_key = None
    if rows:
        keys = list(rows[0].keys())
        for k in keys:
            kl = k.lower()
            if 'nome' in kl and 'pessoa' in kl and name_key is None:
                name_key = k
            if 'tít' in kl or 'titulo' in kl or 'título' in kl:
                title_key = k
            if 'devolução efetiva' in kl or 'dev_efetiva' in kl or 'data_dev_efetiva' in kl or 'data devolucao efetiva' in kl:
                date_dev_key = k
            if 'data de empréstimo' in kl or 'data emprestimo' in kl or 'data de emprestimo' in kl or 'data empréstimo' in kl or 'data de empréstimo' in kl:
                # prefer the more complete form
                if date_emp_key is None:
                    date_emp_key = k
        # fallbacks
        if date_dev_key is None:
            # try 'Data devolução efetiva' variations
            for k in keys:
                if 'dev' in k.lower() and 'efet' in k.lower():
                    date_dev_key = k
        if date_emp_key is None:
            for k in keys:
                if 'empr' in k.lower() and 'data' in k.lower():
                    date_emp_key = k
        if title_key is None:
            for k in keys:
                if 'tít' in k.lower() or 'título' in k.lower() or 'título' in k.lower() or 'titul' in k.lower():
                    title_key = k

        # compute current borrowed: where date_dev_key is empty
        current_borrowed = 0
        borrowers_set = set()
        borrowers_current_set = set()
        loans_per_person = {}
        title_counts = {}
        last_loans = []

        for r in rows:
            name = r.get(name_key, '') if name_key else ''
            title = r.get(title_key, '') if title_key else ''
            date_dev = r.get(date_dev_key, '') if date_dev_key else ''
            date_emp_raw = r.get(date_emp_key, '') if date_emp_key else ''
            # determine current
            is_current = (date_dev is None) or (str(date_dev).strip() == '')
            if is_current:
                current_borrowed += 1
                if name:
                    borrowers_current_set.add(name)
            if name:
                borrowers_set.add(name)
                loans_per_person[name] = loans_per_person.get(name, 0) + 1
            if title:
                title_counts[title] = title_counts.get(title, 0) + 1
            # parse date for ordering
            date_emp = try_parse_date(date_emp_raw)
            last_loans.append({'date': date_emp, 'date_raw': date_emp_raw, 'title': title, 'name': name})

        top_borrower = None
        if loans_per_person:
            top_name = max(loans_per_person.items(), key=lambda x: x[1])
            top_borrower = {'name': top_name[0], 'count': top_name[1]}

        total_unique_borrowers = len([b for b in borrowers_set if b])
        total_unique_borrowers_current = len([b for b in borrowers_current_set if b])

        # last 10 by date
        last_loans = [x for x in last_loans if x['date'] is not None]
        last_loans.sort(key=lambda x: x['date'], reverse=True)
        last10 = []
        for x in last_loans[:10]:
            last10.append({'date': x['date'].isoformat(), 'title': x['title'], 'name': x['name']})

        top_works = sorted(title_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        top_works = [{'title': t, 'count': c} for t, c in top_works]

        summary = {
            'total_loans': total_loans,
            'current_borrowed': current_borrowed,
            'unique_borrowers_overall': total_unique_borrowers,
            'unique_borrowers_current': total_unique_borrowers_current,
            'top_borrower': top_borrower,
            'last_update': _cache.get('loaded_at'),
            'columns': _cache.get('columns', []),
            'top_works_sample': top_works[:5]
        }
    return summary


def age_bucket(age):
    try:
        a = int(age)
    except Exception:
        return 'unknown'
    if a < 18:
        return '<18'
    if 18 <= a <= 24:
        return '18-24'
    if 25 <= a <= 34:
        return '25-34'
    if 35 <= a <= 44:
        return '35-44'
    if 45 <= a <= 54:
        return '45-54'
    if 55 <= a <= 64:
        return '55-64'
    return '65+'


def timeseries_aggregate(rows, date_key, freq='day', segment=None, gender_key=None, age_key=None, start=None, end=None):
    """Aggregate rows into a timeseries. freq='day'|'month'.
    segment: None|'gender'|'age'
    Returns list of {date: 'YYYY-MM-DD' or 'YYYY-MM', count: int, breakdown: {...}}
    """
    counts = {}
    for r in rows:
        raw = r.get(date_key, '') if date_key else ''
        d = try_parse_date(raw)
        if d is None:
            continue
        if start and d < start:
            continue
        if end and d > end:
            continue
        if freq == 'month':
            key = d.strftime('%Y-%m')
        else:
            key = d.strftime('%Y-%m-%d')
        if key not in counts:
            counts[key] = {'__total': 0, '__by': {}}
        counts[key]['__total'] += 1
        if segment == 'gender' and gender_key:
            g = (r.get(gender_key, '') or 'unknown').strip() or 'unknown'
            counts[key]['__by'][g] = counts[key]['__by'].get(g, 0) + 1
        elif segment == 'age' and age_key:
            a = age_bucket(r.get(age_key, ''))
            counts[key]['__by'][a] = counts[key]['__by'].get(a, 0) + 1

    # produce ordered list
    keys = sorted(counts.keys())
    out = []
    for k in keys:
        item = {'date': k, 'count': counts[k]['__total']}
        if counts[k]['__by']:
            item['breakdown'] = counts[k]['__by']
        out.append(item)
    return out


def heatmap_aggregate(rows, date_key, segment=None, gender_key=None, age_key=None, start=None, end=None):
    """Produce heatmap counts for weekday (Mon..Sun) x hour (0..23).
    Returns object: {rows:['Mon',..], cols:['0',..'23'], values: [[...]]} or segments map.
    """
    # initialize empty 7x24
    def empty_matrix():
        return [[0 for _ in range(24)] for _ in range(7)]

    segments = {}
    for r in rows:
        raw = r.get(date_key, '') if date_key else ''
        d = try_parse_date(raw)
        if d is None:
            continue
        if start and d < start:
            continue
        if end and d > end:
            continue
        wd = d.weekday()  # 0=Mon
        hr = d.hour
        if segment == 'gender' and gender_key:
            g = (r.get(gender_key, '') or 'unknown').strip() or 'unknown'
            if g not in segments:
                segments[g] = empty_matrix()
            segments[g][wd][hr] += 1
        elif segment == 'age' and age_key:
            a = age_bucket(r.get(age_key, ''))
            if a not in segments:
                segments[a] = empty_matrix()
            segments[a][wd][hr] += 1
        else:
            if '__all' not in segments:
                segments['__all'] = empty_matrix()
            segments['__all'][wd][hr] += 1

    rows_labels = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']
    # remove hours 00:00 - 05:00 (show from 06:00 to 23:00)
    cols_range = list(range(6, 24))
    cols_labels = [f'{h:02d}:00' for h in cols_range]

    # slice matrices to keep only columns 6..23
    def slice_matrix(mat):
        return [[row[h] for h in cols_range] for row in mat]

    if len(segments) == 1 and '__all' in segments:
        return {'rows': rows_labels, 'cols': cols_labels, 'values': slice_matrix(segments['__all'])}
    else:
        # return map of segment -> sliced matrix
        sliced = {k: slice_matrix(v) for k, v in segments.items()}
        return {'rows': rows_labels, 'cols': cols_labels, 'segments': sliced}


def compute_basic_stats(rows):
    """Compute overall stats and per-gender stats.

    Returns a dict with keys:
      - overall: {...}
      - by_gender_counts: {gender: count}
      - by_gender_stats: {gender: {...}}
      - by_age_bucket: {...}
    """
    # detect keys
    if not rows:
        return {}
    keys = list(rows[0].keys())
    date_emp_key = None
    date_dev_key = None
    date_dev_prev_key = None
    gender_key = None
    age_key = None
    for k in keys:
        kl = k.lower()
        if 'empr' in kl and 'data' in kl and date_emp_key is None:
            date_emp_key = k
        if ('devolução efetiva' in kl) or ('dev_efetiva' in kl) or ('data_dev_efetiva' in kl) or ('data devolucao efetiva' in kl) or ('data devolução efetiva' in kl):
            date_dev_key = k
        if 'devolução prevista' in kl or 'dev_prev' in kl or 'prevista' in kl:
            date_dev_prev_key = k
        if 'gênero' in kl or 'genero' in kl or 'sexo' in kl:
            gender_key = k
        if 'idade' in kl:
            age_key = k

    # accumulators
    overall_total = 0
    overall_current = 0
    overall_overdue = 0
    overall_durations = []

    by_gender_tot = {}
    by_gender_current = {}
    by_gender_overdue = {}
    by_gender_durations = {}

    by_age = {}

    def norm_gender(v):
        s = (v or '').strip()
        if not s:
            return 'unknown'
        sl = s.lower()
        if sl.startswith('m'):
            return 'Masculino'
        if sl.startswith('f'):
            return 'Feminino'
        return s

    for r in rows:
        overall_total += 1
        dep = r.get(date_emp_key, '') if date_emp_key else ''
        ddev = r.get(date_dev_key, '') if date_dev_key else ''
        dprev = r.get(date_dev_prev_key, '') if date_dev_prev_key else ''
        demp = try_parse_date(dep)
        ddef = try_parse_date(ddev)
        dprevd = try_parse_date(dprev)

        graw = r.get(gender_key, '') if gender_key else ''
        g = norm_gender(graw)

        by_gender_tot[g] = by_gender_tot.get(g, 0) + 1
        if age_key:
            a = age_bucket(r.get(age_key, ''))
            by_age[a] = by_age.get(a, 0) + 1

        if ddef is None:
            overall_current += 1
            by_gender_current[g] = by_gender_current.get(g, 0) + 1
        else:
            if demp is not None:
                d_days = (ddef - demp).total_seconds() / 86400.0
                overall_durations.append(d_days)
                by_gender_durations.setdefault(g, []).append(d_days)
            if dprevd is not None and ddef is not None and ddef > dprevd:
                overall_overdue += 1
                by_gender_overdue[g] = by_gender_overdue.get(g, 0) + 1

    # compute overall stats
    def mean(l):
        return (sum(l) / len(l)) if l else None
    def median_of(l):
        if not l:
            return None
        s = sorted(l)
        n = len(s)
        if n % 2 == 1:
            return s[n//2]
        return (s[n//2 - 1] + s[n//2]) / 2.0

    overall_avg = mean(overall_durations)
    overall_median = median_of(overall_durations)

    overall_stats = {
        'total_records': overall_total,
        'currently_borrowed': overall_current,
        'percent_currently_borrowed': (overall_current / overall_total * 100.0) if overall_total else 0.0,
        'average_loan_duration_days': overall_avg,
        'median_loan_duration_days': overall_median,
        'overdue_count': overall_overdue,
        'overdue_percent_of_returned': (overall_overdue / (len(overall_durations)) * 100.0) if overall_durations else 0.0
    }

    # per-gender stats
    by_gender_stats = {}
    for g, tot in by_gender_tot.items():
        durations = by_gender_durations.get(g, [])
        avg = mean(durations)
        med = median_of(durations)
        cur = by_gender_current.get(g, 0)
        ov = by_gender_overdue.get(g, 0)
        by_gender_stats[g] = {
            'total_records': tot,
            'currently_borrowed': cur,
            'percent_currently_borrowed': (cur / tot * 100.0) if tot else 0.0,
            'average_loan_duration_days': avg,
            'median_loan_duration_days': med,
            'overdue_count': ov,
            'overdue_percent_of_returned': (ov / (len(durations)) * 100.0) if durations else 0.0
        }

    stats = {
        'overall': overall_stats,
        'by_gender_counts': by_gender_tot,
        'by_gender_stats': by_gender_stats,
        'by_age_bucket': by_age
    }
    return stats


class SimpleHandler(BaseHTTPRequestHandler):
    def _set_headers(self, status=200, content_type='application/json'):
        self.send_response(status)
        self.send_header('Content-type', content_type)
        # allow CORS for local frontend
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def _safe_write(self, data_bytes):
        """Write bytes to the client but ignore common connection-abort errors."""
        try:
            self.wfile.write(data_bytes)
        except (BrokenPipeError, ConnectionAbortedError, OSError):
            # client disconnected; nothing to do
            pass

    def _write_json(self, obj, status=200):
        """Helper to write JSON response and handle client disconnects gracefully."""
        try:
            # set headers first
            self._set_headers(status=status)
        except Exception:
            # if headers fail, continue and try to write body
            pass
        try:
            b = json.dumps(obj, ensure_ascii=False).encode('utf-8')
            self._safe_write(b)
        except Exception:
            # swallow any errors writing response
            pass

    def do_OPTIONS(self):
        self._set_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        # reload CSV if changed
        load_csv()
        # parse optional sources parameter (comma-separated filenames in DATA_DIR)
        sources_s = qs.get('sources', [None])[0]
        sources_list = [s for s in (sources_s.split(',') if sources_s else []) if s]
        if path == '/api/summary':
            if sources_list:
                rows = read_rows_from_sources(sources_list)
                resp = get_summary(rows_override=rows)
            else:
                resp = get_summary()
            self._write_json(resp)
            return
        if path == '/api/last10':
            s = get_summary()
            # Recompute last10 specifically to include titles even if date parsing failed earlier
            if sources_list:
                rows = read_rows_from_sources(sources_list)
            else:
                load_csv()
                with _lock:
                    rows = _cache['rows']

            # try to find date emp key and title/name
            keys = list(rows[0].keys()) if rows else []
            date_emp_key = None
            title_key = None
            name_key = None
            for k in keys:
                kl = k.lower()
                if 'empr' in kl and 'data' in kl and date_emp_key is None:
                    date_emp_key = k
                if 'tít' in kl or 'título' in kl or 'titul' in kl:
                    title_key = k
                if 'nome' in kl and 'pessoa' in kl:
                    name_key = k
            last_loans = []
            for r in rows:
                date_raw = r.get(date_emp_key, '') if date_emp_key else ''
                d = try_parse_date(date_raw)
                if d is None:
                    continue
                last_loans.append({'date': d, 'date_raw': date_raw, 'title': r.get(title_key, ''), 'name': r.get(name_key, '')})
            last_loans.sort(key=lambda x: x['date'], reverse=True)
            out = [{'date': x['date'].isoformat(), 'title': x['title'], 'name': x['name']} for x in last_loans[:10]]
            self._write_json(out)
            return

        if path == '/api/sources':
            # list available CSV files in the data directory
            out = list_csv_files()
            self._write_json(out)
            return
        if path == '/api/topworks':
            limit = int(qs.get('limit', ['10'])[0])
            # compute top works
            # choose rows from selected sources if provided, else use cache
            if sources_list:
                rows = read_rows_from_sources(sources_list)
            else:
                load_csv()
                with _lock:
                    rows = _cache['rows']

            # detect title key
            keys = list(rows[0].keys()) if rows else []
            title_key = None
            for k in keys:
                if 'tít' in k.lower() or 'título' in k.lower() or 'titulo' in k.lower():
                    title_key = k
                    break

            counts = {}
            for r in rows:
                title = r.get(title_key, '') if title_key else ''
                if title:
                    counts[title] = counts.get(title, 0) + 1

            # filter out notebook / microcomputador / laptop titles (server-side)
            filtered_counts = {}
            bad_keywords = ('notebook', 'microcomputador', 'laptop')
            for t, c in counts.items():
                tl = (t or '').strip().lower()
                if any(k in tl for k in bad_keywords):
                    continue
                filtered_counts[t] = c

            top = sorted(filtered_counts.items(), key=lambda x: x[1], reverse=True)[:limit]
            out = [{'title': t, 'count': c} for t, c in top]
            self._write_json(out)
            return

        if path == '/api/topborrowers':
            # return top borrowers by count, param: limit
            limit = int(qs.get('limit', ['10'])[0])
            if sources_list:
                rows = read_rows_from_sources(sources_list)
            else:
                load_csv()
                with _lock:
                    rows = _cache['rows']
            # detect name key
            keys = list(rows[0].keys()) if rows else []
            name_key = None
            for k in keys:
                if 'nome' in k.lower() and 'pessoa' in k.lower():
                    name_key = k
                    break
            counts = {}
            for r in rows:
                name = (r.get(name_key, '') or '').strip() if name_key else ''
                if not name:
                    continue
                counts[name] = counts.get(name, 0) + 1
            top = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:limit]
            out = [{'name': t, 'count': c} for t, c in top]
            self._write_json(out)
            return

        if path == '/api/timeseries':
            # params: start, end (ISO date), freq=day|month, segment=none|gender|age
            freq = qs.get('freq', ['day'])[0]
            segment = qs.get('segment', [None])[0]
            start_s = qs.get('start', [None])[0]
            end_s = qs.get('end', [None])[0]

            def parse_qdate(s):
                if not s:
                    return None
                try:
                    # try ISO
                    return datetime.fromisoformat(s)
                except Exception:
                    return try_parse_date(s)

            start = parse_qdate(start_s)
            end = parse_qdate(end_s)

            # detect keys
            # choose rows from selected sources if provided, else use cache
            if sources_list:
                rows = read_rows_from_sources(sources_list)
            else:
                with _lock:
                    rows = _cache['rows']
            keys = list(rows[0].keys()) if rows else []
            date_key = None
            gender_key = None
            age_key = None
            for k in keys:
                kl = k.lower()
                if ('empr' in kl and 'data' in kl) or ('data' in kl and 'empr' in kl) or ('data de empréstimo' in kl):
                    if date_key is None:
                        date_key = k
                if 'gênero' in kl or 'genero' in kl or kl == 'gênero' or kl == 'genero' or 'sexo' in kl:
                    gender_key = k
                if 'idade' in kl:
                    age_key = k

            out = timeseries_aggregate(rows, date_key, freq=freq, segment=(segment if segment else None), gender_key=gender_key, age_key=age_key, start=start, end=end)

            self._write_json(out)
            return

        if path == '/api/heatmap':
            # params: start,end,segment=none|gender|age
            segment = qs.get('segment', [None])[0]
            start_s = qs.get('start', [None])[0]
            end_s = qs.get('end', [None])[0]

            def parse_qdate(s):
                if not s:
                    return None
                try:
                    return datetime.fromisoformat(s)
                except Exception:
                    return try_parse_date(s)

            start = parse_qdate(start_s)
            end = parse_qdate(end_s)

            # choose rows from selected sources if provided, else use cache
            if sources_list:
                rows = read_rows_from_sources(sources_list)
            else:
                with _lock:
                    rows = _cache['rows']
            keys = list(rows[0].keys()) if rows else []
            date_key = None
            gender_key = None
            age_key = None
            for k in keys:
                kl = k.lower()
                if ('empr' in kl and 'data' in kl) or ('data' in kl and 'empr' in kl) or ('data de empréstimo' in kl):
                    if date_key is None:
                        date_key = k
                if 'gênero' in kl or 'genero' in kl or 'sexo' in kl:
                    gender_key = k
                if 'idade' in kl:
                    age_key = k

            out = heatmap_aggregate(rows, date_key, segment=(segment if segment else None), gender_key=gender_key, age_key=age_key, start=start, end=end)

            self._write_json(out)
            return

        if path == '/api/stats':
            if sources_list:
                rows = read_rows_from_sources(sources_list)
            else:
                load_csv()
                with _lock:
                    rows = _cache['rows']
            out = compute_basic_stats(rows)
            self._set_headers()
            self.wfile.write(json.dumps(out, ensure_ascii=False).encode('utf-8'))
            return

        # default: explain
        if path == '/' or path == '/index.html':
            try:
                self._set_headers(content_type='text/plain')
                msg = 'Python CSV analytics backend. Endpoints: /api/summary /api/last10 /api/topworks'
                self._safe_write(msg.encode('utf-8'))
            except Exception:
                pass
            return

        self.send_error(404, 'Not Found')


def run(server_class=ThreadingHTTPServer, handler_class=SimpleHandler, port=8000):
    load_csv()
    server_address = ('', port)
    httpd = server_class(server_address, handler_class)
    print(f'Serving on http://0.0.0.0:{port} - CSV path: {CSV_PATH}')
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('Stopping server...')
        httpd.server_close()


if __name__ == '__main__':
    run()
