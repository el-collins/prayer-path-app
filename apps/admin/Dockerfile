FROM node:24-alpine AS deps
WORKDIR /repo
COPY package.json package-lock.json ./
COPY apps/admin/package.json apps/admin/package.json
COPY apps/mobile/package.json apps/mobile/package.json
COPY packages/api-client/package.json packages/api-client/package.json
COPY packages/auth/package.json packages/auth/package.json
RUN npm ci

FROM node:24-alpine AS builder
WORKDIR /repo
COPY --from=deps /repo ./
COPY . .
RUN npm run build --workspace @prayerpath/admin

FROM node:24-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -S nextjs && adduser -S nextjs -G nextjs
COPY --from=builder --chown=nextjs:nextjs /repo/apps/admin/.next/standalone ./
COPY --from=builder --chown=nextjs:nextjs /repo/apps/admin/.next/static ./apps/admin/.next/static
COPY --from=builder --chown=nextjs:nextjs /repo/apps/admin/public ./apps/admin/public
RUN mkdir -p /app/apps/admin/.next/cache && chown nextjs:nextjs /app/apps/admin/.next/cache
USER nextjs
WORKDIR /app/apps/admin
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD ["node", "-e", "require('http').get('http://127.0.0.1:3000/api/health', r => process.exit(r.statusCode === 200 ? 0 : 1)).on('error', () => process.exit(1))"]
CMD ["node", "server.js"]