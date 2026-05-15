# ── Build stage ──
FROM node:26-slim AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

# Accept build-time env vars for Vite (VITE_* vars are baked in at build)
ARG VITE_API_URL
ENV VITE_API_URL=$VITE_API_URL

COPY . .
RUN npm run build

# ── Production stage ──
FROM node:26-slim

WORKDIR /app

COPY --from=build /app/dist ./dist
COPY --from=build /app/package.json .

# Use vite preview to serve the built app
RUN npm install --omit=dev

EXPOSE 4173

CMD ["npx", "vite", "preview", "--host", "0.0.0.0"]
