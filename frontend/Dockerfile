FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS build
WORKDIR /ui
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY index.html tsconfig.json vite.config.ts ./
COPY src src
RUN npm test && npm run build
FROM nginx:alpine@sha256:25a0ee122bb000ec1286aa01f6dd34c8e01fb1a2c730e723398c513093cdc2c8
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /ui/dist /usr/share/nginx/html
RUN sed -i '/^pid/d; /^user/d' /etc/nginx/nginx.conf && chown -R nginx /var/cache/nginx
USER nginx
ENTRYPOINT ["nginx","-g","daemon off; pid /tmp/nginx.pid;"]
