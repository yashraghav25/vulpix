FROM node:18-slim

# Install sqlite3 dependencies
RUN apt-get update && apt-get install -y \
    python3 \
    make \
    g++ \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY package*.json ./

RUN npm install

COPY . .

# Ensure the data directory exists for SQLite
RUN mkdir -p /app/data

EXPOSE 3000

# Run migrations and start the server
CMD ["sh", "-c", "npm run migrate && npm start"]
