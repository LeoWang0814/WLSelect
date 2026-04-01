# WLSelect Frontend

独立前端仓库，部署目标：`select.wlsa.club`（Vercel）。

## 核心说明

- 前端会把所有 `/api/*` 请求通过 Next.js rewrite 转发到后端。
- 通过环境变量 `NEXT_PUBLIC_API_BASE_URL` 指定后端地址：
  - 本地开发：`http://localhost:4000`
  - 生产环境：`https://api.select.wlsa.club`

## 本地开发

1. 安装依赖：
   - `npm install`
2. 配置环境变量：
   - `cp .env.example .env.local`（Windows PowerShell: `Copy-Item .env.example .env.local`）
3. 启动前端（默认 `http://localhost:3000`）：
   - `npm run dev`

## Vercel 部署

1. 将 `frontend` 目录作为独立仓库推到 GitHub。
2. 在 Vercel 导入该仓库。
3. 设置环境变量：
   - `NEXT_PUBLIC_API_BASE_URL=https://api.select.wlsa.club`
4. 部署后访问：
   - `https://select.wlsa.club`

## 与后端联调

- 本地：前端 `3000` + 后端 `4000`
- 前端代码继续使用相对路径（如 `/api/bootstrap`），无需改业务 fetch 代码。
