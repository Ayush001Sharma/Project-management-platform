# Frontend image: build the Vite app, then serve it with nginx (which also proxies /api).

# ---- build stage -------------------------------------------------------------------
FROM node:22-alpine AS build
WORKDIR /app

# Install exactly what package-lock.json specifies; cached until the lockfile changes.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# The browser calls the API on the same origin; nginx forwards /api to the backend.
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

# ---- runtime stage -----------------------------------------------------------------
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
