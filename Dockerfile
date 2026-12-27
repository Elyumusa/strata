FROM node:24-slim AS web
WORKDIR /web
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py mapping.py rules.py spatial.py usgs.csv demo.csv ./
COPY --from=web /web/dist dist
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8765"]
