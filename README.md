# DishFlow

An allergy-aware restaurant app. Customers see exactly what is in every dish and which ones are safe for their allergies. Owners manage the menu and their team. Table QR ordering, a staff order board and payments are being built next.

> **Status: work in progress.** The checklist below shows what works today and what is planned.

## Three areas, one application

| Who | How they get in | What they see |
|---|---|---|
| **Customer** | Opens the menu page (table QR codes are coming) | Menu with photos, allergy picker, ingredient transparency |
| **Staff** | Logs in with an account the owner created | Staff page (live order board is coming) |
| **Owner** | Logs in | Menu management, staff accounts, password resets |

Each role only gets its own pages. The server enforces this, not just the screen.

## What works today

- [x] Customer menu with dish photos, an allergy picker and a "What's inside" list for every dish
- [x] Allergy check: each dish is **safe**, **can be modified**, **not suitable**, or **ask staff** (covered by unit tests)
- [x] Owner dashboard: ingredients with allergen tags, dishes with removable ingredients, substitutes and photos
- [x] Login with owner and staff roles, staff account management, password reset
- [ ] Tables with secret QR codes (in progress)
- [ ] Customer ordering, bills per table and staff taking orders
- [ ] Staff live order board (New, Preparing, Ready, Served)
- [ ] Payments: owner's UPI QR, "I have paid" request, staff confirmation, table payment board
- [ ] Customer feedback form and an owner feedback page
- [ ] Owner analytics, earnings target and revenue forecast
- [ ] AI features: food assistant, allergy-note parser, feedback analysis

## How the allergy check works

- Each ingredient is tagged with the allergens it contains.
- For each dish, the restaurant marks every ingredient as removable or not, with an optional substitute.
- For a customer's allergy list, a dish becomes:
  - **Safe**: no flagged ingredient
  - **Can be modified**: flagged ingredients can be removed or swapped for a safe substitute
  - **Not suitable**: a flagged ingredient is essential to the dish
  - **Ask staff**: the dish has no ingredient data
- Custom allergies (for example "brinjal") are matched against ingredient names. Anything that matches no known ingredient is shown as "cannot verify", never as safe.

**Safety design:** these decisions use plain, tested rules over restaurant-entered data. AI is never used to decide whether food is safe.

## Security notes

- Passwords are stored as bcrypt hashes and can never be viewed.
- Logins use signed tokens that expire after 12 hours.
- Owner-only endpoints are protected on the server.
- The secret key lives in a local `.env` file that is not committed.
- Payments are planned to go straight from the customer's UPI app to the owner's account. The app never handles money.

## Tech stack

- **Backend:** Python, FastAPI, SQLAlchemy, SQLite
- **Frontend:** React, TypeScript, Vite, React Router
- **Tests:** pytest

## Run it locally (Windows)

Backend:

```
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -c "import secrets; print('SECRET_KEY=' + secrets.token_hex(32))" > .env
python -m app.seed
uvicorn app.main:app --reload
```

Frontend, in a second terminal:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The first time you open http://localhost:5173/login you will be asked to create the owner account. API docs are at http://127.0.0.1:8000/docs.

## Run the tests

```
cd backend
python -m pytest -q
```


## Screenshots

### Customer menu

![Customer menu](docs/customer-menu.png)

### Owner dashboard

![Owner dashboard](docs/owner-dashboard.png)

<!--
![Staff page](docs/staff-page.png)
-->

## Disclaimer

This is a portfolio project. Allergen information is only as accurate as the data a restaurant enters, and people with severe allergies should always confirm with staff.