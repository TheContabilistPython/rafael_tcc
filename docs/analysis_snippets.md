# Trechos para análise (pandas)

Este documento traz comandos úteis em Python/pandas para reproduzir localmente as agregações que o backend fornece.

Pré-requisitos:
- Python 3.8+
- pandas

Instalação rápida:

```powershell
pip install pandas
```

Exemplo de uso:

```python
import pandas as pd
from datetime import datetime

fn = 'Relatorio_Emprestimos_SegundoSemestre2024.csv'
# arquivo com ; como separador
df = pd.read_csv(fn, sep=';', encoding='utf-8', low_memory=False)
# normalizar nomes de coluna
df.columns = [c.strip() for c in df.columns]

# converter datas (ex.: 'Data de empréstimo')
date_col = next(c for c in df.columns if 'empr' in c.lower() and 'data' in c.lower())
df['date_emp'] = pd.to_datetime(df[date_col], errors='coerce')

# time series diária
ts = df.groupby(df['date_emp'].dt.date).size().rename('count').reset_index()

# time series por gênero
gender_col = next((c for c in df.columns if 'gênero' in c.lower() or 'genero' in c.lower() or 'sexo' in c.lower()), None)
if gender_col is not None:
    ts_gender = df.groupby([df['date_emp'].dt.date, df[gender_col]]).size().unstack(fill_value=0)

# heatmap dia-da-semana x hora
hm = df.copy()
hm['weekday'] = hm['date_emp'].dt.weekday  # 0=Mon
hm['hour'] = hm['date_emp'].dt.hour
heat = hm.pivot_table(index='weekday', columns='hour', values=date_col, aggfunc='count', fill_value=0)

# duração do empréstimo (quando há data de devolução efetiva)
dev_key = next((c for c in df.columns if 'devolução efetiva' in c.lower() or 'dev_efetiva' in c.lower()), None)
if dev_key is not None:
    df['date_dev'] = pd.to_datetime(df[dev_key], errors='coerce')
    df['duration_days'] = (df['date_dev'] - df['date_emp']).dt.total_seconds() / 86400.0
    avg = df['duration_days'].mean()
    median = df['duration_days'].median()

# agrupar por faixa etária (bucket)
if 'Idade' in df.columns:
    bins = [-1,17,24,34,44,54,64,200]
    labels = ['<18','18-24','25-34','35-44','45-54','55-64','65+']
    df['age_bucket'] = pd.cut(df['Idade'].fillna(-1).astype(float), bins=bins, labels=labels)
    age_counts = df['age_bucket'].value_counts().sort_index()

# salvar resultados
ts.to_csv('ts_daily.csv', index=False)
heat.to_csv('heatmap.csv')
```

Sugestões para a monografia:
- Apresentar séries temporais (diária e mensal) junto a regressões simples para capturar tendências.
- Usar o heatmap horário para descrever picos de uso (ex.: horário de pico em finais de tarde ou noite).
- Comparar perfis por gênero e por grupos etários: quais grupos retiram mais obras e em quais horários.
- Calcular distribuição de durações e propor boxplots por categoria/coleção.
- Considerar medidas de desigualdade (Gini/Lorenz) para verificar concentração de empréstimos entre poucas pessoas.

