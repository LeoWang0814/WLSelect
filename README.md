# WLSelect Monorepo

当前工作区已整理为清晰的前后端分离结构：

- `frontend/`：前端项目（部署到 `select.wlsa.club` / Vercel）
- `backend/`：后端项目（部署到 `api.select.wlsa.club` / 服务器）

## 本地联调

1. 启动后端：
   - `cd backend`
   - `npm install`
   - `npm run db:up`
   - `npm run db:generate`
   - `npm run db:push`
   - `npm run seed`
   - `npm run dev`

2. 启动前端（新终端）：
   - `cd frontend`
   - `npm install`
   - `npm run dev`

3. 访问：
   - 前端：`http://localhost:3000`
   - 后端健康检查：`http://localhost:4000/api/health`
