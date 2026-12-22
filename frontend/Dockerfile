
FROM node:24-alpine AS build
WORKDIR /work/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
COPY assets/SOVA_LOGO.jpg /work/assets/SOVA_LOGO.jpg
RUN npm run build

FROM nginx:1.28-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /work/frontend/dist /usr/share/nginx/html
