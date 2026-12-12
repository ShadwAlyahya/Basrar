# Basrar web app (static build served by nginx). Build:
#   docker build -t basrar-web --build-arg VITE_API_URL=https://api.example.com ./frontend      (UNTESTED here: no Docker daemon was available)
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_API_URL
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
