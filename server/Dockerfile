# Build context: the project folder
FROM node:22-slim AS build
WORKDIR /srv
COPY package.json package-lock.json ./
COPY server/package.json server/
COPY web/package.json web/
RUN npm ci
COPY web web
RUN npm run build && npm prune --omit=dev

FROM node:22-slim
WORKDIR /srv
ENV NODE_ENV=production
COPY --from=build /srv/node_modules node_modules
COPY --from=build /srv/web/dist web/dist
COPY package.json ./
COPY server server
USER node
CMD ["node", "server/src/index.js"]
