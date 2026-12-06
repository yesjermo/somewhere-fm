FROM node:22-slim AS build
WORKDIR /repo
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
COPY packages/design-system packages/design-system
COPY packages/shared-types packages/shared-types
COPY apps/web/package.json apps/web/package-lock.json apps/web/
RUN npm --prefix apps/web ci
COPY apps/web apps/web
RUN npm --prefix apps/web run build

FROM node:22-slim
WORKDIR /repo
COPY --from=build /repo /repo
EXPOSE 3000
CMD ["npm", "--prefix", "apps/web", "run", "start"]
