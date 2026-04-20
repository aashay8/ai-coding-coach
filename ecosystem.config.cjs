// PM2 process manifest for local dev.
//
// Prereqs before `pm2 start`:
//   1. `conda activate coding_coach`  (poetry + python resolve from this env)
//   2. `make up`                      (postgres + redis in docker compose)
//   3. `make migrate`                 (first time only)
//   4. `cd frontend && npm install`   (first time only)
//
// Usage:
//   pm2 start ecosystem.config.cjs         # boot both apps
//   pm2 status                             # see what's running
//   pm2 logs                               # tail combined logs
//   pm2 logs codecoach-backend             # tail just one
//   pm2 restart codecoach-backend          # restart one
//   pm2 stop all && pm2 delete all         # tear down
//
// Notes:
// - `interpreter: "none"` makes PM2 exec the command directly instead of
//   piping it through Node. Required for non-JS scripts (poetry, npm).
// - Uvicorn's --reload and Vite's HMR handle file watching themselves, so
//   PM2's own watch option is intentionally off — double-watching causes
//   restart storms.
// - Logs land in ~/.pm2/logs by default. `pm2 logs --lines 200` is usually
//   enough for debugging.

module.exports = {
  apps: [
    {
      name: "codecoach-backend",
      cwd: "./backend",
      script: "poetry",
      args: "run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload",
      interpreter: "none",
      env: {
        PYTHONUNBUFFERED: "1",
      },
      max_restarts: 5,
      min_uptime: "5s",
    },
    {
      name: "codecoach-frontend",
      cwd: "./frontend",
      script: "npm",
      args: "run dev",
      interpreter: "none",
      max_restarts: 5,
      min_uptime: "5s",
    },
  ],
};
