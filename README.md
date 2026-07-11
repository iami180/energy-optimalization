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
- `POST /api/household/analyze` — valós lakossági éves/havi energiaköltség a kedvezményes kerettel, valamint készenléti, elektromos fűtési és bojler-megtakarítási becslések
- `POST /api/decisions/day-ahead` — **előrejelzés** (Open-Meteo 24h külső hő + teszt árprofil) → **döntés** (ugyanaz a hő + szabályalapú optimalizáló, mint a szimuláció); válaszban `forecast_note` és `decision_summary`
- `GET /api/prices/monitor-status` — spot árfigyelő állapot (forrás, cache, utolsó hiba)
- `GET /api/prices/live-profile` — élő **Energy-Charts HU** day-ahead óránkénti árak (Ft/kWh), API-kulcs nélkül. A 15 perces adatokat óránként átlagolja.
- Árfolyam: `EUR_HUF_RATE` környezeti változó, alapértéke `400`. Átváltás: EUR/MWh × Ft/EUR ÷ 1000.
- Opcionális fallback: ha `ENTSOE_SECURITY_TOKEN` be van állítva, Energy-Charts hiba esetén az ENTSO-E API-t próbálja.
- `POST` törzsben `use_live_spot_prices: true` (day-ahead + áram optimalizáló): Energy-Charts; hiba esetén `test_prices.json` fallback + szöveges jelzés.

## Lakossági költségmodell

A dashboard alapértelmezésben normál A1 lakossági tarifával számol. Ennél az egységár nem változik óránként, ezért a készülékek más időpontra tolása önmagában nem jelent pénzügyi megtakarítást. A számlán szereplő kedvezményes és keret feletti Ft/kWh ár kézzel megadható; az éves kedvezményes keret alapértéke 2523 kWh.

Az Energy-Charts spot adat külön piaci adatforrásként megmaradt az API-ban, de a lakossági dashboard nem kezeli fizetendő fogyasztói árként. A megtakarítási becslések minden esetben feltüntetik a használt feltételezést, és nem tartalmazzák az alapdíjat vagy egyedi szerződéses tételeket.

A háztartási audit kizárólag műszakilag mérhető otthoni területekre koncentrál:

- villamosenergia-fogyasztás és a kedvezményes keret;
- elektromos fűtés és időjárásfüggő beállítás;
- villanybojler és melegvíz-veszteség;
- hidegvíz-fogyasztás, zuhanyidő és vízdíj;
- opcionális napelemes termelés, önfogyasztás és megtérülés.

Külső, kulcs nélküli adatok: Open-Meteo 7 napos időjárás és European Commission JRC PVGIS napelemes éves hozam. Ha valamelyik külső szolgáltatás nem elérhető, a számlaalapú audit tovább működik; PVGIS esetén jelölt konzervatív fallback becslést használ.

## Architektúra

- **Service réteg**: `ThermalModelService`, `SimulationService`, `OptimizerService`, `WeatherService`, `PriceService`
- **Strategy**: `HeatingController` → `SimulationHeatingController`, később `ShellyHeatingController`, `RaspberryHeatingController` (stub)
- **Modellek**: `House`, `WeatherPoint` / `WeatherProfile`, `PricePoint` / `PriceProfile`

## Tesztek

```bash
pytest
```
# energy-optimalization
