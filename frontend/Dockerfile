FROM node:20-slim

WORKDIR /app

# Environment variables for backend proxy
ENV BACKEND_URL=http://backend:8343
ENV PROTOCOL_HEADER=x-forwarded-proto
ENV HOST_HEADER=x-forwarded-host

# Install dependencies
COPY package.json package-lock.json* ./
RUN npm install

# Copy source
COPY . .

# Build the application
RUN npx svelte-kit sync && npm run build

# Expose port
EXPOSE 5173

# Run the application
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
