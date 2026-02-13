module.exports = {
  client: 'pg',
  connection: {
    host: process.env.DB_HOST || 'postgres',
    port: process.env.DB_PORT || 5432,
    user: process.env.DB_USER || 'vulpix',
    password: process.env.DB_PASSWORD || 'vulpix_password',
    database: process.env.DB_NAME || 'vulpix_db',
  },
  migrations: {
    directory: './src/db/migrations',
    tableName: 'knex_migrations'
  }
};
