# Home Energy Optimizer

FastAPI alapú 24 órás hőszimuláció rule-based optimalizálóval, Chart.js dashboarddal és Open-Meteo időjárás-forrással.

## Indítás

```bash
cd home-energy-optimizer
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

- API dokumentáció: `http://127.0.0.1:8000/docs`
- Dashboard: `http://127.0.0.1:8000/dashboard/`

## Fő végpontok

- `POST /api/simulations/run` — ház + opcionális időjárás/ár profil (üresen: `data/` teszt JSON)
- `GET /api/weather/test-profile` — statikus teszt időjárás
- `GET /api/weather/open-meteo` — következő 24 óra (alap koordináta: Budapest)
- `GET /api/prices/test-profile` — statikus teszt árak
- `POST /api/electricity/optimize` — tolható fogyasztók (kWh + folyamatos órák) legolcsóbb ablakokra ütemezése, összehasonlítás „18h körüli” naív baseline-nal
- `POST /api/decisions/day-ahead` — **előrejelzés** (Open-Meteo 24h külső hő + teszt árprofil) → **döntés** (ugyanaz a hő + szabályalapú optimalizáló, mint a szimuláció); válaszban `forecast_note` és `decision_summary`
- `GET /api/prices/monitor-status` — spot árfigyelő állapot (forrás, cache, utolsó hiba)
- `GET /api/prices/live-profile` — élő **Energy-Charts HU** day-ahead óránkénti árak (Ft/kWh), API-kulcs nélkül. A 15 perces adatokat óránként átlagolja.
- Árfolyam: `EUR_HUF_RATE` környezeti változó, alapértéke `400`. Átváltás: EUR/MWh × Ft/EUR ÷ 1000.
- Opcionális fallback: ha `ENTSOE_SECURITY_TOKEN` be van állítva, Energy-Charts hiba esetén az ENTSO-E API-t próbálja.
- `POST` törzsben `use_live_spot_prices: true` (day-ahead + áram optimalizáló): Energy-Charts; hiba esetén `test_prices.json` fallback + szöveges jelzés.

## Architektúra

- **Service réteg**: `ThermalModelService`, `SimulationService`, `OptimizerService`, `WeatherService`, `PriceService`
- **Strategy**: `HeatingController` → `SimulationHeatingController`, később `ShellyHeatingController`, `RaspberryHeatingController` (stub)
- **Modellek**: `House`, `WeatherPoint` / `WeatherProfile`, `PricePoint` / `PriceProfile`

## Tesztek

```bash
pytest
```
# energy-optimalization
