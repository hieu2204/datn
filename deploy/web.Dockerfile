# Dựng từ thư mục gốc của kho mã, xem docker-compose.prod.yml.
FROM node:24.22.0-trixie-slim AS build
WORKDIR /srv/web
ENV NEXT_TELEMETRY_DISABLED=1
COPY apps/web/package.json apps/web/package-lock.json apps/web/.npmrc ./
RUN npm ci
COPY apps/web ./
# Next ghi cứng hai giá trị này lúc build: đổi tên miền thì phải build lại.
ARG API_INTERNAL_URL=http://api:8010
ARG WEB_ORIGIN
ENV API_INTERNAL_URL=$API_INTERNAL_URL WEB_ORIGIN=$WEB_ORIGIN
RUN test -n "$WEB_ORIGIN" && npm run build && npm prune --omit=dev && rm -rf .next/cache

FROM node:24.22.0-trixie-slim
WORKDIR /srv/web
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
# Next ghi bộ nhớ đệm ảnh vào .next nên người chạy phải sở hữu thư mục này.
COPY --from=build --chown=node:node /srv/web/.next ./.next
COPY --from=build /srv/web/node_modules ./node_modules
COPY --from=build /srv/web/public ./public
COPY --from=build /srv/web/package.json /srv/web/next.config.ts /srv/web/tsconfig.json ./
USER node
EXPOSE 3100
CMD ["node", "node_modules/next/dist/bin/next", "start", "-H", "0.0.0.0", "-p", "3100"]
