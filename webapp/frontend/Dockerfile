FROM node:24-slim AS build

WORKDIR /app

# nuxt.config.ts is needed by the postinstall `nuxt prepare`.
COPY package.json package-lock.json nuxt.config.ts ./
RUN --mount=type=cache,target=/root/.npm npm ci

# .env is part of the context on purpose: nuxt.config.ts reads BASE_URL and
# ADMIN_URL from it at build time. It stays in this stage only.
COPY . .
RUN npm run build

FROM node:24-slim

WORKDIR /app

# Nuxt's .output is self-contained (bundles its own server dependencies).
COPY --from=build /app/.output .output

EXPOSE 3000

ENV NUXT_APP_BASE_URL="/autokmdb/"

CMD ["node", ".output/server/index.mjs"]
