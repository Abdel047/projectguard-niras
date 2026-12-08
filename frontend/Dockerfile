# Build med Node, server statiske filer med nginx som almindelig bruger (port 8080, ikke root).
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.29-alpine
# Skabelon: API_UPSTREAM indsættes ved opstart (envsubst), så samme image virker i compose og i Azure Container Apps
ENV API_UPSTREAM=http://api:8000
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
