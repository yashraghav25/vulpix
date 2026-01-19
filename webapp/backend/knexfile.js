module.exports = {
  client: 'sqlite3',
  connection: {
    filename: process.env.DATABASE_URL || './vulpix.db'
  },
  useNullAsDefault: true,
  migrations: {
    directory: './src/db/migrations'
  }
};
