FROM node:22-alpine
WORKDIR /app
ARG NEXT_PUBLIC_WS_URL=ws://localhost:8000/ws
ENV NEXT_PUBLIC_WS_URL=${NEXT_PUBLIC_WS_URL}
COPY package*.json ./
RUN npm ci
COPY . .
RUN chown -R node:node /app
USER node
ENV NEXT_TELEMETRY_DISABLED=1
ENV API_URL=http://api:8000
RUN npm run build
EXPOSE 3000
CMD ["npm", "run", "start"]
