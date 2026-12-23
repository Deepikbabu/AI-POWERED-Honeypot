# TN Cyber Crime Wing – Honeypot officer console (web UI)

The officer screens for the hackathon project **"Agentic AI-Powered Interactive Honeypots for Cybercrime Suspect Identification and Profiling"**.

> **All data in this UI is synthetic demo data.** Phone numbers use `+91 90000…`, UPI IDs start with `syn`, websites end in `.example`. No real case data is in this repository.

![Dashboard](docs/screenshots/1-dashboard.png)

## Pages

| Menu item | Address | What it does |
|---|---|---|
| Home | `#/` | Active chats (date filter + case-number search), notifications with filters, approvals in plain words, cases-by-district pie chart (press a district), header search for a phone or UPI ID |
| Cases | `#/cases/new` | Register a new case step by step: 1 case details and evidence (SHA-256 on upload) → 2 suspect details read from the evidence → 3 check against existing records → 4 plan the chat (type of fraud, tick the accounts) → 5 Inspector approves |
| Chats with suspects | `#/chats` | Platform dropdown, search across all chats, chat bubbles, "Who replies" switch per chat (AI / I approve / I reply myself), stop chat with reason, details found, "Not delivered" log |
| Matches with past complaints | `#/links` | Three kinds of links: past records (with search), live new chats and complaints, websites. "How are records matched?" table. Officer marks Correct / Not correct → Inspector approves → added to the report with evidence fingerprints |
| Reports | `#/reports` | Choose PDF / Word / CSV, search a case number and the report fills itself, Download button, download history with date and format filters |

On every page: English / தமிழ் switch, text size A- A A+, and the new-message pop-up (closing it keeps it closed on every page).

## Run it on your computer

You need **Node.js 18 or newer** (20 LTS recommended). Check with `node -v`.

```bash
npm install        # first time only
npm run dev        # starts the app
```

Open **http://localhost:5173** in the browser. Changes to the code show up straight away.

Other commands:

```bash
npm run build      # makes the final files in dist/
npm run preview    # serves dist/ on http://localhost:4173 to check the build
```

## Push to GitHub

If this is its own repository:

```bash
git init
git add .
git commit -m "Officer console UI (synthetic demo data)"
git branch -M main
git remote add origin https://github.com/<your-account>/<your-repo>.git
git push -u origin main
```

If you are adding it to the existing project repository, copy this whole folder in as `web/` (next to the Python code), then `git add web` and commit. `node_modules/` and `dist/` are ignored by `.gitignore`, so they are never pushed.

## Folder layout

```
index.html                 page shell
vite.config.js             dev server (port 5173, /api goes to FastAPI on :8000)
public/favicon.svg
src/
  main.jsx                 starts React, loads fonts and styles
  App.jsx                  page addresses (routes)
  app/
    AppContext.jsx         language, text size, pop-up; labels shared by all pages
    api.js                 where calls to the FastAPI backend go
    download.js            real CSV / Word / PDF downloads on the Reports page
    util.js
  components/
    Layout.jsx             header, menu, footer, new-message pop-up
  pages/
    Dashboard.jsx          Home
    NewCase.jsx            Register a new case
    Chats.jsx              Chats with suspects
    Links.jsx              Matches with past complaints
    Reports.jsx            Reports
  styles/
    base.css               shared government-portal styles (+ print rules for PDF)
    pages.css              styles used by one page only
docs/screenshots/          pictures used in this README
```

### How a page file is organised

Each file in `src/pages/` has three parts:

1. `INITIAL_STATE` – what the page starts with (selected tab, filters, ticks…).
2. `pageValues(s, setState, t)` – the demo data and everything the page shows, worked out from the state `s`. `t('English', 'தமிழ்')` picks the label for the chosen language.
3. The component – the page layout. It reads everything from `v`.

## Connecting the backend

- During development, any request to `/api/...` is passed to `http://localhost:8000` (see `vite.config.js`). Start FastAPI on port 8000.
- `src/app/api.js` has a small `api()` helper and the engagement endpoints from the case-intake spec.
- To use real data on a page, load it in a `useEffect` and put it in the page state in place of the demo constant inside `pageValues()`.
- To serve the built UI from FastAPI (one server, works offline):

```python
from fastapi.staticfiles import StaticFiles
app.mount("/", StaticFiles(directory="web/dist", html=True), name="ui")  # mount after the /api routes
```

The app uses `#/` addresses, so no extra server routing is needed.

## Works offline

No CDN. The Noto Sans and Noto Sans Tamil fonts are installed with npm and bundled into `dist/`, so the console runs on station PCs without internet.

## Downloads on the Reports page

- **CSV** – a real `.csv` file (opens in Excel, Tamil text and ₹ shown correctly).
- **Word** – a `.doc` file of the report that Word opens; use *Save as* for `.docx`.
- **PDF** – opens the print window with only the report; choose *Save as PDF*.

Every download is added to the history list. Writing it to the audit log is a backend job.

## Rules kept in the screens

- A link between records is called a **lead**, never "same person".
- Details are labelled **Written by them**, **They claim** or **AI's guess**.
- The AI's rules ("The AI will never…") are shown on every chat plan and cannot be switched off.
- Every message and file shows or keeps its **SHA-256** fingerprint.

## Not built yet

- Login and roles. The Inspector's approval screens are shown inside the same pages (yellow "This is what Inspector M. Senthil sees" note) so the full flow can be demonstrated.
- Real data from the API (all pages use synthetic data for now).
- The official emblem: the header shows a placeholder box. Add the approved image only with permission.
- Who approves what (Inspector / SP) is assumed and must be confirmed with the Cyber Crime Wing.
