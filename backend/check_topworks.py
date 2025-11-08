import csv, collections, os
CSV = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Relatorio_Emprestimos_SegundoSemestre2024.csv'))
counts = collections.Counter()
with open(CSV, 'r', encoding='utf-8', errors='replace') as f:
    reader = csv.DictReader(f, delimiter=';')
    # find title column
    title_col = None
    for col in reader.fieldnames:
        if 'tít' in col.lower() or 'título' in col.lower() or 'titulo' in col.lower():
            title_col = col
            break
    for r in reader:
        t = r.get(title_col, '').strip()
        if t:
            counts[t] += 1
print('Top 15 overall:')
for t,c in counts.most_common(15):
    print(c, '-', t)

bad = ('notebook','microcomputador','laptop')
print('\nTop 15 after filtering notebooks:')
filtered = [(t,c) for t,c in counts.items() if not any(k in (t or '').lower() for k in bad)]
filtered_sorted = sorted(filtered, key=lambda x: x[1], reverse=True)[:15]
for t,c in filtered_sorted:
    print(c, '-', t)
