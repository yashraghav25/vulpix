exports.up = function(knex) {
  return knex.schema.table('artifacts', function(table) {
    table.text('metadata'); // JSON string equivalent
    table.integer('row_count');
    table.integer('column_count');
    table.string('source_tool');
  });
};

exports.down = function(knex) {
  return knex.schema.table('artifacts', function(table) {
    table.dropColumn('metadata');
    table.dropColumn('row_count');
    table.dropColumn('column_count');
    table.dropColumn('source_tool');
  });
};
