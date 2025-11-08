# Dashboard Biblioteca — local

Arquivos criados:
- `backend/server.py` — backend Python (stdlib) que carrega `Relatorio_Emprestimos_SegundoSemestre2024.csv` e expõe APIs JSON.
- `frontend/` — frontend Node.js (Express) servindo arquivos estáticos em `frontend/public` com um dashboard que consome o backend.

Como usar (Windows PowerShell):

1) Rodar o backend (porta 8000):

```powershell
python .\backend\server.py
```

2) Abrir outro terminal e rodar o frontend (porta 3000):

```powershell
cd .\frontend
npm install
npm start
```

3) Abrir no navegador:
- Frontend: http://localhost:3000
- Backend (APIs): http://localhost:8000/api/summary , /api/last10 , /api/topworks
 - Backend (APIs): http://localhost:8000/api/summary , /api/last10 , /api/topworks
 - Novos endpoints:
	 - `/api/timeseries` — séries agregadas (params: freq=day|month, segment=gender|age)
	 - `/api/heatmap` — heatmap por dia da semana × hora (params: segment=gender|age)
	 - `/api/stats` — estatísticas básicas (duração média/mediana, percentuais, distribuição por gênero/idade)

Documentação adicional e trechos de análise em `docs/analysis_snippets.md` (exemplos em pandas para reproduzir as agregações localmente).

Observações:
- O backend recarrega o CSV sempre que o arquivo mudar (verifica mtime).
- Se o seu Python não for o `python` no PATH, substitua pelo caminho apropriado para o executável Python.
- Se preferir usar FastAPI/Flask e instalar dependências, posso adaptar o backend.

Próximos passos sugeridos (opcionais):
- Melhorar tratamento de datas e normalização de títulos/nomes (remoção de espaços, acentos se necessário).
- Adicionar opções de filtro por período / biblioteca / categoria.
- Empacotar frontend com um framework (React) para UX melhor.
