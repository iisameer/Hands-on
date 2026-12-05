# NetPulse dashboard

This React + TypeScript + Vite app fetches the device inventory from the H5 FastAPI backend. It does not contain a local copy of the demo dataset.

## Run

Start FastAPI from the H6 project root on port 8005, then run:

```bash
npm install
npm run dev
```

Vite serves the dashboard at http://127.0.0.1:5173 and proxies `/api/*` to FastAPI on port 8005. Production output is generated with `npm run build`.
