FROM node:20-slim

WORKDIR /app

# Environment variables for backend proxy
ENV BACKEND_URL=http://backend:8343
ENV PROTOCOL_HEADER=x-forwarded-proto
ENV HOST_HEADER=x-forwarded-host

# Install dependencies
COPY package.json package-lock.json* ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci

# Copy source
COPY . .

# Sync SvelteKit types/routes (container runs dev server)
RUN npx svelte-kit sync

# Expose port
EXPOSE 5173

# Run the application
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
