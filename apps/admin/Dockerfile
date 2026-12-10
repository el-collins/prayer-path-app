# Build context must be the repository root (npm workspaces monorepo):
#   docker build -f apps/admin/Dockerfile .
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
# Copy the whole deps image, not just /repo/node_modules: npm nests a
# workspace-local node_modules (e.g. apps/admin/node_modules/tailwindcss)
# whenever a workspace's dependency version conflicts with what's hoisted
# to the root, and a root-only copy silently drops those nested copies.
COPY --from=deps /repo ./
COPY . .
RUN npm run build --workspace @prayerpath/admin

# next.config.ts sets output:"standalone"; the traced bundle under
# .next/standalone is self-contained (transpilePackages inlines the
# @prayerpath/* workspace packages, so their source is not needed here).
# .next/static and public are not traced and must be copied separately.
FROM node:24-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -S nextjs && adduser -S nextjs -G nextjs
COPY --from=builder /repo/apps/admin/.next/standalone ./
COPY --from=builder /repo/apps/admin/.next/static ./apps/admin/.next/static
COPY --from=builder /repo/apps/admin/public ./apps/admin/public
USER nextjs
WORKDIR /app/apps/admin
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD ["node", "-e", "require('http').get('http://127.0.0.1:3000/api/health', r => process.exit(r.statusCode === 200 ? 0 : 1)).on('error', () => process.exit(1))"]
CMD ["node", "server.js"]
