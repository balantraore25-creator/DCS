# DCS Acceptance Module (FARM Stack)

## Démarrage
```bash
docker compose up --build -d
docker compose exec backend python -m app.seed   # données de démo
# UI : http://localhost:5173   API : http://localhost:8000/docs
```
## Dev local
- Backend : `cd backend && pip install -r requirements.txt && uvicorn main:app --reload` (MongoDB en replica set `rs0`)
- Frontend : `cd frontend && npm install && npm run dev`
- Tests : `cd backend && PYTHONPATH=. pytest`

## Notes
- `SABRE_MOCK=true` simule l'hôte central ; brancher le vrai contrat dans `core/sabre_client.py`.
- `iata_parser.py` : BCBP/BSM/LDM/PECTAB simplifiés – à valider contre les PECTAB et standards IATA de votre compagnie.
- Le pont CUPPS attend un démon local sur `ws://localhost:9001/cupps` (messages `{"type":"MRZ","data":{...}}` en entrée, `{"type":"PRINT_ATB","payload":"..."}` en sortie).
- Change Streams MongoDB ⇒ replica set obligatoire (géré dans docker-compose).

## Tests d'intégration
Stack lancée (`docker compose up -d`), puis :
```bash
cd backend && pip install -r requirements.txt && pytest -v
```
Variables : `API_URL` (défaut http://localhost:8000), `TEST_MONGO_URI` (défaut `mongodb://localhost:27017/?directConnection=true`).
Les tests réinitialisent le vol de démo avant chaque cas et sont ignorés (skip) si la stack n'est pas joignable.
