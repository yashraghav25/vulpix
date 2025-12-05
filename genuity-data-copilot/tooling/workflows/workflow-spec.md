# Workflow Specification

Workflows are JSON objects that define a DAG of tool executions.

## Schema

```json
{
  "name": "string",
  "steps": [
    {
      "id": "string",
      "tool": "string",
      "args": { "arg_name": "value | {{reference}}" }
    }
  ],
  "outputs": ["string"]
}
```

## References

- `{{input.arg_name}}`: Reference to workflow input
- `{{step_id.output.field}}`: Reference to output of a previous step
