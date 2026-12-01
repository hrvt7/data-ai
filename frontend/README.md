# CRI – webes felület

Next.js 16 + React + TypeScript + Tailwind. A Python-motor (`../src/cri`) kimenetét jeleníti meg; üzleti számítást nem végez.

Részletek: [`../docs/frontend-architecture.md`](../docs/frontend-architecture.md) · döntés: [`ADR 0012`](../docs/adr/0012-frontend-vercel-demo-adapter.md).

```bash
npm install
npm run dev        # http://localhost:3000
npm test           # vitest
npm run lint && npm run typecheck && npm run build
```

Demóadat frissítése (a repó gyökeréből): `uv run cri frontend-demo --out frontend/src/data/demo`

Vercel: Root Directory = `frontend`, preset Next.js, alapértelmezett build.

> Az `AGENTS.md` a Next.js saját útmutatója kódoló ügynököknek (a telepített verzió dokumentációjára mutat).
