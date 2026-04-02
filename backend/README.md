# WLSelect Backend (Python/FastAPI)

这个目录现在是 Python 后端（FastAPI），替代了之前的 Next.js 后端。

- 本地地址：`http://localhost:4000`
- 线上域名：`api.select.wlsa.club`
- 数据存储：`backend/data/store.json`（自动生成，包含种子数据）

## 1. 环境要求

- Python 3.10+
- pip

## 2. 初始化

```bash
cd backend
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

## 3. 启动

```bash
uvicorn main:app --host 0.0.0.0 --port 4000 --reload
```

健康检查：

```bash
curl http://localhost:4000/api/health
```

## 4. 默认测试账号

- 学生：`maya@wlselect.edu` / `Password123!`
- 教师：`reyes@wlselect.edu` / `Password123!`
- 管理员：`admin@wlselect.edu` / `Password123!`

## 5. 生产部署（你的服务器）

1. 把 `backend` 独立成仓库并拉到服务器。
2. 创建虚拟环境并安装依赖：`pip install -r requirements.txt`。
3. 配置 `.env`：
   - `AUTH_SECRET=<强随机字符串>`
   - `FRONTEND_ORIGIN=https://select.wlsa.club`
4. 启动：
   - `uvicorn main:app --host 127.0.0.1 --port 4000`
   - 建议使用 `systemd` 或 `pm2` 托管。
5. Nginx 反代 `api.select.wlsa.club -> 127.0.0.1:4000`。

## 6. 给服务器上的 Codex 的执行清单

1. 读取 `.env` 并检查 `AUTH_SECRET`、`FRONTEND_ORIGIN`。
2. 运行 `pip install -r requirements.txt`。
3. 启动 `uvicorn main:app --host 127.0.0.1 --port 4000`。
4. 用 `curl http://127.0.0.1:4000/api/health` 验证。
5. 反代后验证 `https://api.select.wlsa.club/api/health`。
