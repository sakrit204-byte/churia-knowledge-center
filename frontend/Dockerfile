FROM node:18-alpine

WORKDIR /workspace

# Install dependencies first for better caching
COPY package*.json ./
RUN npm install

# Copy application source code
COPY . .

# Expose port and start Next.js dev server
EXPOSE 3000
CMD ["npm", "run", "dev"]
