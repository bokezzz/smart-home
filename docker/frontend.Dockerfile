# Vite 前端开发镜像（内置 /api 与 /ws 反向代理，通过 VITE_API_TARGET 指向后端容器）
FROM node:20-alpine

WORKDIR /app

COPY frontend/package.json frontend/package-lock.json ./frontend/
RUN cd frontend && npm ci

COPY frontend ./frontend
COPY frontend-library ./frontend-library

EXPOSE 5173

CMD ["npm", "--prefix", "frontend", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]
