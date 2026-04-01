# WLSelect Backend

独立后端仓库，提供 `api.select.wlsa.club` 的全部 API（Next.js App Router Route Handlers + Prisma + NextAuth）。

## 1. 运行前提

- Node.js 20+
- npm 10+
- PostgreSQL（本地开发可直接用 `docker-compose.yml`）

## 2. 环境变量

1. 复制环境变量文件：
   - `cp .env.example .env`（Windows PowerShell: `Copy-Item .env.example .env`）
2. 必填项：
   - `DATABASE_URL`
   - `AUTH_SECRET`
   - `AUTH_TRUST_HOST=true`
   - `FRONTEND_ORIGIN=https://select.wlsa.club`

## 3. 本地开发

1. 安装依赖：
   - `npm install`
2. 启动数据库：
   - `npm run db:up`
3. 初始化 Prisma：
   - `npm run db:generate`
   - `npm run db:push`
4. 导入种子数据：
   - `npm run seed`
5. 启动服务（默认 `http://localhost:4000`）：
   - `npm run dev`
6. 健康检查：
   - `GET /api/health`

## 4. 生产部署（Linux 服务器）

### 4.1 DNS

- 你的 `A` 记录应指向服务器公网 IP：
  - `api.select.wlsa.club -> <YOUR_SERVER_IP>`

### 4.2 构建与启动

1. 拉代码并进入目录。
2. `npm install`
3. `npm run db:generate`
4. `npm run db:push`
5. `npm run build`
6. `npm run start`（监听 `4000` 端口）

建议用 `pm2` 或 `systemd` 托管进程，避免 SSH 断开后服务退出。

### 4.3 Nginx 反向代理（示例）

```nginx
server {
    listen 80;
    server_name api.select.wlsa.club;

    location / {
        proxy_pass http://127.0.0.1:4000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

配置完成后建议接入 HTTPS（Let's Encrypt）。

## 5. 给服务器上的 Codex 的执行清单

1. 读取 `.env` 并检查 `DATABASE_URL` 是否可连接。
2. 运行：
   - `npm install`
   - `npm run db:generate`
   - `npm run db:push`
   - `npm run build`
3. 启动：
   - `npm run start`
4. 验证：
   - `curl http://127.0.0.1:4000/api/health`
   - 反代后再验证 `https://api.select.wlsa.club/api/health`
