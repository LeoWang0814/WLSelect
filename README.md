# WLSelect Monorepo

当前仓库结构：

- `frontend/`：Next.js 前端（部署到 `select.wlsa.club` / Vercel）
- `backend/`：FastAPI 后端（部署到 `api.select.wlsa.club` / 服务器）

## 本地联调

1. 启动后端（Python）

```bash
cd backend
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --host 0.0.0.0 --port 4000 --reload
```

2. 启动前端（新终端）

```bash
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

3. 访问

- 前端：`http://localhost:3000`
- 后端健康检查：`http://localhost:4000/api/health`
