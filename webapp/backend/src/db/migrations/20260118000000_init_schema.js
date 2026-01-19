exports.up = function(knex) {
  return knex.schema
    .createTable('users', (table) => {
      table.string('id').primary(); // Firebase UID
      table.string('email');
      table.timestamp('created_at').defaultTo(knex.fn.now());
    })
    .createTable('threads', (table) => {
      table.uuid('id').primary();
      table.string('userId').references('id').inTable('users').onDelete('CASCADE');
      table.string('title');
      table.string('initialDatasetUrl');
      table.timestamp('createdAt').defaultTo(knex.fn.now());
      table.timestamp('updatedAt').defaultTo(knex.fn.now());
    })
    .createTable('messages', (table) => {
      table.uuid('id').primary();
      table.uuid('threadId').references('id').inTable('threads').onDelete('CASCADE');
      table.string('role'); // user or assistant
      table.text('content');
      table.timestamp('timestamp').defaultTo(knex.fn.now());
    })
    .createTable('artifacts', (table) => {
      table.string('id').primary(); // Orchestrator ID
      table.uuid('threadId').references('id').inTable('threads').onDelete('CASCADE');
      table.string('name');
      table.string('type');
      table.string('url');
      table.text('description');
      table.timestamp('createdAt').defaultTo(knex.fn.now());
    });
};

exports.down = function(knex) {
  return knex.schema
    .dropTableIfExists('artifacts')
    .dropTableIfExists('messages')
    .dropTableIfExists('threads')
    .dropTableIfExists('users');
};
